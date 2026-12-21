"""Authenticated user profile viewing and self-service editing (permitted fields only)."""

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.middleware.auth import require_auth
from app.utils.audit import record_audit_log
from app.utils.errors import APIError

profile_bp = Blueprint("profile", __name__)

# Fields users are never allowed to self-modify (must go through Admin).
_FORBIDDEN_SELF_FIELDS = {
    "role",
    "designation",
    "department_id",
    "email",
    "student_id",
    "faculty_id",
    "is_active",
    "must_change_password",
}


def _serialize_full_profile(user) -> dict:
    data = user.to_dict()
    data["bio"] = user.profile.bio if user.profile else None
    data["avatar_url"] = user.profile.avatar_url if user.profile else None
    data["password_changed_at"] = (
        user.password_changed_at.isoformat() if user.password_changed_at else None
    )
    data["created_at"] = user.created_at.isoformat() if user.created_at else None
    return data


@profile_bp.get("/")
@require_auth()
def get_my_profile():
    """Return the authenticated user's profile and institutional metadata."""
    return jsonify({"success": True, "data": {"profile": _serialize_full_profile(g.current_user)}}), 200


@profile_bp.patch("/")
@require_auth()
def update_my_profile():
    """Allow users to update only permitted personal fields (phone, bio, avatar_url)."""
    payload = request.get_json(silent=True) or {}
    attempted_forbidden = sorted(_FORBIDDEN_SELF_FIELDS.intersection(payload.keys()))
    if attempted_forbidden:
        raise APIError(
            f"You are not permitted to modify: {', '.join(attempted_forbidden)}.",
            status_code=403,
            code="FORBIDDEN_PROFILE_FIELDS",
        )

    user = g.current_user
    if user.profile is None:
        raise APIError("User profile record is missing.", status_code=404, code="NOT_FOUND")

    updated_fields: list[str] = []
    if "phone" in payload:
        phone_val = (payload.get("phone") or "").strip() or None
        if phone_val and len(phone_val) > 20:
            raise APIError(
                "Phone number must be 20 characters or fewer.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        user.profile.phone = phone_val
        updated_fields.append("phone")

    if "bio" in payload:
        bio_val = (payload.get("bio") or "").strip() or None
        if bio_val and len(bio_val) > 1000:
            raise APIError(
                "Bio must be 1000 characters or fewer.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        user.profile.bio = bio_val
        updated_fields.append("bio")

    if "avatar_url" in payload:
        avatar_val = (payload.get("avatar_url") or "").strip() or None
        if avatar_val and not (
            avatar_val.startswith("https://") or avatar_val.startswith("http://")
        ):
            raise APIError(
                "Avatar URL must start with http:// or https://.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        user.profile.avatar_url = avatar_val
        updated_fields.append("avatar_url")

    record_audit_log(
        action="PROFILE_UPDATED",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        details={"updated_fields": updated_fields},
    )
    db.session.commit()

    return jsonify({"success": True, "data": {"profile": _serialize_full_profile(user)}}), 200
