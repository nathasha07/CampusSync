"""Academic Resources business logic: uploads, subject browsing, downloads, reports, moderation."""

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.academic_resource import (
    AcademicResource,
    AcademicResourceReport,
    AcademicResourceStatus,
    AcademicResourceType,
)
from app.models.base import utcnow
from app.models.department import Department
from app.models.resource import ReportStatus
from app.models.user import SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.services.reputation_service import award_automated_contribution
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import delete_uploaded_file, save_uploaded_academic_file

ACADEMIC_UPLOAD_SUBFOLDER = "academic_resources"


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


def _parse_semester(raw) -> int:
    try:
        sem = int(raw)
    except (ValueError, TypeError) as exc:
        raise APIError(
            "semester must be an integer between 1 and 12.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc
    if sem < 1 or sem > 12:
        raise APIError(
            "semester must be between 1 and 12.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return sem


def _parse_department_id(raw) -> int:
    try:
        dept_id = int(raw)
    except (ValueError, TypeError) as exc:
        raise APIError(
            "Valid department_id is required.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc
    dept = db.session.get(Department, dept_id)
    if dept is None or not dept.is_active:
        raise APIError(
            "Selected department does not exist or is inactive.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return dept.id


def _assert_can_view(resource: AcademicResource, user: User) -> None:
    if (
        resource.status == AcademicResourceStatus.ACTIVE
        or user.role == SystemRole.ADMINISTRATOR
        or resource.uploader_id == user.id
    ):
        return
    raise APIError(
        "This academic resource has been removed and is no longer available.",
        status_code=403,
        code="FORBIDDEN",
    )


def _assert_owner_or_admin(resource: AcademicResource, user: User, action: str) -> None:
    if user.role == SystemRole.ADMINISTRATOR or resource.uploader_id == user.id:
        return
    raise APIError(
        f"Only the uploader or an administrator can {action} this resource.",
        status_code=403,
        code="FORBIDDEN",
    )


def list_academic_resources(
    user: User,
    scope: str = "all",
    department_id: str = "",
    semester: str = "",
    resource_type: str = "",
    subject: str = "",
    q: str = "",
    include_removed: bool = False,
) -> list[dict]:
    """Search and filter academic resources while enforcing moderation visibility rules."""
    normalized_scope = (scope or "all").strip().lower()
    query = AcademicResource.query

    if normalized_scope == "mine":
        query = query.filter(AcademicResource.uploader_id == user.id)
    else:
        if not (include_removed and user.role == SystemRole.ADMINISTRATOR):
            query = query.filter(AcademicResource.status == AcademicResourceStatus.ACTIVE)

    if department_id:
        try:
            query = query.filter(AcademicResource.department_id == int(department_id))
        except ValueError as exc:
            raise APIError(
                "Invalid department_id filter.", status_code=400, code="VALIDATION_ERROR"
            ) from exc

    if semester:
        query = query.filter(AcademicResource.semester == _parse_semester(semester))

    if resource_type:
        query = query.filter(
            AcademicResource.resource_type
            == _parse_enum(AcademicResourceType, resource_type, "resource_type")
        )

    if subject:
        pattern = f"%{subject.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(AcademicResource.subject_name).like(pattern),
                func.lower(func.coalesce(AcademicResource.subject_code, "")).like(pattern),
            )
        )

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(AcademicResource.title).like(pattern),
                func.lower(AcademicResource.description).like(pattern),
                func.lower(AcademicResource.subject_name).like(pattern),
                func.lower(func.coalesce(AcademicResource.subject_code, "")).like(pattern),
                func.lower(AcademicResource.original_filename).like(pattern),
            )
        )

    items = query.order_by(AcademicResource.created_at.desc()).all()
    return [r.to_dict() for r in items]


def list_subjects(department_id: str = "", semester: str = "") -> list[dict]:
    """Return distinct subjects with active resource counts for subject-wise browsing."""
    query = db.session.query(
        AcademicResource.subject_name,
        AcademicResource.subject_code,
        func.count(AcademicResource.id),
    ).filter(AcademicResource.status == AcademicResourceStatus.ACTIVE)

    if department_id:
        try:
            query = query.filter(AcademicResource.department_id == int(department_id))
        except ValueError as exc:
            raise APIError(
                "Invalid department_id filter.", status_code=400, code="VALIDATION_ERROR"
            ) from exc
    if semester:
        query = query.filter(AcademicResource.semester == _parse_semester(semester))

    rows = (
        query.group_by(AcademicResource.subject_name, AcademicResource.subject_code)
        .order_by(AcademicResource.subject_name.asc())
        .all()
    )
    return [
        {"subject_name": name, "subject_code": code, "resource_count": count}
        for name, code, count in rows
    ]


