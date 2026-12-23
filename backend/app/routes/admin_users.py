"""Administrator user management routes."""

from flask import Blueprint, g, jsonify, request

from app.middleware.auth import require_roles
from app.models.user import SystemRole
from app.services.admin_user_service import (
    create_single_user,
    reset_user_temporary_password,
    search_users,
    update_user_account,
)
from app.utils.errors import APIError

admin_users_bp = Blueprint("admin_users", __name__)


def _require_json_object() -> dict:
    payload = request.get_json(silent=True)
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise APIError(
            "Request body must be a JSON object.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return payload


@admin_users_bp.get("/")
@require_roles(SystemRole.ADMINISTRATOR)
def list_users():
    """Search, filter, and paginate campus user accounts."""
    dept_raw = request.args.get("department_id")
    dept_id = (
        int(dept_raw)
        if dept_raw and dept_raw.isascii() and dept_raw.isdigit()
        else None
    )
    result = search_users(
        q=request.args.get("q", ""),
        role=request.args.get("role", ""),
        department_id=dept_id,
        is_active=request.args.get("is_active", ""),
        page=request.args.get("page", 1, type=int),
        per_page=request.args.get("per_page", 20, type=int),
    )
    return jsonify({"success": True, "data": result}), 200


@admin_users_bp.post("/")
@require_roles(SystemRole.ADMINISTRATOR)
def create_user():
    """Create a single user account and return a one-time credential report token."""
    payload = _require_json_object()
    user, report_token = create_single_user(payload, g.current_user.id)
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "user": user.to_dict(),
                    "credential_report_token": report_token,
                },
            }
        ),
        201,
    )


@admin_users_bp.patch("/<int:user_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def patch_user(user_id: int):
    """Update user status, profile, department, designation, or role."""
    payload = _require_json_object()
    user = update_user_account(user_id, payload, g.current_user.id)
    return jsonify({"success": True, "data": {"user": user.to_dict()}}), 200


@admin_users_bp.post("/<int:user_id>/reset-password")
@require_roles(SystemRole.ADMINISTRATOR)
def reset_password(user_id: int):
    """Generate a new temporary password and return a one-time retrieval token."""
    user, report_token = reset_user_temporary_password(user_id, g.current_user.id)
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "user": user.to_dict(),
                    "credential_report_token": report_token,
                },
            }
        ),
        200,
    )
