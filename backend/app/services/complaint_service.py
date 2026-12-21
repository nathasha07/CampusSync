"""Complaint Management service: submission, assignment, history, resolution, and alerts."""

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
from app.models.complaint import (
    Complaint,
    ComplaintCategory,
    ComplaintHistory,
    ComplaintStatus,
)
from app.models.department import Department
from app.models.user import SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import save_uploaded_attachment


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


def _assert_can_view(complaint: Complaint, user: User) -> None:
    if (
        user.role == SystemRole.ADMINISTRATOR
        or complaint.reporter_id == user.id
        or complaint.assigned_to_user_id == user.id
    ):
        return
    raise APIError(
        "You do not have permission to view this complaint.",
        status_code=403,
        code="FORBIDDEN",
    )


def submit_complaint(
    reporter: User, data: dict, attachment: FileStorage | None = None
) -> Complaint:
    """Submit a new campus complaint and alert administrators."""
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        raise APIError("title and description are required.", status_code=400, code="VALIDATION_ERROR")

    category = _parse_enum(ComplaintCategory, data.get("category", ""), "category")
    location_hint = (data.get("location_hint") or "").strip()[:200] or None

    attachment_filename = None
    if attachment and attachment.filename:
        attachment_filename = save_uploaded_attachment(attachment, "complaints")

    complaint = Complaint(
        reporter_id=reporter.id,
        title=title[:200],
        description=description,
        category=category,
        location_hint=location_hint,
        attachment_filename=attachment_filename,
        status=ComplaintStatus.SUBMITTED,
    )
    db.session.add(complaint)
    db.session.flush()

    db.session.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            actor_user_id=reporter.id,
            from_status=None,
            to_status=ComplaintStatus.SUBMITTED.value,
            note="Complaint submitted.",
        )
    )

    admin_ids = [
        u.id
        for u in User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).all()
        if u.id != reporter.id
    ]
    if admin_ids:
        create_notifications_for_users(
            admin_ids,
            category="COMPLAINT",
            title=f"New Complaint: {complaint.title}",
            message=f"Category: {category.value}",
            link_path="/complaints",
        )

    record_audit_log(
        action="COMPLAINT_SUBMITTED",
        actor_user_id=reporter.id,
        entity_type="complaint",
        entity_id=complaint.id,
        details={"category": category.value},
    )
    db.session.commit()
    return complaint


def list_complaints_for_user(
    user: User,
    scope: str = "mine",
    status: str = "",
    category: str = "",
    q: str = "",
) -> list[dict]:
    """List complaints filtered by authorized scope ('mine', 'assigned', or 'all')."""
    normalized_scope = (scope or "mine").strip().lower()
    query = Complaint.query

    if normalized_scope == "all":
        if user.role != SystemRole.ADMINISTRATOR:
            raise APIError(
                "Only administrators can view all campus complaints.",
                status_code=403,
                code="FORBIDDEN",
            )
    elif normalized_scope == "assigned":
        if user.role not in (SystemRole.FACULTY, SystemRole.ADMINISTRATOR):
            raise APIError(
                "Only faculty or administrators can view assigned complaints.",
                status_code=403,
                code="FORBIDDEN",
            )
        query = query.filter(Complaint.assigned_to_user_id == user.id)
    else:
        query = query.filter(Complaint.reporter_id == user.id)

    if status:
        query = query.filter(
            Complaint.status == _parse_enum(ComplaintStatus, status, "status")
        )
    if category:
        query = query.filter(
            Complaint.category == _parse_enum(ComplaintCategory, category, "category")
        )
    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Complaint.title).like(pattern),
                func.lower(Complaint.description).like(pattern),
            )
        )

    items = query.order_by(Complaint.created_at.desc()).all()
    return [c.to_dict(include_history=True) for c in items]


def get_complaint_detail(complaint_id: int, user: User) -> Complaint:
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise APIError("Complaint not found.", status_code=404, code="NOT_FOUND")
    _assert_can_view(complaint, user)
    return complaint


