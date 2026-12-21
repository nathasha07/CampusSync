"""Department management endpoints (listing and admin CRUD)."""

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func

from app.extensions import db
from app.middleware.auth import require_auth, require_roles
from app.models.department import Department
from app.models.user import SystemRole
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
