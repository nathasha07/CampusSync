"""Resource Exchange REST API routes."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from app.extensions import db
from app.middleware.auth import require_auth, require_roles
from app.models.resource import ResourceListing, ResourceReport, ResourceRequest, ResourceStatus
from app.models.user import SystemRole
from app.services.reputation_service import serialize_reputation_outcome
from app.services.resource_service import (
    cancel_resource_request,
    confirm_request_completion,
    create_listing,
    create_resource_request,
    decide_resource_request,
    delete_listing,
    list_resources,
    mark_request_returned,
    moderate_listing,
    report_listing,
    resolve_report,
    update_listing,
)
from app.utils.errors import APIError

resources_bp = Blueprint("resources", __name__)


def _extract_listing_payload() -> tuple[dict, object]:
    if request.content_type and "multipart/form-data" in request.content_type:
        return dict(request.form), request.files.get("image")
    return request.get_json(silent=True) or {}, None


@resources_bp.get("/")
@require_auth()
def get_listings():
    """Browse, search, and filter campus resource listings."""
    owner_raw = request.args.get("owner_id")
    owner_id = (
        g.current_user.id
        if owner_raw == "me"
        else int(owner_raw)
        if owner_raw and owner_raw.isdigit()
        else None
    )
    include_removed = (
        request.args.get("include_removed", "false").lower() == "true"
        and g.current_user.role == SystemRole.ADMINISTRATOR
    )

    items = list_resources(
        q=request.args.get("q", ""),
        category=request.args.get("category", ""),
        condition=request.args.get("condition", ""),
        preference=request.args.get("preference", ""),
        status=request.args.get("status", ""),
        owner_id=owner_id,
        include_removed=include_removed,
    )
    return jsonify({"success": True, "data": {"listings": items}}), 200


@resources_bp.post("/")
@require_auth()
def post_listing():
    """Create a new resource listing."""
    data, image_file = _extract_listing_payload()
    listing = create_listing(g.current_user, data, image_file=image_file)
    return jsonify({"success": True, "data": {"listing": listing.to_dict()}}), 201


@resources_bp.get("/<int:listing_id>")
@require_auth()
def get_listing_detail(listing_id: int):
    """Fetch a single resource listing."""
    listing = db.session.get(ResourceListing, listing_id)
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")
    if (
        listing.status.value == "REMOVED"
        and g.current_user.role != SystemRole.ADMINISTRATOR
        and listing.owner_id != g.current_user.id
    ):
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")
    return jsonify({"success": True, "data": {"listing": listing.to_dict()}}), 200


@resources_bp.patch("/<int:listing_id>")
@require_auth()
def patch_listing(listing_id: int):
    """Update own resource listing or availability."""
    data, image_file = _extract_listing_payload()
    listing = update_listing(listing_id, g.current_user, data, image_file=image_file)
    return jsonify({"success": True, "data": {"listing": listing.to_dict()}}), 200


@resources_bp.delete("/<int:listing_id>")
@require_auth()
def remove_listing(listing_id: int):
    """Delete a resource listing (owner or administrator)."""
    delete_listing(listing_id, g.current_user)
    return jsonify({"success": True, "data": {"message": "Listing deleted."}}), 200


@resources_bp.get("/images/<path:filename>")
@require_auth()
def serve_resource_image(filename: str):
    """Serve uploaded resource images to authorized authenticated campus users."""
    safe_name = os.path.basename(filename)
    listing = ResourceListing.query.filter_by(image_filename=safe_name).first()
    if listing is None:
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")
    if (
        listing.status == ResourceStatus.REMOVED
        and listing.owner_id != g.current_user.id
        and g.current_user.role != SystemRole.ADMINISTRATOR
    ):
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")

    image_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "resources")
    full_path = os.path.join(image_dir, safe_name)
    if not os.path.isfile(full_path):
        raise APIError("Image not found.", status_code=404, code="NOT_FOUND")
    response = send_from_directory(image_dir, safe_name)
    response.headers["Cache-Control"] = "no-store"
    return response


@resources_bp.post("/<int:listing_id>/requests")
@require_auth()
def request_resource(listing_id: int):
    """Submit a borrow, exchange, or claim request for a resource."""
    payload = request.get_json(silent=True) or {}
    req = create_resource_request(
        listing_id=listing_id,
        requester=g.current_user,
        message=payload.get("message", ""),
        proposed_return_date_raw=payload.get("proposed_return_date"),
    )
    return jsonify({"success": True, "data": {"request": req.to_dict()}}), 201


@resources_bp.get("/requests/mine")
@require_auth()
def list_my_requests():
    """List resource requests submitted by the authenticated user."""
    reqs = (
        ResourceRequest.query.filter_by(requester_id=g.current_user.id)
        .order_by(ResourceRequest.created_at.desc())
        .all()
    )
    return (
        jsonify(
            {"success": True, "data": {"requests": [r.to_dict(include_contact=True) for r in reqs]}}
        ),
        200,
    )


@resources_bp.get("/requests/incoming")
@require_auth()
def list_incoming_requests():
    """List incoming requests for listings owned by the authenticated user."""
    reqs = (
        ResourceRequest.query.join(ResourceListing)
        .filter(ResourceListing.owner_id == g.current_user.id)
        .order_by(ResourceRequest.created_at.desc())
        .all()
    )
    return (
        jsonify(
            {"success": True, "data": {"requests": [r.to_dict(include_contact=True) for r in reqs]}}
        ),
        200,
    )


@resources_bp.post("/requests/<int:request_id>/decide")
@require_auth()
def decide_request(request_id: int):
    """Approve or reject an incoming resource request."""
    payload = request.get_json(silent=True) or {}
    req = decide_resource_request(
        request_id=request_id,
        owner=g.current_user,
        action=payload.get("action", ""),
        response_note=payload.get("response_note", ""),
    )
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_contact=True)}}),
        200,
    )


@resources_bp.post("/requests/<int:request_id>/return")
@require_auth()
def return_resource(request_id: int):
    """Mark an approved LEND resource as returned and restore availability."""
    req = mark_request_returned(request_id=request_id, owner=g.current_user)
    rep_outcome = serialize_reputation_outcome(getattr(req, "_reputation_result", None))
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "request": req.to_dict(),
                    "reputation": rep_outcome,
                },
            }
        ),
        200,
    )


@resources_bp.post("/requests/<int:request_id>/complete")
@require_auth()
def complete_resource_request(request_id: int):
    """Confirm completion for approved EXCHANGE (dual) or GIVE_AWAY (recipient) requests."""
    result = confirm_request_completion(request_id=request_id, actor=g.current_user)
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "request": result["request"].to_dict(),
                    "completed": result["completed"],
                    "reputation": serialize_reputation_outcome(result["reputation"]),
                },
            }
        ),
        200,
    )


@resources_bp.post("/requests/<int:request_id>/cancel")
@require_auth()
def cancel_request(request_id: int):
    """Cancel own pending resource request."""
    req = cancel_resource_request(request_id=request_id, requester=g.current_user)
    return jsonify({"success": True, "data": {"request": req.to_dict()}}), 200


@resources_bp.post("/<int:listing_id>/report")
@require_auth()
def report_resource_listing(listing_id: int):
    """Report an inappropriate resource listing for administrator review."""
    payload = request.get_json(silent=True) or {}
    rep = report_listing(
        listing_id=listing_id,
        reporter=g.current_user,
        reason=payload.get("reason", ""),
    )
    return jsonify({"success": True, "data": {"report": rep.to_dict()}}), 201


@resources_bp.get("/admin/reports")
@require_roles(SystemRole.ADMINISTRATOR)
def list_resource_reports():
    """List resource reports for administrator moderation."""
    reports = ResourceReport.query.order_by(ResourceReport.created_at.desc()).all()
    return jsonify({"success": True, "data": {"reports": [r.to_dict() for r in reports]}}), 200


@resources_bp.post("/admin/reports/<int:report_id>/resolve")
@require_roles(SystemRole.ADMINISTRATOR)
def resolve_resource_report(report_id: int):
    """Resolve or dismiss a report and optionally remove the flagged listing."""
    payload = request.get_json(silent=True) or {}
    rep = resolve_report(
        report_id=report_id,
        admin=g.current_user,
        status_raw=payload.get("status", "RESOLVED"),
        resolution_note=payload.get("resolution_note", ""),
        remove_listing=bool(payload.get("remove_listing", False)),
    )
    return jsonify({"success": True, "data": {"report": rep.to_dict()}}), 200


@resources_bp.post("/admin/<int:listing_id>/moderate")
@require_roles(SystemRole.ADMINISTRATOR)
def moderate_resource_listing(listing_id: int):
    """Directly moderate (remove or restore) a resource listing as administrator."""
    payload = request.get_json(silent=True) or {}
    listing = moderate_listing(
        listing_id=listing_id,
        admin=g.current_user,
        status_raw=payload.get("status", "REMOVED"),
        moderation_note=payload.get("moderation_note", ""),
    )
    return jsonify({"success": True, "data": {"listing": listing.to_dict()}}), 200
