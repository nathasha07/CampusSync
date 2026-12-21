"""Campus Service Booking REST API routes."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from app.middleware.auth import require_auth, require_roles
from app.models.service_booking import ServiceRequest
from app.models.user import SystemRole
from app.services.service_booking_service import (
    SERVICE_UPLOAD_SUBFOLDER,
    approve_service_request,
    cancel_service_request,
    create_service,
    get_service_request_detail,
    list_catalogue,
    list_service_requests,
    reject_service_request,
    submit_service_request,
    update_service,
)
from app.utils.errors import APIError

services_bp = Blueprint("services", __name__)


@services_bp.get("/catalogue")
@require_auth()
def get_catalogue():
    """List campus service catalogue entries (inactive items visible to admins only)."""
    include_inactive = (
        request.args.get("include_inactive", "").lower() == "true"
        and g.current_user.role == SystemRole.ADMINISTRATOR
    )
    items = list_catalogue(include_inactive=include_inactive)
    return jsonify({"success": True, "data": {"services": items}}), 200


@services_bp.post("/catalogue")
@require_roles(SystemRole.ADMINISTRATOR)
def add_catalogue_service():
    """Create a configurable campus service entry (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    service = create_service(payload, g.current_user)
    return jsonify({"success": True, "data": {"service": service.to_dict()}}), 201


@services_bp.patch("/catalogue/<int:service_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def edit_catalogue_service(service_id: int):
    """Update or toggle availability of a campus service entry (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    service = update_service(service_id, payload, g.current_user)
    return jsonify({"success": True, "data": {"service": service.to_dict()}}), 200


@services_bp.get("/requests")
@require_auth()
def get_requests():
    """List service requests for 'mine', 'department' (HOD), or 'all' (admin)."""
    items = list_service_requests(
        user=g.current_user,
        scope=request.args.get("scope", "mine"),
        status=request.args.get("status", ""),
        q=request.args.get("q", ""),
    )
    return jsonify({"success": True, "data": {"requests": items}}), 200


@services_bp.post("/requests")
@require_roles(SystemRole.STUDENT)
def create_request():
    """Submit a formal student service booking request with required PDF letter."""
    if request.content_type and "multipart/form-data" in request.content_type:
        data = dict(request.form)
        service_ids_list = request.form.getlist("service_ids")
        service_ids_raw = service_ids_list if len(service_ids_list) > 1 else (
            service_ids_list[0] if service_ids_list else None
        )
        letter_file = request.files.get("request_letter")
    else:
        data = request.get_json(silent=True) or {}
        service_ids_raw = data.get("service_ids")
        letter_file = None

    req = submit_service_request(
        student=g.current_user,
        data=data,
        service_ids_raw=service_ids_raw,
        letter_file=letter_file,
    )
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_history=True)}}),
        201,
    )


@services_bp.get("/requests/<int:request_id>")
@require_auth()
def request_detail(request_id: int):
    """Fetch a single service request (student owner, assigned HOD, or admin)."""
    req = get_service_request_detail(request_id, g.current_user)
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_history=True)}}),
        200,
    )


@services_bp.post("/requests/<int:request_id>/approve")
@require_auth()
def approve_request(request_id: int):
    """Approve a PENDING service request (assigned active department HOD only)."""
    payload = request.get_json(silent=True) or {}
    req = approve_service_request(request_id, g.current_user, note=payload.get("note", ""))
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_history=True)}}),
        200,
    )


@services_bp.post("/requests/<int:request_id>/reject")
@require_auth()
def reject_request(request_id: int):
    """Reject a PENDING service request with mandatory reason (assigned active HOD only)."""
    payload = request.get_json(silent=True) or {}
    req = reject_service_request(request_id, g.current_user, reason=payload.get("reason", ""))
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_history=True)}}),
        200,
    )


@services_bp.post("/requests/<int:request_id>/cancel")
@require_auth()
def cancel_request(request_id: int):
    """Cancel a student's own PENDING service request."""
    payload = request.get_json(silent=True) or {}
    req = cancel_service_request(request_id, g.current_user, note=payload.get("note", ""))
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_history=True)}}),
        200,
    )


@services_bp.get("/files/<path:filename>")
@require_auth()
def serve_request_letter(filename: str):
    """Serve request letter PDF strictly to requester, assigned active HOD, or admin."""
    safe_name = os.path.basename(filename)
    req = ServiceRequest.query.filter_by(letter_filename=safe_name).first()
    if req is None:
        raise APIError("Request letter not found.", status_code=404, code="NOT_FOUND")
    get_service_request_detail(req.id, g.current_user)

    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], SERVICE_UPLOAD_SUBFOLDER)
    if not os.path.isfile(os.path.join(file_dir, safe_name)):
        raise APIError("Request letter not found.", status_code=404, code="NOT_FOUND")

    as_download = request.args.get("download", "").lower() in ("1", "true")
    response = send_from_directory(
        file_dir,
        safe_name,
        mimetype="application/pdf",
        as_attachment=as_download,
        download_name=req.letter_original_name or "request-letter.pdf",
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
