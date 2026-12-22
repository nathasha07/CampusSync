"""Department management endpoints (listing and admin CRUD)."""

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func

from app.extensions import db
from app.middleware.auth import require_auth, require_roles
from app.models.academic_resource import AcademicResource
from app.models.bulletin import Bulletin
from app.models.campus_map import CampusRoom
from app.models.complaint import Complaint
from app.models.department import Department
from app.models.service_booking import ServiceRequest
from app.models.user import FacultyDesignation, FacultyProfile, StudentProfile, SystemRole
from app.utils.audit import record_audit_log
from app.utils.errors import APIError

departments_bp = Blueprint("departments", __name__)


@departments_bp.get("/")
@require_auth()
def list_departments():
    """List campus departments (all authenticated users see active; admins can include inactive)."""
    include_inactive = (
        request.args.get("include_inactive", "false").lower() == "true"
        and g.current_user.role == SystemRole.ADMINISTRATOR
    )
    query = Department.query
    if not include_inactive:
        query = query.filter_by(is_active=True)

    departments = query.order_by(Department.code.asc()).all()
    return jsonify(
        {
            "success": True,
            "data": {"departments": [dept.to_dict() for dept in departments]},
        }
    )


@departments_bp.post("/")
@require_roles(SystemRole.ADMINISTRATOR)
def create_department():
    """Create a new academic department (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    code = (payload.get("code") or "").strip().upper()
    name = (payload.get("name") or "").strip()

    if not code or not name:
        raise APIError(
            "Both department code and name are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(code) > 20:
        raise APIError(
            "Department code must be 20 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    existing = Department.query.filter(
        (func.lower(Department.code) == code.lower())
        | (func.lower(Department.name) == name.lower())
    ).first()
    if existing is not None:
        raise APIError(
            f"Department '{code}' or name '{name}' already exists.",
            status_code=409,
            code="DUPLICATE_DEPARTMENT",
        )

    dept = Department(code=code, name=name, is_active=True)
    db.session.add(dept)
    db.session.flush()

    record_audit_log(
        action="DEPARTMENT_CREATED",
        actor_user_id=g.current_user.id,
        entity_type="department",
        entity_id=dept.id,
        details={"code": dept.code, "name": dept.name},
    )
    db.session.commit()

    return jsonify({"success": True, "data": {"department": dept.to_dict()}}), 201


@departments_bp.patch("/<int:dept_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def update_department(dept_id: int):
    """Update department code, name, or active status (ADMINISTRATOR only)."""
    dept = db.session.get(Department, dept_id)
    if dept is None:
        raise APIError("Department not found.", status_code=404, code="NOT_FOUND")

    payload = request.get_json(silent=True) or {}
    if "code" in payload:
        new_code = (payload.get("code") or "").strip().upper()
        if not new_code or len(new_code) > 20:
            raise APIError(
                "Department code must be between 1 and 20 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        conflict = Department.query.filter(
            func.lower(Department.code) == new_code.lower(),
            Department.id != dept.id,
        ).first()
        if conflict is not None:
            raise APIError(
                f"Department code '{new_code}' is already in use.",
                status_code=409,
                code="DUPLICATE_DEPARTMENT",
            )
        dept.code = new_code

    if "name" in payload:
        new_name = (payload.get("name") or "").strip()
        if not new_name:
            raise APIError(
                "Department name cannot be empty.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        conflict = Department.query.filter(
            func.lower(Department.name) == new_name.lower(),
            Department.id != dept.id,
        ).first()
        if conflict is not None:
            raise APIError(
                f"Department name '{new_name}' is already in use.",
                status_code=409,
                code="DUPLICATE_DEPARTMENT",
            )
        dept.name = new_name

    if "is_active" in payload:
        dept.is_active = bool(payload.get("is_active"))

    record_audit_log(
        action="DEPARTMENT_UPDATED",
        actor_user_id=g.current_user.id,
        entity_type="department",
        entity_id=dept.id,
        details=dept.to_dict(),
    )
    db.session.commit()
    return jsonify({"success": True, "data": {"department": dept.to_dict()}}), 200


@departments_bp.delete("/<int:dept_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def delete_department(dept_id: int):
    """Permanently delete an inactive department only if zero linked records exist."""
    dept = db.session.get(Department, dept_id)
    if dept is None:
        raise APIError("Department not found.", status_code=404, code="NOT_FOUND")

    if dept.is_active:
        raise APIError(
            f"Department '{dept.code}' is currently active. Deactivate it before deleting.",
            status_code=400,
            code="DEPARTMENT_ACTIVE",
        )

    students_count = StudentProfile.query.filter_by(department_id=dept.id).count()
    faculty_count = FacultyProfile.query.filter_by(department_id=dept.id).count()
    hod_count = FacultyProfile.query.filter_by(
        department_id=dept.id, designation=FacultyDesignation.HOD
    ).count()
    academic_resources_count = AcademicResource.query.filter_by(department_id=dept.id).count()
    service_requests_count = ServiceRequest.query.filter_by(department_id=dept.id).count()
    bulletins_count = Bulletin.query.filter_by(department_id=dept.id).count()
    complaints_count = Complaint.query.filter_by(assigned_department_id=dept.id).count()
    rooms_count = CampusRoom.query.filter_by(department_id=dept.id).count()

    blockers: list[str] = []
    details: dict[str, int] = {}
    if students_count:
        blockers.append(f"{students_count} student(s)")
        details["students"] = students_count
    if faculty_count:
        label = f"{faculty_count} faculty member(s)"
        if hod_count:
            label += f" (including {hod_count} HOD)"
            details["hods"] = hod_count
        blockers.append(label)
        details["faculty"] = faculty_count
    if academic_resources_count:
        blockers.append(f"{academic_resources_count} academic resource(s)")
        details["academic_resources"] = academic_resources_count
    if service_requests_count:
        blockers.append(f"{service_requests_count} service request(s)")
        details["service_requests"] = service_requests_count
    if bulletins_count:
        blockers.append(f"{bulletins_count} bulletin notice/event record(s)")
        details["bulletins"] = bulletins_count
    if complaints_count:
        blockers.append(f"{complaints_count} complaint(s)")
        details["complaints"] = complaints_count
    if rooms_count:
        blockers.append(f"{rooms_count} campus map room(s)")
        details["rooms"] = rooms_count

    if blockers:
        raise APIError(
            f"Cannot delete department '{dept.code}' because it is still linked to: "
            + ", ".join(blockers)
            + ". Reassign or remove those records first.",
            status_code=409,
            code="DEPARTMENT_IN_USE",
            details=details,
        )

    snapshot = dept.to_dict()
    db.session.delete(dept)
    record_audit_log(
        action="DEPARTMENT_DELETED",
        actor_user_id=g.current_user.id,
        entity_type="department",
        entity_id=snapshot["id"],
        details=snapshot,
    )
    db.session.commit()
    return jsonify({"success": True, "data": {"deleted_department": snapshot}}), 200
