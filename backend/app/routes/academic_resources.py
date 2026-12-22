"""Academic Resources REST API routes."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from app.middleware.auth import require_auth, require_roles
from app.models.user import SystemRole
from app.services.academic_resource_service import (
    ACADEMIC_UPLOAD_SUBFOLDER,
    get_academic_resource,
    increment_download_count,
    list_academic_resources,
    list_reports_for_admin,
    list_subjects,
    remove_academic_resource,
    report_academic_resource,
    resolve_report,
    restore_academic_resource,
    update_academic_resource,
    upload_academic_resource,
    verify_academic_resource,
)
from app.utils.errors import APIError

academic_resources_bp = Blueprint("academic_resources", __name__)


@academic_resources_bp.get("/")
@require_auth()
def get_resources():
    """Search and filter academic resources across departments, semesters, subjects, and types."""
    items = list_academic_resources(
        user=g.current_user,
        scope=request.args.get("scope", "all"),
        department_id=request.args.get("department_id", ""),
        semester=request.args.get("semester", ""),
        resource_type=request.args.get("resource_type", ""),
        subject=request.args.get("subject", ""),
        q=request.args.get("q", ""),
        include_removed=request.args.get("include_removed", "").lower() == "true",
    )
    return jsonify({"success": True, "data": {"resources": items}}), 200


@academic_resources_bp.get("/subjects")
@require_auth()
def get_subjects():
    """List distinct subjects with active resource counts for subject-wise browsing."""
    items = list_subjects(
        department_id=request.args.get("department_id", ""),
        semester=request.args.get("semester", ""),
    )
    return jsonify({"success": True, "data": {"subjects": items}}), 200


@academic_resources_bp.post("/")
@require_auth()
def create_resource():
    """Upload a new academic resource (all authenticated roles)."""
    if request.content_type and "multipart/form-data" in request.content_type:
        data = dict(request.form)
        file_obj = request.files.get("file")
    else:
        data = request.get_json(silent=True) or {}
        file_obj = None

    resource = upload_academic_resource(g.current_user, data, file_obj)
    return jsonify({"success": True, "data": {"resource": resource.to_dict()}}), 201


@academic_resources_bp.get("/<int:resource_id>")
@require_auth()
def resource_detail(resource_id: int):
    """Return metadata for a single academic resource."""
    resource = get_academic_resource(resource_id, g.current_user)
    return jsonify({"success": True, "data": {"resource": resource.to_dict()}}), 200


@academic_resources_bp.patch("/<int:resource_id>")
@require_auth()
def edit_resource(resource_id: int):
    """Update resource metadata (uploader or ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    resource = update_academic_resource(resource_id, g.current_user, payload)
    return jsonify({"success": True, "data": {"resource": resource.to_dict()}}), 200


@academic_resources_bp.delete("/<int:resource_id>")
@require_auth()
def delete_resource(resource_id: int):
    """Soft-remove an academic resource (uploader or ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    resource = remove_academic_resource(
        resource_id, g.current_user, note=payload.get("note", "")
    )
    return jsonify({"success": True, "data": {"resource": resource.to_dict()}}), 200


@academic_resources_bp.post("/<int:resource_id>/restore")
@require_roles(SystemRole.ADMINISTRATOR)
def restore_resource(resource_id: int):
    """Restore a soft-removed academic resource (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    resource = restore_academic_resource(
        resource_id, g.current_user, note=payload.get("note", "")
    )
    return jsonify({"success": True, "data": {"resource": resource.to_dict()}}), 200


@academic_resources_bp.post("/<int:resource_id>/verify")
@require_roles(SystemRole.ADMINISTRATOR)
def verify_resource(resource_id: int):
    """Verify an active academic resource and award student uploader once (ADMINISTRATOR only)."""
    raw_payload = request.get_json(silent=True)
    if raw_payload is None:
        payload = {}
    elif not isinstance(raw_payload, dict):
        raise APIError(
            "Request body must be a JSON object.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    else:
        payload = raw_payload
    result = verify_academic_resource(
        resource_id=resource_id,
        admin=g.current_user,
        note=payload.get("note", ""),
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "resource": result["resource"].to_dict(),
                    "reputation_awarded": result["reputation_awarded"],
                },
            }
        ),
        200,
    )


@academic_resources_bp.get("/<int:resource_id>/download")
@require_auth()
def download_resource(resource_id: int):
    """Serve an academic resource file securely (inline PDF preview or attachment download)."""
    resource = get_academic_resource(resource_id, g.current_user)
    safe_name = os.path.basename(resource.file_filename)
    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], ACADEMIC_UPLOAD_SUBFOLDER)
    full_path = os.path.join(file_dir, safe_name)
    if not os.path.isfile(full_path):
        raise APIError("Resource file not found on server.", status_code=404, code="NOT_FOUND")

    preview_requested = request.args.get("preview", "").lower() in ("1", "true")
    inline_pdf = preview_requested and resource.file_extension == ".pdf"

    if not inline_pdf:
        increment_download_count(resource)

    response = send_from_directory(
        file_dir,
        safe_name,
        mimetype=resource.mime_type,
        as_attachment=not inline_pdf,
        download_name=resource.original_filename,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@academic_resources_bp.post("/<int:resource_id>/report")
@require_auth()
def create_report(resource_id: int):
    """Report an inappropriate academic resource for administrator moderation."""
    payload = request.get_json(silent=True) or {}
    report = report_academic_resource(
        resource_id, g.current_user, reason=payload.get("reason", "")
    )
    return jsonify({"success": True, "data": {"report": report.to_dict()}}), 201


@academic_resources_bp.get("/admin/reports")
@require_roles(SystemRole.ADMINISTRATOR)
def list_admin_reports():
    """List moderation reports for academic resources (ADMINISTRATOR only)."""
    items = list_reports_for_admin(status_filter=request.args.get("status", ""))
    return jsonify({"success": True, "data": {"reports": items}}), 200


@academic_resources_bp.post("/admin/reports/<int:report_id>/resolve")
@require_roles(SystemRole.ADMINISTRATOR)
def resolve_admin_report(report_id: int):
    """Resolve an open report by dismissing it or removing the resource (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    report = resolve_report(
        report_id=report_id,
        admin=g.current_user,
        action_raw=payload.get("action", ""),
        resolution_note=payload.get("resolution_note", ""),
    )
    return jsonify({"success": True, "data": {"report": report.to_dict()}}), 200
