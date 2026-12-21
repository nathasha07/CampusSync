"""Campus Service Booking business logic: catalogue, student requests, and HOD approval."""

from datetime import date, time
import json

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
from app.models.service_booking import (
    CampusService,
    DEFAULT_CAMPUS_SERVICES,
    ServiceCategory,
    ServiceRequest,
    ServiceRequestHistory,
    ServiceRequestItem,
    ServiceRequestStatus,
)
from app.models.user import FacultyDesignation, FacultyProfile, SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import delete_uploaded_file, save_uploaded_pdf

SERVICE_UPLOAD_SUBFOLDER = "service_requests"


def _parse_enum(enum_cls, raw: str, label: str):
    try:
        return enum_cls((raw or "").strip().upper())
    except ValueError as exc:
        allowed = ", ".join(e.value for e in enum_cls)
        raise APIError(
            f"Invalid {label}. Allowed values: {allowed}.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_date(raw: str, label: str) -> date:
    value = (raw or "").strip()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise APIError(
            f"Invalid {label}. Use YYYY-MM-DD format.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_time(raw: str, label: str) -> time:
    value = (raw or "").strip()
    try:
        parts = value.split(":")
        if len(parts) not in (2, 3):
            raise ValueError("bad time format")
        return time(hour=int(parts[0]), minute=int(parts[1]))
    except (ValueError, TypeError) as exc:
        raise APIError(
            f"Invalid {label}. Use HH:MM (24-hour) format.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_service_ids(raw_value) -> list[int]:
    if raw_value is None:
        return []
    values: list = []
    if isinstance(raw_value, list):
        values = raw_value
    elif isinstance(raw_value, str):
        text = raw_value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    values = parsed
                else:
                    raise ValueError("Expected JSON array")
            except (ValueError, TypeError) as exc:
                raise APIError(
                    "Invalid service_ids format.",
                    status_code=422,
                    code="VALIDATION_ERROR",
                ) from exc
        else:
            values = [part.strip() for part in text.split(",") if part.strip()]
    else:
        raise APIError("Invalid service_ids format.", status_code=422, code="VALIDATION_ERROR")

    ids: list[int] = []
    for item in values:
        try:
            num = int(item)
        except (ValueError, TypeError) as exc:
            raise APIError(
                "Service IDs must be valid integers.",
                status_code=422,
                code="VALIDATION_ERROR",
            ) from exc
        if num > 0 and num not in ids:
            ids.append(num)
    return ids


def seed_default_services(commit: bool = True) -> int:
    """Idempotently ensure the 13 approved default campus services exist."""
    existing_names = {
        row[0].lower() for row in db.session.query(CampusService.name).all() if row[0]
    }
    created = 0
    for name, category, description in DEFAULT_CAMPUS_SERVICES:
        if name.lower() in existing_names:
            continue
        db.session.add(
            CampusService(
                name=name,
                category=category,
                description=description,
                is_active=True,
            )
        )
        created += 1
    if commit and created > 0:
        db.session.commit()
    return created


def list_catalogue(include_inactive: bool = False) -> list[dict]:
    """Return campus service catalogue entries."""
    query = CampusService.query
    if not include_inactive:
        query = query.filter(CampusService.is_active.is_(True))
    items = query.order_by(CampusService.category.asc(), CampusService.name.asc()).all()
    return [s.to_dict() for s in items]


def create_service(data: dict, admin: User) -> CampusService:
    """Create a new configurable campus service catalogue entry (Admin only)."""
    name = (data.get("name") or "").strip()
    if not name:
        raise APIError("Service name is required.", status_code=400, code="VALIDATION_ERROR")
    if len(name) > 120:
        raise APIError("Service name exceeds 120 characters.", status_code=422, code="VALIDATION_ERROR")

    if CampusService.query.filter(func.lower(CampusService.name) == name.lower()).first():
        raise APIError(
            f"A service named '{name}' already exists.",
            status_code=409,
            code="DUPLICATE_SERVICE",
        )

    category = _parse_enum(ServiceCategory, data.get("category", "OTHER"), "category")
    description = (data.get("description") or "").strip()[:500] or None

    service = CampusService(
        name=name,
        category=category,
        description=description,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(service)
    db.session.flush()
    record_audit_log(
        action="SERVICE_CATALOGUE_CREATED",
        actor_user_id=admin.id,
        entity_type="campus_service",
        entity_id=service.id,
        details={"name": service.name, "category": service.category.value},
    )
    db.session.commit()
    return service


def update_service(service_id: int, data: dict, admin: User) -> CampusService:
    """Update a campus service catalogue item (Admin only)."""
    service = db.session.get(CampusService, service_id)
    if service is None:
        raise APIError("Service not found.", status_code=404, code="NOT_FOUND")

    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            raise APIError("Service name cannot be empty.", status_code=400, code="VALIDATION_ERROR")
        dup = CampusService.query.filter(
            func.lower(CampusService.name) == name.lower(),
            CampusService.id != service.id,
        ).first()
        if dup is not None:
            raise APIError(
                f"Another service named '{name}' already exists.",
                status_code=409,
                code="DUPLICATE_SERVICE",
            )
        service.name = name[:120]

    if "category" in data:
        service.category = _parse_enum(ServiceCategory, data.get("category", ""), "category")
    if "description" in data:
        service.description = (data.get("description") or "").strip()[:500] or None
    if "is_active" in data:
        service.is_active = bool(data["is_active"])

    record_audit_log(
        action="SERVICE_CATALOGUE_UPDATED",
        actor_user_id=admin.id,
        entity_type="campus_service",
        entity_id=service.id,
        details={"updated_keys": sorted(data.keys())},
    )
    db.session.commit()
    return service


def resolve_department_active_hod(department_id: int) -> User:
    """Resolve the single active HOD for a department; fail closed if 0 or >1 exist."""
    hods = (
        User.query.join(FacultyProfile, FacultyProfile.user_id == User.id)
        .filter(
            User.is_active.is_(True),
            User.role == SystemRole.FACULTY,
            FacultyProfile.department_id == department_id,
            FacultyProfile.designation == FacultyDesignation.HOD,
        )
        .all()
    )
    if len(hods) == 0:
        raise APIError(
            "No active HOD is currently assigned to your department. Please contact an administrator.",
            status_code=422,
            code="NO_ACTIVE_HOD",
        )
    if len(hods) > 1:
        raise APIError(
            "Multiple active HODs are configured for your department. Please contact an administrator.",
            status_code=409,
            code="MULTIPLE_ACTIVE_HODS",
        )
    return hods[0]


def _is_assigned_active_hod(req: ServiceRequest, user: User) -> bool:
    if (
        not user.is_active
        or user.role != SystemRole.FACULTY
        or user.faculty_profile is None
    ):
        return False
    return (
        user.faculty_profile.designation == FacultyDesignation.HOD
        and user.faculty_profile.department_id == req.department_id
        and req.assigned_hod_user_id == user.id
    )


def _assert_can_view(req: ServiceRequest, user: User) -> None:
    if (
        user.role == SystemRole.ADMINISTRATOR
        or req.requester_id == user.id
        or _is_assigned_active_hod(req, user)
    ):
        return
    raise APIError(
        "You do not have permission to view this service request.",
        status_code=403,
        code="FORBIDDEN",
    )


def _assert_assigned_active_hod(req: ServiceRequest, user: User) -> None:
    if _is_assigned_active_hod(req, user):
        return
    raise APIError(
        "Only the assigned active HOD for the student's department can act on this request.",
        status_code=403,
        code="FORBIDDEN",
    )


def submit_service_request(
    student: User,
    data: dict,
    service_ids_raw,
    letter_file: FileStorage | None,
) -> ServiceRequest:
    """Submit a formal student service request with PDF letter routed to department HOD."""
    if student.role != SystemRole.STUDENT or student.student_profile is None:
        raise APIError(
            "Only students with an assigned department profile can submit service requests.",
            status_code=403,
            code="FORBIDDEN",
        )

    title = (data.get("title") or "").strip()
    organizing_team = (data.get("organizing_team") or "").strip()
    purpose = (data.get("purpose") or "").strip()
    event_description = (data.get("event_description") or "").strip()
    if not title or not organizing_team or not purpose or not event_description:
        raise APIError(
            "title, organizing_team, purpose, and event_description are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    event_date = _parse_date(data.get("event_date", ""), "event_date")
    start_time = _parse_time(data.get("start_time", ""), "start_time")
    end_time = _parse_time(data.get("end_time", ""), "end_time")
    if end_time <= start_time:
        raise APIError(
            "end_time must be after start_time.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    service_ids = _parse_service_ids(service_ids_raw)
    if not service_ids:
        raise APIError(
            "Select at least one required campus service or facility.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    selected_services = CampusService.query.filter(
        CampusService.id.in_(service_ids),
        CampusService.is_active.is_(True),
    ).all()
    if len(selected_services) != len(service_ids):
        raise APIError(
            "One or more selected services are invalid or inactive.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    if letter_file is None or not letter_file.filename:
        raise APIError(
            "A formal request letter PDF addressed to your HOD is required.",
            status_code=400,
            code="REQUEST_LETTER_REQUIRED",
        )

    department_id = student.student_profile.department_id
    assigned_hod = resolve_department_active_hod(department_id)

    stored_name, original_name = save_uploaded_pdf(letter_file, SERVICE_UPLOAD_SUBFOLDER)
    venue = (data.get("venue") or "").strip()[:200] or None
    additional_requirements = (data.get("additional_requirements") or "").strip() or None

    try:
        req = ServiceRequest(
            requester_id=student.id,
            department_id=department_id,
            assigned_hod_user_id=assigned_hod.id,
            title=title[:200],
            organizing_team=organizing_team[:300],
            purpose=purpose[:300],
            event_description=event_description,
            event_date=event_date,
            start_time=start_time,
            end_time=end_time,
            venue=venue,
            additional_requirements=additional_requirements,
            letter_filename=stored_name,
            letter_original_name=original_name[:255],
            status=ServiceRequestStatus.PENDING,
        )
        db.session.add(req)
        db.session.flush()

        for svc in selected_services:
            db.session.add(ServiceRequestItem(service_request_id=req.id, service_id=svc.id))

        db.session.add(
            ServiceRequestHistory(
                service_request_id=req.id,
                actor_user_id=student.id,
                from_status=None,
                to_status=ServiceRequestStatus.PENDING.value,
                note="Service request submitted and routed to department HOD.",
            )
        )

        create_notifications_for_users(
            [student.id],
            category="SERVICE_BOOKING",
            title=f"Request Submitted: {req.title}",
            message=f"Routed to your department HOD for review ({event_date.isoformat()}).",
            link_path="/services",
        )
        create_notifications_for_users(
            [assigned_hod.id],
            category="SERVICE_BOOKING",
            title=f"Pending Service Request: {req.title}",
            message=f"Submitted for {event_date.isoformat()} ({start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}).",
            link_path="/services",
        )

        record_audit_log(
            action="SERVICE_REQUEST_SUBMITTED",
            actor_user_id=student.id,
            entity_type="service_request",
            entity_id=req.id,
            details={
                "department_id": department_id,
                "assigned_hod_user_id": assigned_hod.id,
                "service_ids": service_ids,
            },
        )
        db.session.commit()
        return req
    except Exception:
        db.session.rollback()
        delete_uploaded_file(SERVICE_UPLOAD_SUBFOLDER, stored_name)
        raise


def list_service_requests(
    user: User,
    scope: str = "mine",
    status: str = "",
    q: str = "",
) -> list[dict]:
    """List service requests filtered by authorized scope ('mine', 'department', 'all')."""
    normalized_scope = (scope or "mine").strip().lower()
    query = ServiceRequest.query

    if normalized_scope == "all":
        if user.role != SystemRole.ADMINISTRATOR:
            raise APIError(
                "Only administrators can view all campus service requests.",
                status_code=403,
                code="FORBIDDEN",
            )
    elif normalized_scope == "department":
        if (
            user.role != SystemRole.FACULTY
            or user.faculty_profile is None
            or user.faculty_profile.designation != FacultyDesignation.HOD
        ):
            raise APIError(
                "Only department HODs can view department service requests.",
                status_code=403,
                code="FORBIDDEN",
            )
        query = query.filter(
            ServiceRequest.department_id == user.faculty_profile.department_id,
            ServiceRequest.assigned_hod_user_id == user.id,
        )
    else:
        query = query.filter(ServiceRequest.requester_id == user.id)

    if status:
        query = query.filter(
            ServiceRequest.status == _parse_enum(ServiceRequestStatus, status, "status")
        )
    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(ServiceRequest.title).like(pattern),
                func.lower(ServiceRequest.purpose).like(pattern),
                func.lower(ServiceRequest.organizing_team).like(pattern),
                func.lower(func.coalesce(ServiceRequest.venue, "")).like(pattern),
            )
        )

    items = query.order_by(ServiceRequest.created_at.desc()).all()
    return [r.to_dict(include_history=True) for r in items]


def get_service_request_detail(request_id: int, user: User) -> ServiceRequest:
    req = db.session.get(ServiceRequest, request_id)
    if req is None:
        raise APIError("Service request not found.", status_code=404, code="NOT_FOUND")
    _assert_can_view(req, user)
    return req


def approve_service_request(request_id: int, hod: User, note: str = "") -> ServiceRequest:
    """Approve a PENDING department service request (assigned active HOD only)."""
    req = db.session.get(ServiceRequest, request_id)
    if req is None:
        raise APIError("Service request not found.", status_code=404, code="NOT_FOUND")
    _assert_assigned_active_hod(req, hod)

    if req.status != ServiceRequestStatus.PENDING:
        raise APIError(
            f"Only PENDING requests can be approved (current status: {req.status.value}).",
            status_code=400,
            code="INVALID_STATE",
        )

    clean_note = (note or "").strip()[:500] or "Approved by department HOD."
    req.status = ServiceRequestStatus.APPROVED
    req.decided_by_user_id = hod.id
    req.decided_at = utcnow()
    req.rejection_reason = None

    db.session.add(
        ServiceRequestHistory(
            service_request_id=req.id,
            actor_user_id=hod.id,
            from_status=ServiceRequestStatus.PENDING.value,
            to_status=ServiceRequestStatus.APPROVED.value,
            note=clean_note,
        )
    )
    create_notifications_for_users(
        [req.requester_id],
        category="SERVICE_BOOKING",
        title=f"Service Request Approved: {req.title}",
        message=clean_note[:240],
        link_path="/services",
    )
    record_audit_log(
        action="SERVICE_REQUEST_APPROVED",
        actor_user_id=hod.id,
        entity_type="service_request",
        entity_id=req.id,
        details={"department_id": req.department_id},
    )
    db.session.commit()
    return req


def reject_service_request(request_id: int, hod: User, reason: str) -> ServiceRequest:
    """Reject a PENDING department service request with mandatory reason (assigned HOD only)."""
    req = db.session.get(ServiceRequest, request_id)
    if req is None:
        raise APIError("Service request not found.", status_code=404, code="NOT_FOUND")
    _assert_assigned_active_hod(req, hod)

    if req.status != ServiceRequestStatus.PENDING:
        raise APIError(
            f"Only PENDING requests can be rejected (current status: {req.status.value}).",
            status_code=400,
            code="INVALID_STATE",
        )

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise APIError(
            "A rejection reason is required before rejecting a service request.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    req.status = ServiceRequestStatus.REJECTED
    req.decided_by_user_id = hod.id
    req.decided_at = utcnow()
    req.rejection_reason = clean_reason

    db.session.add(
        ServiceRequestHistory(
            service_request_id=req.id,
            actor_user_id=hod.id,
            from_status=ServiceRequestStatus.PENDING.value,
            to_status=ServiceRequestStatus.REJECTED.value,
            note=clean_reason[:500],
        )
    )
    create_notifications_for_users(
        [req.requester_id],
        category="SERVICE_BOOKING",
        title=f"Service Request Rejected: {req.title}",
        message=f"Reason: {clean_reason}"[:240],
        link_path="/services",
    )
    record_audit_log(
        action="SERVICE_REQUEST_REJECTED",
        actor_user_id=hod.id,
        entity_type="service_request",
        entity_id=req.id,
        details={"department_id": req.department_id},
    )
    db.session.commit()
    return req


def cancel_service_request(request_id: int, student: User, note: str = "") -> ServiceRequest:
    """Allow the student requester to cancel their own PENDING service request."""
    req = db.session.get(ServiceRequest, request_id)
    if req is None:
        raise APIError("Service request not found.", status_code=404, code="NOT_FOUND")
    if req.requester_id != student.id:
        raise APIError(
            "Only the student who submitted this request can cancel it.",
            status_code=403,
            code="FORBIDDEN",
        )
    if req.status != ServiceRequestStatus.PENDING:
        raise APIError(
            "Only PENDING service requests can be cancelled.",
            status_code=400,
            code="INVALID_STATE",
        )

    clean_note = (note or "").strip()[:500] or "Cancelled by student."
    req.status = ServiceRequestStatus.CANCELLED

    db.session.add(
        ServiceRequestHistory(
            service_request_id=req.id,
            actor_user_id=student.id,
            from_status=ServiceRequestStatus.PENDING.value,
            to_status=ServiceRequestStatus.CANCELLED.value,
            note=clean_note,
        )
    )
    if req.assigned_hod_user_id and req.assigned_hod_user_id != student.id:
        create_notifications_for_users(
            [req.assigned_hod_user_id],
            category="SERVICE_BOOKING",
            title=f"Service Request Cancelled: {req.title}",
            message=clean_note[:240],
            link_path="/services",
        )
    record_audit_log(
        action="SERVICE_REQUEST_CANCELLED",
        actor_user_id=student.id,
        entity_type="service_request",
        entity_id=req.id,
    )
    db.session.commit()
    return req
