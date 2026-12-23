"""Aggregate-only, administrator-scoped analytics service (Phase 15)."""

from datetime import date, datetime, time, timedelta, timezone
import re
from typing import Any

from sqlalchemy import func

from app.extensions import db
from app.models import (
    AcademicResource,
    AcademicResourceReport,
    AcademicResourceStatus,
    Bulletin,
    BulletinRead,
    BulletinStatus,
    BulletinType,
    CampusService,
    Complaint,
    ComplaintHistory,
    ComplaintStatus,
    ContributionEvent,
    ContributionStatus,
    Department,
    FacultyDesignation,
    FacultyProfile,
    LostFoundClaim,
    LostFoundItem,
    LostFoundItemStatus,
    LostFoundType,
    Notification,
    NoticeDetail,
    ReportStatus,
    ResourceListing,
    ResourceReport,
    ResourceRequest,
    ResourceStatus,
    Ride,
    RideRequest,
    RideStatus,
    ServiceRequest,
    ServiceRequestItem,
    ServiceRequestStatus,
    StudentProfile,
    SystemRole,
    User,
    UserBadge,
    UserBadgeHistory,
)
from app.utils.errors import APIError

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_PENDING_COMPLAINT_STATUSES = (
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.UNDER_REVIEW,
    ComplaintStatus.ASSIGNED,
    ComplaintStatus.IN_PROGRESS,
    ComplaintStatus.REOPENED,
)
_OPEN_LOST_FOUND_STATUSES = (
    LostFoundItemStatus.OPEN,
    LostFoundItemStatus.CLAIM_PENDING,
    LostFoundItemStatus.DISPUTED,
)


def _parse_iso_date(raw: str | None, field_name: str) -> date | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    if not _ISO_DATE_RE.match(cleaned):
        raise APIError(
            f"Invalid {field_name}. Use YYYY-MM-DD format.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise APIError(
            f"Invalid {field_name}. Use YYYY-MM-DD format.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def parse_date_range(
    date_from_raw: str | None,
    date_to_raw: str | None,
) -> tuple[date | None, date | None, datetime | None, datetime | None]:
    """Parse optional YYYY-MM-DD bounds into half-open UTC datetimes [start, end_exclusive)."""
    date_from = _parse_iso_date(date_from_raw, "date_from")
    date_to = _parse_iso_date(date_to_raw, "date_to")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise APIError(
            "date_from cannot be after date_to.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    start_dt = (
        datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        if date_from is not None
        else None
    )
    end_exclusive = (
        datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
        if date_to is not None
        else None
    )
    return date_from, date_to, start_dt, end_exclusive


def _apply_date_range(query: Any, column: Any, start_dt: datetime | None, end_exclusive: datetime | None) -> Any:
    if start_dt is not None:
        query = query.filter(column >= start_dt)
    if end_exclusive is not None:
        query = query.filter(column < end_exclusive)
    return query


def _date_range_payload(date_from: date | None, date_to: date | None) -> dict[str, str | None]:
    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
    }


def _enum_or_str(val: Any) -> str:
    return val.value if hasattr(val, "value") else str(val)


def _date_key(val: Any) -> str:
    if hasattr(val, "isoformat"):
        return val.isoformat()[:10]
    return str(val)[:10]


def _pct(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 1)


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _avg_hours(pairs: list[tuple[datetime | None, datetime | None]]) -> tuple[float | None, int]:
    """Compute average elapsed hours across valid (start, end) timestamp pairs."""
    deltas: list[float] = []
    for start_dt, end_dt in pairs:
        if start_dt is None or end_dt is None:
            continue
        diff_seconds = (_to_naive_utc(end_dt) - _to_naive_utc(start_dt)).total_seconds()
        if diff_seconds >= 0:
            deltas.append(diff_seconds / 3600.0)
    if not deltas:
        return None, 0
    return round(sum(deltas) / len(deltas), 2), len(deltas)


