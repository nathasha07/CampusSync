"""Authentication, first-login password change, and RBAC verification routes."""

from flask import Blueprint, g, jsonify, request

from app.extensions import limiter
from app.middleware.auth import (
    require_auth,
    require_faculty_designation,
    require_roles,
)
from app.models.user import FacultyDesignation, SystemRole
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    logout_user,
)
from app.utils.errors import APIError

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():
    """Authenticate an existing student, faculty member, or administrator."""
    payload = request.get_json(silent=True) or {}
    identifier = (payload.get("identifier") or payload.get("email") or "").strip()
    password = payload.get("password") or ""

    if not identifier or not password:
        raise APIError(
            "Both identifier (institutional email or ID) and password are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    user, access_token = authenticate_user(identifier, password)
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "access_token": access_token,
                    "token_type": "Bearer",
                    "must_change_password": user.must_change_password,
                    "user": user.to_dict(),
                },
            }
        ),
        200,
    )


@auth_bp.post("/change-password")
@require_auth(allow_password_change_pending=True)
def change_password():
    """Change the current user's password and issue a fresh token."""
    payload = request.get_json(silent=True) or {}
    current_password = payload.get("current_password") or ""
    new_password = payload.get("new_password") or ""

    if not current_password or not new_password:
        raise APIError(
            "Both current_password and new_password are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    user, fresh_token = change_user_password(
        g.current_user, current_password, new_password
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "message": "Password updated successfully.",
                    "access_token": fresh_token,
                    "token_type": "Bearer",
                    "must_change_password": user.must_change_password,
                    "user": user.to_dict(),
                },
            }
        ),
        200,
    )


@auth_bp.post("/logout")
@require_auth(allow_password_change_pending=True)
def logout():
    """Invalidate the caller's active JWT session."""
    logout_user(g.current_user)
    return jsonify({"success": True, "data": {"message": "Logged out successfully."}}), 200


@auth_bp.get("/me")
@require_auth(allow_password_change_pending=True)
def me():
    """Return the authenticated user's profile and password-change requirement."""
    return jsonify({"success": True, "data": {"user": g.current_user.to_dict()}}), 200


@auth_bp.get("/verify/student")
@require_roles(SystemRole.STUDENT)
def verify_student_access():
    """Protected endpoint accessible only to STUDENT accounts."""
    return jsonify({"success": True, "data": {"scope": "STUDENT", "user_id": g.current_user.id}})


@auth_bp.get("/verify/faculty")
@require_roles(SystemRole.FACULTY)
def verify_faculty_access():
    """Protected endpoint accessible to FACULTY (both LECTURER and HOD)."""
    return jsonify(
        {
            "success": True,
            "data": {
                "scope": "FACULTY",
                "designation": g.current_user.designation,
                "user_id": g.current_user.id,
            },
        }
    )


@auth_bp.get("/verify/hod")
@require_faculty_designation(FacultyDesignation.HOD)
def verify_hod_access():
    """Protected endpoint accessible only to FACULTY with HOD designation."""
    return jsonify({"success": True, "data": {"scope": "HOD", "user_id": g.current_user.id}})


@auth_bp.get("/verify/admin")
@require_roles(SystemRole.ADMINISTRATOR)
def verify_admin_access():
    """Protected endpoint accessible only to ADMINISTRATOR accounts."""
    return jsonify(
        {"success": True, "data": {"scope": "ADMINISTRATOR", "user_id": g.current_user.id}}
    )
