"""Lost and Found REST API routes."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from app.extensions import db
from app.middleware.auth import require_auth, require_roles
from app.models.lost_found import LostFoundClaim, LostFoundItem, LostFoundItemStatus
from app.models.user import SystemRole
from app.services.lost_found_service import (
    admin_resolve_dispute,
    create_item,
    decide_claim,
    delete_item,
    flag_suspicious_claim,
    list_claim_messages,
    list_items,
    post_claim_message,
    resolve_claim,
    submit_claim,
)
from app.utils.errors import APIError

lost_found_bp = Blueprint("lost_found", __name__)


def _extract_item_payload() -> tuple[dict, object]:
    if request.content_type and "multipart/form-data" in request.content_type:
        return dict(request.form), request.files.get("image")
    return request.get_json(silent=True) or {}, None


@lost_found_bp.get("/")
@require_auth()
def get_items():
    """Search and filter lost & found items."""
    reporter_raw = request.args.get("reporter_id")
    reporter_id = (
        g.current_user.id
        if reporter_raw == "me"
        else int(reporter_raw)
        if reporter_raw and reporter_raw.isdigit()
        else None
    )
    include_removed = (
        request.args.get("include_removed", "false").lower() == "true"
        and g.current_user.role == SystemRole.ADMINISTRATOR
    )
    items = list_items(
        q=request.args.get("q", ""),
        report_type=request.args.get("report_type", ""),
        category=request.args.get("category", ""),
        status=request.args.get("status", ""),
        reporter_id=reporter_id,
        include_removed=include_removed,
    )
    return jsonify({"success": True, "data": {"items": items}}), 200


@lost_found_bp.post("/")
@require_auth()
def post_item():
    """Create a lost or found item report."""
    data, image_file = _extract_item_payload()
    item = create_item(g.current_user, data, image_file=image_file)
    return jsonify({"success": True, "data": {"item": item.to_dict()}}), 201


@lost_found_bp.delete("/<int:item_id>")
@require_auth()
def remove_item(item_id: int):
    """Delete a lost/found report (owner or administrator)."""
    delete_item(item_id, g.current_user)
    return jsonify({"success": True, "data": {"message": "Report deleted."}}), 200


@lost_found_bp.get("/images/<path:filename>")
@require_auth()
def serve_item_image(filename: str):
    """Serve uploaded lost/found images to authorized authenticated users."""
    safe_name = os.path.basename(filename)
    item = LostFoundItem.query.filter_by(image_filename=safe_name).first()
    if item is None:
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")
    if (
        item.status == LostFoundItemStatus.REMOVED
        and item.reporter_id != g.current_user.id
        and g.current_user.role != SystemRole.ADMINISTRATOR
    ):
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")

    image_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "lost_found")
    if not os.path.isfile(os.path.join(image_dir, safe_name)):
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")
    response = send_from_directory(image_dir, safe_name)
    response.headers["Cache-Control"] = "no-store"
    return response


@lost_found_bp.post("/<int:item_id>/claims")
@require_auth()
def create_claim(item_id: int):
    """Submit a claim or found handoff against a report."""
    payload = request.get_json(silent=True) or {}
    claim = submit_claim(
        item_id=item_id,
        claimant=g.current_user,
        verification_answer=payload.get("verification_answer", ""),
    )
    return jsonify({"success": True, "data": {"claim": claim.to_dict()}}), 201


@lost_found_bp.get("/claims/mine")
@require_auth()
def my_claims():
    """List claims submitted by the authenticated user."""
    claims = (
        LostFoundClaim.query.filter_by(claimant_id=g.current_user.id)
        .order_by(LostFoundClaim.created_at.desc())
        .all()
    )
    return jsonify({"success": True, "data": {"claims": [c.to_dict() for c in claims]}}), 200


@lost_found_bp.get("/claims/incoming")
@require_auth()
def incoming_claims():
    """List claims received on reports created by the authenticated user."""
    claims = (
        LostFoundClaim.query.join(LostFoundItem)
        .filter(LostFoundItem.reporter_id == g.current_user.id)
        .order_by(LostFoundClaim.created_at.desc())
        .all()
    )
    return jsonify({"success": True, "data": {"claims": [c.to_dict() for c in claims]}}), 200


@lost_found_bp.post("/claims/<int:claim_id>/decide")
@require_auth()
def decide_item_claim(claim_id: int):
    """Reporter verifies or rejects a claim."""
    payload = request.get_json(silent=True) or {}
    claim = decide_claim(
        claim_id=claim_id,
        reporter=g.current_user,
        action=payload.get("action", ""),
        decision_note=payload.get("decision_note", ""),
    )
    return jsonify({"success": True, "data": {"claim": claim.to_dict()}}), 200


@lost_found_bp.post("/claims/<int:claim_id>/resolve")
@require_auth()
def resolve_item_claim(claim_id: int):
    """Reporter marks a claim/item as returned and resolved."""
    claim = resolve_claim(claim_id=claim_id, reporter=g.current_user)
    return jsonify({"success": True, "data": {"claim": claim.to_dict()}}), 200


@lost_found_bp.post("/claims/<int:claim_id>/flag")
@require_auth()
def flag_claim(claim_id: int):
    """Flag a suspicious claim for administrator review."""
    payload = request.get_json(silent=True) or {}
    claim = flag_suspicious_claim(
        claim_id=claim_id,
        actor=g.current_user,
        reason=payload.get("reason", ""),
    )
    return jsonify({"success": True, "data": {"claim": claim.to_dict()}}), 200


@lost_found_bp.get("/claims/<int:claim_id>/messages")
@require_auth()
def get_messages(claim_id: int):
    """Fetch protected in-app messages for a claim."""
    messages = list_claim_messages(claim_id, g.current_user)
    return jsonify({"success": True, "data": {"messages": messages}}), 200


@lost_found_bp.post("/claims/<int:claim_id>/messages")
@require_auth()
def send_message(claim_id: int):
    """Post a protected in-app message on a claim."""
    payload = request.get_json(silent=True) or {}
    msg = post_claim_message(claim_id, g.current_user, payload.get("body", ""))
    return jsonify({"success": True, "data": {"message": msg.to_dict()}}), 201


@lost_found_bp.get("/admin/disputes")
@require_roles(SystemRole.ADMINISTRATOR)
def list_disputes():
    """List suspicious or disputed claims for administrator review."""
    claims = (
        LostFoundClaim.query.filter(
            (LostFoundClaim.is_suspicious.is_(True))
            | (LostFoundClaim.status == "DISPUTED")
        )
        .order_by(LostFoundClaim.created_at.desc())
        .all()
    )
    return jsonify({"success": True, "data": {"claims": [c.to_dict() for c in claims]}}), 200


@lost_found_bp.post("/admin/disputes/<int:claim_id>/resolve")
@require_roles(SystemRole.ADMINISTRATOR)
def resolve_dispute(claim_id: int):
    """Administrator resolves a suspicious or disputed claim."""
    payload = request.get_json(silent=True) or {}
    claim = admin_resolve_dispute(
        claim_id=claim_id,
        admin=g.current_user,
        action=payload.get("action", ""),
        note=payload.get("note", ""),
    )
    return jsonify({"success": True, "data": {"claim": claim.to_dict()}}), 200
