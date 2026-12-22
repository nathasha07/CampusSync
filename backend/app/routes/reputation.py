"""Reputation and Contributions REST API routes (no leaderboard functionality)."""

from flask import Blueprint, g, jsonify, request

from app.middleware.auth import require_auth, require_roles
from app.models.user import SystemRole
from app.services.reputation_service import (
    get_student_reputation_summary_light,
    grant_manual_award,
    list_admin_contributions,
    list_public_rules_and_badges,
    list_student_badge_history,
    list_student_badges,
    list_student_contributions,
    reinstate_contribution_event,
    revoke_contribution_event,
)
from app.utils.errors import APIError

reputation_bp = Blueprint("reputation", __name__)


def _require_json_object() -> dict:
    raw = request.get_json(silent=True)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise APIError(
            "Request body must be a JSON object.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return raw


def _require_positive_int(raw, field_name: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        raise APIError(
            f"{field_name} must be a positive integer.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    return raw


@reputation_bp.get("/rules")
@require_auth()
def get_rules():
    """Expose active reputation rules, badge definitions, and cooldown policy."""
    return jsonify({"success": True, "data": list_public_rules_and_badges()}), 200


@reputation_bp.get("/me/summary")
@require_auth()
def get_my_summary():
    """Return the authenticated user's reputation summary (eligible: false for non-students)."""
    summary = get_student_reputation_summary_light(g.current_user)
    return jsonify({"success": True, "data": summary}), 200


@reputation_bp.get("/me/contributions")
@require_auth()
def get_my_contributions():
    """Return paginated contribution history strictly scoped to the authenticated user."""
    result = list_student_contributions(
        g.current_user,
        module=request.args.get("module", ""),
        status=request.args.get("status", ""),
        page=request.args.get("page", 1, type=int),
        per_page=request.args.get("per_page", 20, type=int),
    )
    return jsonify({"success": True, "data": result}), 200


@reputation_bp.get("/me/badges")
@require_auth()
def get_my_badges():
    """Return active catalog badges with earned state and progress for the current user."""
    result = list_student_badges(g.current_user)
    return jsonify({"success": True, "data": result}), 200


@reputation_bp.get("/me/badges/history")
@require_auth()
def get_my_badge_history():
    """Return paginated badge transition history for the current user (no actor_user_id)."""
    result = list_student_badge_history(
        g.current_user,
        action=request.args.get("action", ""),
        page=request.args.get("page", 1, type=int),
        per_page=request.args.get("per_page", 20, type=int),
    )
    return jsonify({"success": True, "data": result}), 200


@reputation_bp.get("/admin/contributions")
@require_roles(SystemRole.ADMINISTRATOR)
def admin_list_contributions():
    """Filter and paginate the contribution ledger (ADMINISTRATOR only)."""
    result = list_admin_contributions(
        user_id_raw=request.args.get("user_id", ""),
        rule_code=request.args.get("rule_code", ""),
        module=request.args.get("module", ""),
        status=request.args.get("status", ""),
        source_entity_type=request.args.get("source_entity_type", ""),
        date_from_raw=request.args.get("date_from", ""),
        date_to_raw=request.args.get("date_to", ""),
        q=request.args.get("q", ""),
        page=request.args.get("page", 1, type=int),
        per_page=request.args.get("per_page", 20, type=int),
    )
    return jsonify({"success": True, "data": result}), 200


@reputation_bp.post("/admin/awards")
@require_roles(SystemRole.ADMINISTRATOR)
def admin_create_manual_award():
    """Grant a positive manual award (+5 to +50) to an active student (ADMINISTRATOR only)."""
    payload = _require_json_object()
    target_user_id = _require_positive_int(payload.get("user_id"), "user_id")
    event = grant_manual_award(
        admin=g.current_user,
        target_user_id=target_user_id,
        points=payload.get("points"),
        summary=payload.get("summary", ""),
        reason=payload.get("reason", ""),
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {"contribution": event.to_dict(include_admin_meta=True)},
            }
        ),
        201,
    )


@reputation_bp.post("/admin/contributions/<int:event_id>/revoke")
@require_roles(SystemRole.ADMINISTRATOR)
def admin_revoke_contribution(event_id: int):
    """Revoke an AWARDED contribution event with a mandatory reason (ADMINISTRATOR only)."""
    payload = _require_json_object()
    event = revoke_contribution_event(
        event_id=event_id,
        admin=g.current_user,
        reason=payload.get("reason", ""),
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {"contribution": event.to_dict(include_admin_meta=True)},
            }
        ),
        200,
    )


@reputation_bp.post("/admin/contributions/<int:event_id>/reinstate")
@require_roles(SystemRole.ADMINISTRATOR)
def admin_reinstate_contribution(event_id: int):
    """Reinstate a REVOKED contribution event with a mandatory reason (ADMINISTRATOR only)."""
    payload = _require_json_object()
    event = reinstate_contribution_event(
        event_id=event_id,
        admin=g.current_user,
        reason=payload.get("reason", ""),
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {"contribution": event.to_dict(include_admin_meta=True)},
            }
        ),
        200,
    )