def _grouped_counts(
    model_col: Any,
    *,
    date_col: Any | None = None,
    start_dt: datetime | None = None,
    end_exclusive: datetime | None = None,
    extra_filters: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    query = db.session.query(model_col, func.count())
    for flt in extra_filters:
        query = query.filter(flt)
    if date_col is not None:
        query = _apply_date_range(query, date_col, start_dt, end_exclusive)
    rows = query.group_by(model_col).all()
    items = [{"key": _enum_or_str(k), "count": int(c)} for k, c in rows if k is not None]
    items.sort(key=lambda x: (-x["count"], x["key"]))
    return items


def _daily_counts(
    date_col: Any,
    start_dt: datetime | None,
    end_exclusive: datetime | None,
    extra_filters: tuple[Any, ...] = (),
) -> dict[str, int]:
    bucket = func.date(date_col)
    query = db.session.query(bucket, func.count())
    for flt in extra_filters:
        query = query.filter(flt)
    query = _apply_date_range(query, date_col, start_dt, end_exclusive)
    return {_date_key(d): int(c) for d, c in query.group_by(bucket).all() if d is not None}


def get_overview_analytics(
    date_from_raw: str | None = None,
    date_to_raw: str | None = None,
) -> dict[str, Any]:
    """Return high-level aggregate KPIs and daily cross-module activity trends."""
    date_from, date_to, start_dt, end_exclusive = parse_date_range(date_from_raw, date_to_raw)

    role_active_rows = (
        db.session.query(User.role, User.is_active, func.count(User.id))
        .group_by(User.role, User.is_active)
        .all()
    )
    active_by_role: dict[str, int] = {}
    inactive_total = 0
    for role, is_active, cnt in role_active_rows:
        if is_active:
            active_by_role[_enum_or_str(role)] = int(cnt)
        else:
            inactive_total += int(cnt)

    active_students = active_by_role.get(SystemRole.STUDENT.value, 0)
    active_faculty = active_by_role.get(SystemRole.FACULTY.value, 0)
    active_admins = active_by_role.get(SystemRole.ADMINISTRATOR.value, 0)
    active_hods = int(
        db.session.query(func.count(FacultyProfile.id))
        .join(User, FacultyProfile.user_id == User.id)
        .filter(
            User.is_active.is_(True),
            User.role == SystemRole.FACULTY,
            FacultyProfile.designation == FacultyDesignation.HOD,
        )
        .scalar()
        or 0
    )

    active_departments = int(
        db.session.query(func.count(Department.id))
        .filter(Department.is_active.is_(True))
        .scalar()
        or 0
    )
    total_departments = int(db.session.query(func.count(Department.id)).scalar() or 0)

    # Current operational queues (live snapshots)
    pending_complaints = int(
        db.session.query(func.count(Complaint.id))
        .filter(Complaint.status.in_(_PENDING_COMPLAINT_STATUSES))
        .scalar()
        or 0
    )
    pending_service_requests = int(
        db.session.query(func.count(ServiceRequest.id))
        .filter(ServiceRequest.status == ServiceRequestStatus.PENDING)
        .scalar()
        or 0
    )
    active_resource_listings = int(
        db.session.query(func.count(ResourceListing.id))
        .filter(ResourceListing.status == ResourceStatus.AVAILABLE)
        .scalar()
        or 0
    )
    open_lost_found = int(
        db.session.query(func.count(LostFoundItem.id))
        .filter(LostFoundItem.status.in_(_OPEN_LOST_FOUND_STATUSES))
        .scalar()
        or 0
    )
    active_bulletins = int(
        db.session.query(func.count(Bulletin.id))
        .filter(Bulletin.status == BulletinStatus.PUBLISHED)
        .scalar()
        or 0
    )

    # Academic resource uploads (range-filterable) + all-time cumulative downloads
    ac_total_q = _apply_date_range(
        db.session.query(func.count(AcademicResource.id)),
        AcademicResource.created_at,
        start_dt,
        end_exclusive,
    )
    ac_uploads_in_range = int(ac_total_q.scalar() or 0)
    ac_active_uploads = int(
        db.session.query(func.count(AcademicResource.id))
        .filter(AcademicResource.status == AcademicResourceStatus.ACTIVE)
        .scalar()
        or 0
    )
    ac_all_time_downloads = int(
        db.session.query(func.coalesce(func.sum(AcademicResource.download_count), 0)).scalar()
        or 0
    )

    # Notifications read rate (range-filterable by created_at)
    notif_rows = (
        _apply_date_range(
            db.session.query(Notification.is_read, func.count(Notification.id)),
            Notification.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(Notification.is_read)
        .all()
    )
    notif_read = sum(int(c) for is_r, c in notif_rows if is_r)
    notif_unread = sum(int(c) for is_r, c in notif_rows if not is_r)
    notif_total = notif_read + notif_unread

    # Actual observed daily trend series (zero fabricated rows)
    series_map = {
        "complaints": _daily_counts(Complaint.created_at, start_dt, end_exclusive),
        "service_requests": _daily_counts(ServiceRequest.created_at, start_dt, end_exclusive),
        "resource_listings": _daily_counts(ResourceListing.created_at, start_dt, end_exclusive),
        "academic_resources": _daily_counts(AcademicResource.created_at, start_dt, end_exclusive),
        "lost_found_items": _daily_counts(LostFoundItem.created_at, start_dt, end_exclusive),
        "rides": _daily_counts(Ride.created_at, start_dt, end_exclusive),
        "bulletins": _daily_counts(Bulletin.created_at, start_dt, end_exclusive),
        "contributions": _daily_counts(
            ContributionEvent.created_at,
            start_dt,
            end_exclusive,
            extra_filters=(ContributionEvent.status == ContributionStatus.AWARDED,),
        ),
    }
    all_dates = sorted({d for mapping in series_map.values() for d in mapping})
    activity_trends = [
        {
            "date": d,
            "complaints": series_map["complaints"].get(d, 0),
            "service_requests": series_map["service_requests"].get(d, 0),
            "resource_listings": series_map["resource_listings"].get(d, 0),
            "academic_resources": series_map["academic_resources"].get(d, 0),
            "lost_found_items": series_map["lost_found_items"].get(d, 0),
            "rides": series_map["rides"].get(d, 0),
            "bulletins": series_map["bulletins"].get(d, 0),
            "contributions": series_map["contributions"].get(d, 0),
        }
        for d in all_dates
    ]

    return {
        "date_range": _date_range_payload(date_from, date_to),
        "users": {
            "active_students": active_students,
            "active_faculty": active_faculty,
            "active_hods": active_hods,
            "active_admins": active_admins,
            "active_total": active_students + active_faculty + active_admins,
            "inactive_total": inactive_total,
            "active_departments": active_departments,
            "total_departments": total_departments,
        },
        "queues": {
            "pending_complaints": pending_complaints,
            "pending_service_requests": pending_service_requests,
            "active_resource_listings": active_resource_listings,
            "open_lost_found": open_lost_found,
            "active_bulletins": active_bulletins,
        },
        "academic_resources": {
            "uploads_in_range": ac_uploads_in_range,
            "active_uploads": ac_active_uploads,
            "all_time_downloads": ac_all_time_downloads,
            "downloads_scope": "ALL_TIME",
        },
        "notifications": {
            "total": notif_total,
            "read": notif_read,
            "unread": notif_unread,
            "read_rate_pct": _pct(notif_read, notif_total),
        },
        "activity_trends": activity_trends,
    }


def get_department_analytics(
    date_from_raw: str | None = None,
    date_to_raw: str | None = None,
    include_inactive: bool = False,
) -> dict[str, Any]:
    """Return department-wise active user counts and cross-module activity totals."""
    date_from, date_to, start_dt, end_exclusive = parse_date_range(date_from_raw, date_to_raw)

    dept_query = Department.query
    if not include_inactive:
        dept_query = dept_query.filter(Department.is_active.is_(True))
    departments = dept_query.order_by(Department.code.asc()).all()

    student_counts = dict(
        db.session.query(StudentProfile.department_id, func.count(StudentProfile.id))
        .join(User, StudentProfile.user_id == User.id)
        .filter(User.is_active.is_(True), User.role == SystemRole.STUDENT)
        .group_by(StudentProfile.department_id)
        .all()
    )
    faculty_counts = dict(
        db.session.query(FacultyProfile.department_id, func.count(FacultyProfile.id))
        .join(User, FacultyProfile.user_id == User.id)
        .filter(User.is_active.is_(True), User.role == SystemRole.FACULTY)
        .group_by(FacultyProfile.department_id)
        .all()
    )
    hod_dept_ids = {
        dept_id
        for (dept_id,) in db.session.query(FacultyProfile.department_id)
        .join(User, FacultyProfile.user_id == User.id)
        .filter(
            User.is_active.is_(True),
            User.role == SystemRole.FACULTY,
            FacultyProfile.designation == FacultyDesignation.HOD,
        )
        .distinct()
        .all()
    }

    complaint_counts = dict(
        _apply_date_range(
            db.session.query(Complaint.assigned_department_id, func.count(Complaint.id)).filter(
                Complaint.assigned_department_id.isnot(None)
            ),
            Complaint.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(Complaint.assigned_department_id)
        .all()
    )
    service_counts = dict(
        _apply_date_range(
            db.session.query(ServiceRequest.department_id, func.count(ServiceRequest.id)),
            ServiceRequest.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(ServiceRequest.department_id)
        .all()
    )
    academic_counts = dict(
        _apply_date_range(
            db.session.query(AcademicResource.department_id, func.count(AcademicResource.id)),
            AcademicResource.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(AcademicResource.department_id)
        .all()
    )

    items = []
    for dept in departments:
        items.append(
            {
                "id": dept.id,
                "code": dept.code,
                "name": dept.name,
                "is_active": dept.is_active,
                "student_count": int(student_counts.get(dept.id, 0)),
                "faculty_count": int(faculty_counts.get(dept.id, 0)),
                "has_active_hod": dept.id in hod_dept_ids,
                "complaints_count": int(complaint_counts.get(dept.id, 0)),
                "service_requests_count": int(service_counts.get(dept.id, 0)),
                "academic_resources_count": int(academic_counts.get(dept.id, 0)),
            }
        )

    return {
        "date_range": _date_range_payload(date_from, date_to),
        "include_inactive": include_inactive,
        "totals": {
            "departments": len(items),
            "active_students": sum(d["student_count"] for d in items),
            "active_faculty": sum(d["faculty_count"] for d in items),
            "active_hods": sum(1 for d in items if d["has_active_hod"]),
            "complaints": sum(d["complaints_count"] for d in items),
            "service_requests": sum(d["service_requests_count"] for d in items),
            "academic_resources": sum(d["academic_resources_count"] for d in items),
        },
        "departments": items,
    }


def get_complaint_analytics(
    date_from_raw: str | None = None,
    date_to_raw: str | None = None,
) -> dict[str, Any]:
    """Return aggregate complaint analytics without personal details or descriptions."""
    date_from, date_to, start_dt, end_exclusive = parse_date_range(date_from_raw, date_to_raw)

    base_q = _apply_date_range(db.session.query(Complaint.id), Complaint.created_at, start_dt, end_exclusive)
    total = int(base_q.count())

    status_items = _grouped_counts(
        Complaint.status,
        date_col=Complaint.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    category_items = _grouped_counts(
        Complaint.category,
        date_col=Complaint.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )

    status_map = {item["key"]: item["count"] for item in status_items}
    resolved_count = status_map.get(ComplaintStatus.RESOLVED.value, 0)
    open_count = sum(status_map.get(st.value, 0) for st in _PENDING_COMPLAINT_STATUSES)
    unassigned_count = int(
        _apply_date_range(
            db.session.query(func.count(Complaint.id)).filter(
                Complaint.assigned_department_id.is_(None)
            ),
            Complaint.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )

    reopened_count = int(
        _apply_date_range(
            db.session.query(func.count(func.distinct(ComplaintHistory.complaint_id)))
            .join(Complaint, ComplaintHistory.complaint_id == Complaint.id)
            .filter(ComplaintHistory.to_status == ComplaintStatus.REOPENED.value),
            Complaint.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )

    resolution_pairs = (
        _apply_date_range(
            db.session.query(Complaint.created_at, Complaint.resolved_at).filter(
                Complaint.status == ComplaintStatus.RESOLVED,
                Complaint.resolved_at.isnot(None),
            ),
            Complaint.created_at,
            start_dt,
            end_exclusive,
        ).all()
    )
    avg_res_hours, res_sample_count = _avg_hours(resolution_pairs)

    dept_rows = (
        _apply_date_range(
            db.session.query(
                Department.id,
                Department.code,
                Department.name,
                func.count(Complaint.id),
            ).outerjoin(Department, Complaint.assigned_department_id == Department.id),
            Complaint.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(Department.id, Department.code, Department.name)
        .all()
    )
    by_department = [
        {
            "department_id": dept_id,
            "code": code if code is not None else "UNASSIGNED",
            "name": name if name is not None else "Unassigned",
            "count": int(cnt),
        }
        for dept_id, code, name, cnt in dept_rows
    ]
    by_department.sort(key=lambda x: (-x["count"], x["code"]))

    daily_map = _daily_counts(Complaint.created_at, start_dt, end_exclusive)
    trends = [{"date": d, "count": daily_map[d]} for d in sorted(daily_map)]

    return {
        "date_range": _date_range_payload(date_from, date_to),
        "total": total,
        "resolved_count": resolved_count,
        "open_count": open_count,
        "reopened_count": reopened_count,
        "unassigned_count": unassigned_count,
        "resolution_rate_pct": _pct(resolved_count, total),
        "avg_resolution_hours": avg_res_hours,
        "resolution_sample_count": res_sample_count,
        "by_category": [{"category": i["key"], "count": i["count"]} for i in category_items],
        "by_status": [{"status": i["key"], "count": i["count"]} for i in status_items],
        "by_department": by_department,
        "trends": trends,
    }


def get_service_analytics(
    date_from_raw: str | None = None,
    date_to_raw: str | None = None,
) -> dict[str, Any]:
    """Return aggregate Campus Service Booking request, rate, turnaround, and demand metrics."""
    date_from, date_to, start_dt, end_exclusive = parse_date_range(date_from_raw, date_to_raw)

    status_items = _grouped_counts(
        ServiceRequest.status,
        date_col=ServiceRequest.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    status_map = {item["key"]: item["count"] for item in status_items}
    total = sum(status_map.values())
    approved = status_map.get(ServiceRequestStatus.APPROVED.value, 0)
    rejected = status_map.get(ServiceRequestStatus.REJECTED.value, 0)
    cancelled = status_map.get(ServiceRequestStatus.CANCELLED.value, 0)

    decision_pairs = (
        _apply_date_range(
            db.session.query(ServiceRequest.created_at, ServiceRequest.decided_at).filter(
                ServiceRequest.decided_at.isnot(None)
            ),
            ServiceRequest.created_at,
            start_dt,
            end_exclusive,
        ).all()
    )
    avg_decision_hours, decision_sample_count = _avg_hours(decision_pairs)

    catalogue_rows = (
        db.session.query(CampusService.is_active, func.count(CampusService.id))
        .group_by(CampusService.is_active)
        .all()
    )
    active_services = sum(int(c) for active, c in catalogue_rows if active)
    inactive_services = sum(int(c) for active, c in catalogue_rows if not active)

    top_service_rows = (
        _apply_date_range(
            db.session.query(
                CampusService.id,
                CampusService.name,
                CampusService.category,
                func.count(ServiceRequestItem.id),
            )
            .join(ServiceRequestItem, ServiceRequestItem.service_id == CampusService.id)
            .join(ServiceRequest, ServiceRequestItem.service_request_id == ServiceRequest.id),
            ServiceRequest.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(CampusService.id, CampusService.name, CampusService.category)
        .all()
    )
    top_services = [
        {
            "service_id": sid,
            "name": name,
            "category": _enum_or_str(cat),
            "request_count": int(cnt),
        }
        for sid, name, cat, cnt in top_service_rows
    ]
    top_services.sort(key=lambda x: (-x["request_count"], x["name"]))

    category_rows = (
        _apply_date_range(
            db.session.query(CampusService.category, func.count(ServiceRequestItem.id))
            .join(ServiceRequestItem, ServiceRequestItem.service_id == CampusService.id)
            .join(ServiceRequest, ServiceRequestItem.service_request_id == ServiceRequest.id),
            ServiceRequest.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(CampusService.category)
        .all()
    )
    by_category = [
        {"category": _enum_or_str(cat), "request_count": int(cnt)}
        for cat, cnt in category_rows
    ]
    by_category.sort(key=lambda x: (-x["request_count"], x["category"]))

    dept_rows = (
        _apply_date_range(
            db.session.query(
                Department.id,
                Department.code,
                Department.name,
                func.count(ServiceRequest.id),
            ).join(Department, ServiceRequest.department_id == Department.id),
            ServiceRequest.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(Department.id, Department.code, Department.name)
        .all()
    )
    by_department = [
        {"department_id": did, "code": code, "name": name, "count": int(cnt)}
        for did, code, name, cnt in dept_rows
    ]
    by_department.sort(key=lambda x: (-x["count"], x["code"]))

    daily_map = _daily_counts(ServiceRequest.created_at, start_dt, end_exclusive)
    trends = [{"date": d, "count": daily_map[d]} for d in sorted(daily_map)]

    return {
        "date_range": _date_range_payload(date_from, date_to),
        "total": total,
        "by_status": [{"status": i["key"], "count": i["count"]} for i in status_items],
        "rates": {
            "approval_rate_pct": _pct(approved, total),
            "rejection_rate_pct": _pct(rejected, total),
            "cancellation_rate_pct": _pct(cancelled, total),
        },
        "avg_decision_hours": avg_decision_hours,
        "decision_sample_count": decision_sample_count,
        "catalogue": {
            "active_services": active_services,
            "inactive_services": inactive_services,
        },
        "top_services": top_services[:15],
        "by_category": by_category,
        "by_department": by_department,
        "trends": trends,
    }


def get_module_analytics(
    date_from_raw: str | None = None,
    date_to_raw: str | None = None,
) -> dict[str, Any]:
    """Return aggregate usage analytics across all CampusSync modules (no PII or rankings)."""
    date_from, date_to, start_dt, end_exclusive = parse_date_range(date_from_raw, date_to_raw)

    # 1. Resource Exchange
    re_pref = _grouped_counts(
        ResourceListing.preference,
        date_col=ResourceListing.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    re_listing_status = _grouped_counts(
        ResourceListing.status,
        date_col=ResourceListing.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    re_req_status = _grouped_counts(
        ResourceRequest.status,
        date_col=ResourceRequest.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    re_report_status = _grouped_counts(
        ResourceReport.status,
        date_col=ResourceReport.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    re_report_map = {i["key"]: i["count"] for i in re_report_status}

    # 2. Academic Resources
    ac_status = _grouped_counts(
        AcademicResource.status,
        date_col=AcademicResource.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    ac_status_map = {i["key"]: i["count"] for i in ac_status}
    ac_total = sum(ac_status_map.values())
    ac_active = ac_status_map.get(AcademicResourceStatus.ACTIVE.value, 0)
    ac_removed = ac_status_map.get(AcademicResourceStatus.REMOVED.value, 0)

    ac_verified = int(
        _apply_date_range(
            db.session.query(func.count(AcademicResource.id)).filter(
                AcademicResource.is_verified.is_(True)
            ),
            AcademicResource.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    ac_unverified_active = int(
        _apply_date_range(
            db.session.query(func.count(AcademicResource.id)).filter(
                AcademicResource.status == AcademicResourceStatus.ACTIVE,
                AcademicResource.is_verified.is_(False),
            ),
            AcademicResource.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    ac_by_type = _grouped_counts(
        AcademicResource.resource_type,
        date_col=AcademicResource.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    ac_by_ext = _grouped_counts(
        AcademicResource.file_extension,
        date_col=AcademicResource.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    ac_all_time_downloads = int(
        db.session.query(func.coalesce(func.sum(AcademicResource.download_count), 0)).scalar()
        or 0
    )
    ac_storage_bytes = int(
        db.session.query(func.coalesce(func.sum(AcademicResource.file_size_bytes), 0)).scalar()
        or 0
    )
    ac_report_status = _grouped_counts(
        AcademicResourceReport.status,
        date_col=AcademicResourceReport.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    ac_report_map = {i["key"]: i["count"] for i in ac_report_status}

    # 3. Lost & Found
    lf_type = _grouped_counts(
        LostFoundItem.report_type,
        date_col=LostFoundItem.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    lf_status = _grouped_counts(
        LostFoundItem.status,
        date_col=LostFoundItem.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    lf_category = _grouped_counts(
        LostFoundItem.category,
        date_col=LostFoundItem.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    lf_status_map = {i["key"]: i["count"] for i in lf_status}
    lf_total = sum(lf_status_map.values())
    lf_resolved = lf_status_map.get(LostFoundItemStatus.RESOLVED.value, 0)
    lf_res_pairs = (
        _apply_date_range(
            db.session.query(LostFoundItem.created_at, LostFoundItem.resolved_at).filter(
                LostFoundItem.status == LostFoundItemStatus.RESOLVED,
                LostFoundItem.resolved_at.isnot(None),
            ),
            LostFoundItem.created_at,
            start_dt,
            end_exclusive,
        ).all()
    )
    lf_avg_res_hours, lf_res_samples = _avg_hours(lf_res_pairs)

    lf_claim_status = _grouped_counts(
        LostFoundClaim.status,
        date_col=LostFoundClaim.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    lf_suspicious = int(
        _apply_date_range(
            db.session.query(func.count(LostFoundClaim.id)).filter(
                LostFoundClaim.is_suspicious.is_(True)
            ),
            LostFoundClaim.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )

    # 4. Ride Sharing
    ride_status = _grouped_counts(
        Ride.status,
        date_col=Ride.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    ride_total = sum(i["count"] for i in ride_status)
    ride_agg = (
        _apply_date_range(
            db.session.query(
                func.coalesce(func.sum(Ride.total_seats), 0),
                func.coalesce(func.sum(Ride.available_seats), 0),
            ).filter(Ride.status.notin_([RideStatus.CANCELLED, RideStatus.REMOVED])),
            Ride.created_at,
            start_dt,
            end_exclusive,
        ).one()
    )
    total_seats = int(ride_agg[0] or 0)
    available_seats = int(ride_agg[1] or 0)
    seats_booked = max(total_seats - available_seats, 0)
    verified_routes = int(
        _apply_date_range(
            db.session.query(func.count(Ride.id)).filter(Ride.route_verified.is_(True)),
            Ride.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    ride_req_status = _grouped_counts(
        RideRequest.status,
        date_col=RideRequest.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )

    # 5. Campus Bulletin
    bl_type = _grouped_counts(
        Bulletin.content_type,
        date_col=Bulletin.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    bl_status = _grouped_counts(
        Bulletin.status,
        date_col=Bulletin.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    bl_category = _grouped_counts(
        Bulletin.category,
        date_col=Bulletin.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )
    pinned_notices = int(
        _apply_date_range(
            db.session.query(func.count(NoticeDetail.id))
            .join(Bulletin, NoticeDetail.bulletin_id == Bulletin.id)
            .filter(
                Bulletin.content_type == BulletinType.NOTICE,
                NoticeDetail.is_pinned.is_(True),
            ),
            Bulletin.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    recorded_reads = int(
        _apply_date_range(
            db.session.query(func.count(BulletinRead.id)),
            BulletinRead.read_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    unique_readers = int(
        _apply_date_range(
            db.session.query(func.count(func.distinct(BulletinRead.user_id))),
            BulletinRead.read_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )

    # 6. Notifications
    notif_cat_rows = (
        _apply_date_range(
            db.session.query(
                Notification.category,
                Notification.is_read,
                func.count(Notification.id),
            ),
            Notification.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(Notification.category, Notification.is_read)
        .all()
    )
    notif_by_cat_map: dict[str, dict[str, int]] = {}
    notif_read_total = 0
    notif_unread_total = 0
    for cat, is_r, cnt in notif_cat_rows:
        bucket = notif_by_cat_map.setdefault(cat, {"read": 0, "unread": 0})
        if is_r:
            bucket["read"] += int(cnt)
            notif_read_total += int(cnt)
        else:
            bucket["unread"] += int(cnt)
            notif_unread_total += int(cnt)
    notif_total = notif_read_total + notif_unread_total
    notif_by_category = [
        {
            "category": cat,
            "read": vals["read"],
            "unread": vals["unread"],
            "total": vals["read"] + vals["unread"],
            "read_rate_pct": _pct(vals["read"], vals["read"] + vals["unread"]),
        }
        for cat, vals in sorted(
            notif_by_cat_map.items(),
            key=lambda kv: (-(kv[1]["read"] + kv[1]["unread"]), kv[0]),
        )
    ]
    notif_read_pairs = (
        _apply_date_range(
            db.session.query(Notification.created_at, Notification.read_at).filter(
                Notification.is_read.is_(True),
                Notification.read_at.isnot(None),
            ),
            Notification.created_at,
            start_dt,
            end_exclusive,
        ).all()
    )
    notif_avg_read_hours, _ = _avg_hours(notif_read_pairs)

    # 7. Reputation (AGGREGATE ONLY — strictly zero individual rankings or leaderboard)
    rep_status_rows = (
        _apply_date_range(
            db.session.query(
                ContributionEvent.status,
                func.count(ContributionEvent.id),
                func.coalesce(func.sum(ContributionEvent.points_awarded), 0),
            ),
            ContributionEvent.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(ContributionEvent.status)
        .all()
    )
    awarded_events = 0
    revoked_events = 0
    total_awarded_points = 0
    for st, cnt, pts in rep_status_rows:
        st_val = _enum_or_str(st)
        if st_val == ContributionStatus.AWARDED.value:
            awarded_events = int(cnt)
            total_awarded_points = int(pts or 0)
        elif st_val == ContributionStatus.REVOKED.value:
            revoked_events = int(cnt)

    contributing_students = int(
        _apply_date_range(
            db.session.query(func.count(func.distinct(ContributionEvent.user_id))).filter(
                ContributionEvent.status == ContributionStatus.AWARDED
            ),
            ContributionEvent.created_at,
            start_dt,
            end_exclusive,
        ).scalar()
        or 0
    )
    rep_module_rows = (
        _apply_date_range(
            db.session.query(
                ContributionEvent.module,
                func.count(ContributionEvent.id),
                func.coalesce(func.sum(ContributionEvent.points_awarded), 0),
            ).filter(ContributionEvent.status == ContributionStatus.AWARDED),
            ContributionEvent.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(ContributionEvent.module)
        .all()
    )
    rep_by_module = sorted(
        [
            {"module": mod, "events": int(cnt), "points": int(pts or 0)}
            for mod, cnt, pts in rep_module_rows
        ],
        key=lambda x: (-x["points"], x["module"]),
    )
    rep_rule_rows = (
        _apply_date_range(
            db.session.query(
                ContributionEvent.rule_code,
                func.count(ContributionEvent.id),
                func.coalesce(func.sum(ContributionEvent.points_awarded), 0),
            ).filter(ContributionEvent.status == ContributionStatus.AWARDED),
            ContributionEvent.created_at,
            start_dt,
            end_exclusive,
        )
        .group_by(ContributionEvent.rule_code)
        .all()
    )
    rep_by_rule = sorted(
        [
            {"rule_code": code, "events": int(cnt), "points": int(pts or 0)}
            for code, cnt, pts in rep_rule_rows
        ],
        key=lambda x: (-x["points"], x["rule_code"]),
    )
    active_badges_count = int(
        db.session.query(func.count(UserBadge.id))
        .filter(UserBadge.is_active.is_(True))
        .scalar()
        or 0
    )
    badge_history_items = _grouped_counts(
        UserBadgeHistory.action,
        date_col=UserBadgeHistory.created_at,
        start_dt=start_dt,
        end_exclusive=end_exclusive,
    )

    return {
        "date_range": _date_range_payload(date_from, date_to),
        "resource_exchange": {
            "total_listings": sum(i["count"] for i in re_listing_status),
            "by_preference": [{"preference": i["key"], "count": i["count"]} for i in re_pref],
            "by_listing_status": [{"status": i["key"], "count": i["count"]} for i in re_listing_status],
            "total_requests": sum(i["count"] for i in re_req_status),
            "by_request_status": [{"status": i["key"], "count": i["count"]} for i in re_req_status],
            "reports_by_status": [{"status": i["key"], "count": i["count"]} for i in re_report_status],
            "open_reports": re_report_map.get(ReportStatus.OPEN.value, 0),
        },
        "academic_resources": {
            "total_uploads": ac_total,
            "active_uploads": ac_active,
            "removed_uploads": ac_removed,
            "verified_count": ac_verified,
            "unverified_active_count": ac_unverified_active,
            "verification_rate_pct": _pct(ac_verified, ac_total),
            "by_type": [{"resource_type": i["key"], "count": i["count"]} for i in ac_by_type],
            "by_extension": [{"extension": i["key"], "count": i["count"]} for i in ac_by_ext],
            "all_time_downloads": ac_all_time_downloads,
            "downloads_scope": "ALL_TIME",
            "total_storage_bytes": ac_storage_bytes,
            "reports_by_status": [{"status": i["key"], "count": i["count"]} for i in ac_report_status],
            "open_reports": ac_report_map.get(ReportStatus.OPEN.value, 0),
        },
        "lost_found": {
            "total_items": lf_total,
            "by_type": [{"report_type": i["key"], "count": i["count"]} for i in lf_type],
            "by_status": [{"status": i["key"], "count": i["count"]} for i in lf_status],
            "by_category": [{"category": i["key"], "count": i["count"]} for i in lf_category],
            "resolved_count": lf_resolved,
            "resolution_rate_pct": _pct(lf_resolved, lf_total),
            "avg_resolution_hours": lf_avg_res_hours,
            "resolution_sample_count": lf_res_samples,
            "total_claims": sum(i["count"] for i in lf_claim_status),
            "claims_by_status": [{"status": i["key"], "count": i["count"]} for i in lf_claim_status],
            "suspicious_claims_count": lf_suspicious,
        },
        "ride_sharing": {
            "total_rides": ride_total,
            "by_status": [{"status": i["key"], "count": i["count"]} for i in ride_status],
            "total_seats": total_seats,
            "seats_booked": seats_booked,
            "seat_utilization_pct": _pct(seats_booked, total_seats),
            "verified_routes_count": verified_routes,
            "verified_routes_pct": _pct(verified_routes, ride_total),
            "total_requests": sum(i["count"] for i in ride_req_status),
            "requests_by_status": [{"status": i["key"], "count": i["count"]} for i in ride_req_status],
        },
        "bulletins": {
            "total": sum(i["count"] for i in bl_status),
            "by_type": [{"content_type": i["key"], "count": i["count"]} for i in bl_type],
            "by_status": [{"status": i["key"], "count": i["count"]} for i in bl_status],
            "by_category": [{"category": i["key"], "count": i["count"]} for i in bl_category],
            "pinned_notices": pinned_notices,
            "recorded_reads": recorded_reads,
            "unique_readers": unique_readers,
        },
        "notifications": {
            "total": notif_total,
            "read": notif_read_total,
            "unread": notif_unread_total,
            "read_rate_pct": _pct(notif_read_total, notif_total),
            "avg_read_hours": notif_avg_read_hours,
            "by_category": notif_by_category,
        },
        "reputation": {
            "total_events": awarded_events + revoked_events,
            "awarded_events": awarded_events,
            "revoked_events": revoked_events,
            "total_awarded_points": total_awarded_points,
            "contributing_students_count": contributing_students,
            "by_module": rep_by_module,
            "by_rule": rep_by_rule,
            "active_badges_count": active_badges_count,
            "badge_history_by_action": [
                {"action": i["key"], "count": i["count"]} for i in badge_history_items
            ],
        },
    }
