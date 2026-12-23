"""Role-specific dashboard summary endpoints powered by live database queries."""

from flask import Blueprint, g, jsonify
from sqlalchemy import func

from app.extensions import db
from app.middleware.auth import require_auth
from app.models import (
    AcademicResource,
    AcademicResourceStatus,
    Bulletin,
    BulletinStatus,
    BulletinType,
    Complaint,
    ComplaintStatus,
    Department,
    FacultyDesignation,
    FacultyProfile,
    ImportBatch,
    LostFoundItem,
    LostFoundItemStatus,
    ResourceListing,
    ResourceRequest,
    ResourceRequestStatus,
    ResourceStatus,
    Ride,
    RideRequest,
    RideRequestStatus,
    RideStatus,
    ServiceRequest,
    ServiceRequestStatus,
    StudentProfile,
    SystemRole,
    User,
)
from app.services.bulletin_service import expire_due_bulletins, list_active_bulletins
from app.services.notification_service import count_unread_notifications

dashboard_bp = Blueprint("dashboard", __name__)


def _build_admin_summary() -> dict:
    total_students = User.query.filter_by(role=SystemRole.STUDENT, is_active=True).count()
    total_faculty = User.query.filter_by(role=SystemRole.FACULTY, is_active=True).count()
    total_hods = (
        FacultyProfile.query.join(User)
        .filter(User.is_active.is_(True), FacultyProfile.designation == FacultyDesignation.HOD)
        .count()
    )
    total_admins = User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).count()
    total_departments = Department.query.filter_by(is_active=True).count()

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

    departments = Department.query.filter_by(is_active=True).order_by(Department.code.asc()).all()
    department_stats = [
        {
            "id": dept.id,
            "code": dept.code,
            "name": dept.name,
            "student_count": student_counts.get(dept.id, 0),
            "faculty_count": faculty_counts.get(dept.id, 0),
        }
        for dept in departments
    ]

    recent_batches = ImportBatch.query.order_by(ImportBatch.created_at.desc()).limit(5).all()

    return {
        "counts": {
            "total_students": total_students,
            "total_faculty": total_faculty,
            "total_hods": total_hods,
            "total_admins": total_admins,
            "total_departments": total_departments,
        },
        "department_stats": department_stats,
        "recent_imports": [b.to_dict() for b in recent_batches],
        "module_queues": {
            "pending_complaints": Complaint.query.filter(
                Complaint.status.in_(
                    [
                        ComplaintStatus.SUBMITTED,
                        ComplaintStatus.UNDER_REVIEW,
                        ComplaintStatus.ASSIGNED,
                        ComplaintStatus.IN_PROGRESS,
                        ComplaintStatus.REOPENED,
                    ]
                )
            ).count(),
            "pending_service_requests": ServiceRequest.query.filter_by(
                status=ServiceRequestStatus.PENDING
            ).count(),
            "active_resource_listings": ResourceListing.query.filter_by(
                status=ResourceStatus.AVAILABLE
            ).count(),
            "open_lost_found": LostFoundItem.query.filter(
                LostFoundItem.status.in_(
                    [
                        LostFoundItemStatus.OPEN,
                        LostFoundItemStatus.CLAIM_PENDING,
                        LostFoundItemStatus.DISPUTED,
                    ]
                )
            ).count(),
            "active_bulletins": Bulletin.query.filter_by(
                status=BulletinStatus.PUBLISHED
            ).count(),
        },
    }


def _build_faculty_summary(user: User) -> dict:
    is_hod = user.designation == FacultyDesignation.HOD.value
    dept = user.faculty_profile.department if user.faculty_profile else None
    dept_student_count = (
        StudentProfile.query.filter_by(department_id=dept.id).count() if dept else 0
    )

    summary = {
        "is_hod": is_hod,
        "department": dept.to_dict() if dept else None,
        "department_student_count": dept_student_count,
        "published_notices": Bulletin.query.filter_by(
            author_id=user.id,
            content_type=BulletinType.NOTICE,
            status=BulletinStatus.PUBLISHED,
        ).count(),
        "published_events": Bulletin.query.filter_by(
            author_id=user.id,
            content_type=BulletinType.EVENT,
            status=BulletinStatus.PUBLISHED,
        ).count(),
        "active_rides": Ride.query.filter_by(owner_id=user.id, status=RideStatus.ACTIVE).count(),
    }
    if is_hod:
        if dept is not None:
            hod_query = ServiceRequest.query.filter_by(
                department_id=dept.id,
                assigned_hod_user_id=user.id,
            )
            summary["hod_service_requests"] = {
                "pending": hod_query.filter_by(status=ServiceRequestStatus.PENDING).count(),
                "approved": hod_query.filter_by(status=ServiceRequestStatus.APPROVED).count(),
                "rejected": hod_query.filter_by(status=ServiceRequestStatus.REJECTED).count(),
            }
        else:
            summary["hod_service_requests"] = {
                "pending": 0,
                "approved": 0,
                "rejected": 0,
            }
    return summary


def _build_student_summary(user: User) -> dict:
    dept = user.student_profile.department if user.student_profile else None
    visible_bulletins = list_active_bulletins(user)
    active_notices = sum(1 for b in visible_bulletins if b["content_type"] == "NOTICE")
    upcoming_events = sum(1 for b in visible_bulletins if b["content_type"] == "EVENT")
    return {
        "department": dept.to_dict() if dept else None,
        "semester": user.student_profile.semester if user.student_profile else None,
        "academic_year": user.student_profile.academic_year if user.student_profile else None,
        "activity": {
            "active_bulletins": active_notices,
            "upcoming_events": upcoming_events,
            "resource_requests": ResourceRequest.query.filter_by(
                requester_id=user.id, status=ResourceRequestStatus.PENDING
            ).count(),
            "lost_found_reports": LostFoundItem.query.filter(
                LostFoundItem.reporter_id == user.id,
                LostFoundItem.status != LostFoundItemStatus.REMOVED,
            ).count(),
            "ride_requests": RideRequest.query.filter(
                RideRequest.passenger_id == user.id,
                RideRequest.status.in_([RideRequestStatus.PENDING, RideRequestStatus.APPROVED]),
            ).count(),
            "open_complaints": Complaint.query.filter(
                Complaint.reporter_id == user.id,
                Complaint.status.notin_([ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED]),
            ).count(),
            "pending_service_requests": ServiceRequest.query.filter_by(
                requester_id=user.id, status=ServiceRequestStatus.PENDING
            ).count(),
            "academic_resources": (
                AcademicResource.query.filter_by(
                    department_id=dept.id,
                    status=AcademicResourceStatus.ACTIVE,
                ).count()
                if dept is not None
                else 0
            ),
        },
    }


@dashboard_bp.get("/summary")
@require_auth()
def get_dashboard_summary():
    """Return role-appropriate dashboard metrics and live database summaries."""
    expire_due_bulletins()
    user: User = g.current_user
    if user.role == SystemRole.ADMINISTRATOR:
        payload = _build_admin_summary()
    elif user.role == SystemRole.FACULTY:
        payload = _build_faculty_summary(user)
    else:
        payload = _build_student_summary(user)

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "role": user.role.value,
                    "designation": user.designation,
                    "unread_notifications": count_unread_notifications(user.id),
                    "summary": payload,
                },
            }
        ),
        200,
    )