def assign_complaint(
    complaint_id: int,
    admin: User,
    department_id: int | None,
    assignee_user_id: int | None,
    note: str = "",
) -> Complaint:
    """Assign a complaint to a responsible department and/or staff member (Admin only)."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise APIError("Complaint not found.", status_code=404, code="NOT_FOUND")

    if not department_id and not assignee_user_id:
        raise APIError(
            "Provide at least an assigned_department_id or assigned_to_user_id.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    if department_id is not None:
        dept = db.session.get(Department, int(department_id))
        if dept is None:
            raise APIError("Selected department not found.", status_code=422, code="VALIDATION_ERROR")
        complaint.assigned_department_id = dept.id

    if assignee_user_id is not None:
        assignee = db.session.get(User, int(assignee_user_id))
        if assignee is None or not assignee.is_active or assignee.role == SystemRole.STUDENT:
            raise APIError(
                "Assignee must be an active faculty member or administrator.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        complaint.assigned_to_user_id = assignee.id

    old_status = complaint.status.value
    complaint.status = ComplaintStatus.ASSIGNED

    db.session.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            actor_user_id=admin.id,
            from_status=old_status,
            to_status=ComplaintStatus.ASSIGNED.value,
            note=(note or "Assigned for investigation.")[:500],
        )
    )

    notify_ids = [complaint.reporter_id]
    if complaint.assigned_to_user_id and complaint.assigned_to_user_id != admin.id:
        notify_ids.append(complaint.assigned_to_user_id)
    create_notifications_for_users(
        notify_ids,
        category="COMPLAINT",
        title=f"Complaint Assigned: {complaint.title}",
        message=(note or "Complaint has been assigned for review.")[:240],
        link_path="/complaints",
    )

    record_audit_log(
        action="COMPLAINT_ASSIGNED",
        actor_user_id=admin.id,
        entity_type="complaint",
        entity_id=complaint.id,
        details={
            "department_id": complaint.assigned_department_id,
            "assigned_to_user_id": complaint.assigned_to_user_id,
        },
    )
    db.session.commit()
    return complaint


def update_complaint_status(
    complaint_id: int,
    actor: User,
    new_status_raw: str,
    staff_response: str | None = None,
    resolution_remarks: str | None = None,
) -> Complaint:
    """Update complaint progress, response, or resolution (Admin or assigned staff)."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise APIError("Complaint not found.", status_code=404, code="NOT_FOUND")

    if actor.role != SystemRole.ADMINISTRATOR and complaint.assigned_to_user_id != actor.id:
        raise APIError(
            "Only administrators or assigned staff can update this complaint.",
            status_code=403,
            code="FORBIDDEN",
        )

    new_status = _parse_enum(ComplaintStatus, new_status_raw, "status")
    if new_status in (ComplaintStatus.SUBMITTED, ComplaintStatus.REOPENED):
        raise APIError(
            f"Staff cannot manually transition complaint to {new_status.value}.",
            status_code=400,
            code="INVALID_STATE",
        )

    resp_clean = (staff_response or "").strip() or None
    remarks_clean = (resolution_remarks or "").strip() or None

    if new_status == ComplaintStatus.REJECTED and not (remarks_clean or resp_clean):
        raise APIError(
            "Provide remarks or a response reason when rejecting a complaint.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    old_status = complaint.status.value
    complaint.status = new_status
    if resp_clean is not None:
        complaint.staff_response = resp_clean
    if remarks_clean is not None:
        complaint.resolution_remarks = remarks_clean

    if new_status == ComplaintStatus.RESOLVED:
        complaint.resolved_at = utcnow()
    elif new_status in (ComplaintStatus.UNDER_REVIEW, ComplaintStatus.IN_PROGRESS):
        complaint.resolved_at = None

    note_text = remarks_clean or resp_clean or f"Status updated to {new_status.value}."
    db.session.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            actor_user_id=actor.id,
            from_status=old_status,
            to_status=new_status.value,
            note=note_text[:500],
        )
    )

    if complaint.reporter_id != actor.id:
        create_notifications_for_users(
            [complaint.reporter_id],
            category="COMPLAINT",
            title=f"Complaint {new_status.value}: {complaint.title}",
            message=note_text[:240],
            link_path="/complaints",
        )

    record_audit_log(
        action="COMPLAINT_STATUS_UPDATED",
        actor_user_id=actor.id,
        entity_type="complaint",
        entity_id=complaint.id,
        details={"from": old_status, "to": new_status.value},
    )
    db.session.commit()
    return complaint


def reopen_complaint(complaint_id: int, reporter: User, reason: str) -> Complaint:
    """Allow the original reporter to reopen a RESOLVED or REJECTED complaint."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise APIError("Complaint not found.", status_code=404, code="NOT_FOUND")
    if complaint.reporter_id != reporter.id:
        raise APIError("Only the complaint reporter can reopen it.", status_code=403, code="FORBIDDEN")
    if complaint.status not in (ComplaintStatus.RESOLVED, ComplaintStatus.REJECTED):
        raise APIError(
            "Only RESOLVED or REJECTED complaints can be reopened.",
            status_code=400,
            code="INVALID_STATE",
        )

    cleaned = (reason or "").strip()
    if not cleaned:
        raise APIError("A reason is required to reopen a complaint.", status_code=400, code="VALIDATION_ERROR")

    old_status = complaint.status.value
    complaint.status = ComplaintStatus.REOPENED
    complaint.resolved_at = None

    db.session.add(
        ComplaintHistory(
            complaint_id=complaint.id,
            actor_user_id=reporter.id,
            from_status=old_status,
            to_status=ComplaintStatus.REOPENED.value,
            note=cleaned[:500],
        )
    )

    notify_ids = [
        u.id for u in User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).all()
    ]
    if complaint.assigned_to_user_id:
        notify_ids.append(complaint.assigned_to_user_id)
    create_notifications_for_users(
        [uid for uid in notify_ids if uid != reporter.id],
        category="COMPLAINT",
        title=f"Complaint Reopened: {complaint.title}",
        message=cleaned[:240],
        link_path="/complaints",
    )

    db.session.commit()
    return complaint