def get_academic_resource(resource_id: int, user: User) -> AcademicResource:
    resource = db.session.get(AcademicResource, resource_id)
    if resource is None:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")
    _assert_can_view(resource, user)
    return resource


def upload_academic_resource(
    uploader: User,
    data: dict,
    file_storage: FileStorage | None,
) -> AcademicResource:
    """Validate metadata + file content and persist a new academic resource."""
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    subject_name = (data.get("subject_name") or "").strip()
    subject_code = (data.get("subject_code") or "").strip().upper()[:30] or None

    if not title or not description or not subject_name:
        raise APIError(
            "title, description, and subject_name are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    dept_id = _parse_department_id(data.get("department_id"))
    semester = _parse_semester(data.get("semester"))
    resource_type = _parse_enum(
        AcademicResourceType, data.get("resource_type", ""), "resource_type"
    )

    if file_storage is None or not file_storage.filename:
        raise APIError(
            "A resource file is required.",
            status_code=400,
            code="FILE_REQUIRED",
        )

    file_meta = save_uploaded_academic_file(file_storage, ACADEMIC_UPLOAD_SUBFOLDER)
    stored_name = str(file_meta["file_filename"])

    try:
        resource = AcademicResource(
            uploader_id=uploader.id,
            department_id=dept_id,
            semester=semester,
            subject_code=subject_code,
            subject_name=subject_name[:150],
            title=title[:200],
            description=description,
            resource_type=resource_type,
            file_filename=stored_name,
            original_filename=str(file_meta["original_filename"]),
            file_extension=str(file_meta["file_extension"]),
            file_size_bytes=int(file_meta["file_size_bytes"]),
            mime_type=str(file_meta["mime_type"]),
            download_count=0,
            status=AcademicResourceStatus.ACTIVE,
        )
        db.session.add(resource)
        db.session.flush()
        record_audit_log(
            action="ACADEMIC_RESOURCE_UPLOADED",
            actor_user_id=uploader.id,
            entity_type="academic_resource",
            entity_id=resource.id,
            details={
                "department_id": dept_id,
                "semester": semester,
                "resource_type": resource_type.value,
                "extension": resource.file_extension,
                "size_bytes": resource.file_size_bytes,
            },
        )
        db.session.commit()
        return resource
    except Exception:
        db.session.rollback()
        delete_uploaded_file(ACADEMIC_UPLOAD_SUBFOLDER, stored_name)
        raise


def update_academic_resource(
    resource_id: int,
    actor: User,
    data: dict,
) -> AcademicResource:
    """Edit academic resource metadata (uploader or ADMINISTRATOR only)."""
    resource = db.session.get(AcademicResource, resource_id)
    if resource is None:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")
    _assert_owner_or_admin(resource, actor, "edit")

    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            raise APIError("title cannot be empty.", status_code=400, code="VALIDATION_ERROR")
        resource.title = title[:200]
    if "description" in data:
        desc = (data.get("description") or "").strip()
        if not desc:
            raise APIError("description cannot be empty.", status_code=400, code="VALIDATION_ERROR")
        resource.description = desc
    if "subject_name" in data:
        sname = (data.get("subject_name") or "").strip()
        if not sname:
            raise APIError("subject_name cannot be empty.", status_code=400, code="VALIDATION_ERROR")
        resource.subject_name = sname[:150]
    if "subject_code" in data:
        resource.subject_code = (data.get("subject_code") or "").strip().upper()[:30] or None
    if "semester" in data:
        resource.semester = _parse_semester(data.get("semester"))
    if "department_id" in data:
        resource.department_id = _parse_department_id(data.get("department_id"))
    if "resource_type" in data:
        resource.resource_type = _parse_enum(
            AcademicResourceType, data.get("resource_type", ""), "resource_type"
        )

    verification_reset = False
    if resource.is_verified:
        resource.is_verified = False
        resource.verified_by_id = None
        resource.verified_at = None
        resource.verification_note = None
        verification_reset = True

    record_audit_log(
        action="ACADEMIC_RESOURCE_UPDATED",
        actor_user_id=actor.id,
        entity_type="academic_resource",
        entity_id=resource.id,
        details={
            "updated_keys": sorted(data.keys()),
            "verification_reset": verification_reset,
        },
    )
    db.session.commit()
    return resource


def verify_academic_resource(
    resource_id: int,
    admin: User,
    note: str = "",
) -> dict:
    """Administrator verifies an ACTIVE academic resource; awards +20 once to student uploader."""
    if admin.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only administrators can verify academic resources.",
            status_code=403,
            code="FORBIDDEN",
        )

    resource = AcademicResource.query.filter_by(id=resource_id).with_for_update().first()
    if resource is None:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")
    if resource.status != AcademicResourceStatus.ACTIVE:
        raise APIError(
            "Only ACTIVE academic resources can be verified.",
            status_code=400,
            code="INVALID_STATE",
        )
    if resource.uploader_id == admin.id:
        raise APIError(
            "You cannot verify your own uploaded resource.",
            status_code=400,
            code="SELF_VERIFICATION_BLOCKED",
        )
    if resource.is_verified:
        raise APIError(
            "This academic resource is already verified.",
            status_code=409,
            code="ALREADY_VERIFIED",
        )

    if note is not None and not isinstance(note, str):
        raise APIError(
            "Verification note must be a string.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    stripped_note = (note or "").strip()
    if len(stripped_note) > 500:
        raise APIError(
            "Verification note must be 500 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    clean_note = stripped_note or None
    resource.is_verified = True
    resource.verified_by_id = admin.id
    resource.verified_at = utcnow()
    resource.verification_note = clean_note

    award_event = award_automated_contribution(
        rule_code="ACADEMIC_RESOURCE_VERIFIED",
        recipient=resource.uploader,
        source_entity_type="academic_resource",
        source_entity_id=resource.id,
        summary=f"Verified academic resource: {resource.title}",
        actor_user_id=admin.id,
    )

    create_notifications_for_users(
        [resource.uploader_id],
        category="ACADEMIC_RESOURCE",
        title=f"Resource Verified: {resource.title}",
        message=clean_note[:240] if clean_note else "Your uploaded resource was verified by an administrator.",
        link_path="/academic-resources",
    )
    record_audit_log(
        action="ACADEMIC_RESOURCE_VERIFIED",
        actor_user_id=admin.id,
        entity_type="academic_resource",
        entity_id=resource.id,
        details={
            "uploader_id": resource.uploader_id,
            "note": clean_note,
            "reputation_awarded": award_event is not None,
        },
    )
    db.session.commit()
    return {
        "resource": resource,
        "reputation_awarded": award_event is not None,
        "contribution_event": award_event,
    }


def remove_academic_resource(
    resource_id: int,
    actor: User,
    note: str = "",
) -> AcademicResource:
    """Soft-remove an academic resource (uploader or ADMINISTRATOR only)."""
    resource = db.session.get(AcademicResource, resource_id)
    if resource is None:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")
    _assert_owner_or_admin(resource, actor, "remove")

    if resource.status == AcademicResourceStatus.REMOVED:
        return resource

    clean_note = (note or "").strip()[:500] or None
    resource.status = AcademicResourceStatus.REMOVED
    if actor.role == SystemRole.ADMINISTRATOR:
        resource.moderation_note = clean_note or "Removed by administrator."
        resource.moderated_by_id = actor.id
        resource.moderated_at = utcnow()
        if resource.uploader_id != actor.id:
            create_notifications_for_users(
                [resource.uploader_id],
                category="ACADEMIC_RESOURCE",
                title=f"Resource Removed: {resource.title}",
                message=resource.moderation_note[:240],
                link_path="/academic-resources",
            )

    record_audit_log(
        action="ACADEMIC_RESOURCE_REMOVED",
        actor_user_id=actor.id,
        entity_type="academic_resource",
        entity_id=resource.id,
        details={"by_admin": actor.role == SystemRole.ADMINISTRATOR, "note": clean_note},
    )
    db.session.commit()
    return resource


def restore_academic_resource(
    resource_id: int,
    admin: User,
    note: str = "",
) -> AcademicResource:
    """Restore a previously removed academic resource (ADMINISTRATOR only)."""
    resource = db.session.get(AcademicResource, resource_id)
    if resource is None:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")

    resource.status = AcademicResourceStatus.ACTIVE
    resource.moderation_note = (note or "").strip()[:500] or "Restored by administrator."
    resource.moderated_by_id = admin.id
    resource.moderated_at = utcnow()

    if resource.uploader_id != admin.id:
        create_notifications_for_users(
            [resource.uploader_id],
            category="ACADEMIC_RESOURCE",
            title=f"Resource Restored: {resource.title}",
            message=resource.moderation_note[:240],
            link_path="/academic-resources",
        )
    record_audit_log(
        action="ACADEMIC_RESOURCE_RESTORED",
        actor_user_id=admin.id,
        entity_type="academic_resource",
        entity_id=resource.id,
    )
    db.session.commit()
    return resource


def increment_download_count(resource: AcademicResource) -> None:
    """Atomically increment the resource download counter."""
    AcademicResource.query.filter_by(id=resource.id).update(
        {AcademicResource.download_count: AcademicResource.download_count + 1},
        synchronize_session=False,
    )
    db.session.commit()


def report_academic_resource(
    resource_id: int,
    reporter: User,
    reason: str,
) -> AcademicResourceReport:
    """Flag an active academic resource for admin moderation."""
    resource = db.session.get(AcademicResource, resource_id)
    if resource is None or resource.status != AcademicResourceStatus.ACTIVE:
        raise APIError("Academic resource not found.", status_code=404, code="NOT_FOUND")
    if resource.uploader_id == reporter.id:
        raise APIError(
            "You cannot report your own uploaded resource.",
            status_code=400,
            code="SELF_REPORT_BLOCKED",
        )

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise APIError("A report reason is required.", status_code=400, code="VALIDATION_ERROR")

    existing = AcademicResourceReport.query.filter_by(
        academic_resource_id=resource.id,
        reporter_id=reporter.id,
        status=ReportStatus.OPEN,
    ).first()
    if existing is not None:
        raise APIError(
            "You already have an open report for this resource.",
            status_code=409,
            code="DUPLICATE_REPORT",
        )

    report = AcademicResourceReport(
        academic_resource_id=resource.id,
        reporter_id=reporter.id,
        reason=clean_reason[:500],
        status=ReportStatus.OPEN,
    )
    db.session.add(report)
    db.session.flush()

    admin_ids = [
        u.id for u in User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).all()
    ]
    if admin_ids:
        create_notifications_for_users(
            admin_ids,
            category="ACADEMIC_RESOURCE",
            title=f"Resource Reported: {resource.title}",
            message=clean_reason[:240],
            link_path="/academic-resources",
        )
    record_audit_log(
        action="ACADEMIC_RESOURCE_REPORTED",
        actor_user_id=reporter.id,
        entity_type="academic_resource_report",
        entity_id=report.id,
        details={"resource_id": resource.id},
    )
    db.session.commit()
    return report


def list_reports_for_admin(status_filter: str = "") -> list[dict]:
    """Return academic resource moderation reports for administrators."""
    query = AcademicResourceReport.query
    if status_filter:
        query = query.filter(
            AcademicResourceReport.status
            == _parse_enum(ReportStatus, status_filter, "status")
        )
    items = query.order_by(AcademicResourceReport.created_at.desc()).all()
    return [r.to_dict() for r in items]


def resolve_report(
    report_id: int,
    admin: User,
    action_raw: str,
    resolution_note: str,
) -> AcademicResourceReport:
    """Resolve an open report by dismissing it or removing the reported resource."""
    report = db.session.get(AcademicResourceReport, report_id)
    if report is None:
        raise APIError("Report not found.", status_code=404, code="NOT_FOUND")
    if report.status != ReportStatus.OPEN:
        raise APIError(
            "This report has already been reviewed.",
            status_code=400,
            code="INVALID_STATE",
        )

    action = (action_raw or "").strip().upper()
    if action not in ("DISMISS", "REMOVE_RESOURCE"):
        raise APIError(
            "action must be DISMISS or REMOVE_RESOURCE.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    clean_note = (resolution_note or "").strip()
    if not clean_note:
        raise APIError(
            "A resolution note is required when moderating a report.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    now = utcnow()
    resource = report.resource
    report.reviewed_by_id = admin.id
    report.resolution_note = clean_note[:500]
    report.reviewed_at = now

    if action == "DISMISS":
        report.status = ReportStatus.DISMISSED
        notif_title = f"Report Dismissed: {resource.title if resource else 'Resource'}"
        notify_ids = [report.reporter_id]
    else:
        report.status = ReportStatus.RESOLVED
        if resource is not None:
            resource.status = AcademicResourceStatus.REMOVED
            resource.moderation_note = clean_note[:500]
            resource.moderated_by_id = admin.id
            resource.moderated_at = now
        notif_title = f"Resource Removed: {resource.title if resource else 'Resource'}"
        notify_ids = [report.reporter_id]
        if resource is not None and resource.uploader_id != admin.id:
            notify_ids.append(resource.uploader_id)

    create_notifications_for_users(
        [uid for uid in notify_ids if uid != admin.id],
        category="ACADEMIC_RESOURCE",
        title=notif_title,
        message=clean_note[:240],
        link_path="/academic-resources",
    )
    record_audit_log(
        action="ACADEMIC_RESOURCE_REPORT_RESOLVED",
        actor_user_id=admin.id,
        entity_type="academic_resource_report",
        entity_id=report.id,
        details={"moderation_action": action, "resource_id": report.academic_resource_id},
    )
    db.session.commit()
    return report
