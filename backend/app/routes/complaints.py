"""Complaint Management REST API routes."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from app.middleware.auth import require_auth, require_roles
from app.models.complaint import Complaint
from app.models.user import SystemRole, User
from app.services.complaint_service import (
    assign_complaint,
    get_complaint_detail,
    list_complaints_for_user,
    reopen_complaint,
    submit_complaint,
    update_complaint_status,
)
from app.utils.errors import APIError

complaints_bp = Blueprint("complaints", __name__)


def _extract_complaint_payload() -> tuple[dict, object]:
    if request.content_type and "multipart/form-data" in request.content_type:
        return dict(request.form), request.files.get("attachment")
    return request.get_json(silent=True) or {}, None


@complaints_bp.get("/")
@require_auth()
def get_complaints():
    """List complaints for 'mine', 'assigned', or 'all' (admin only)."""
    items = list_complaints_for_user(
        user=g.current_user,
        scope=request.args.get("scope", "mine"),
        status=request.args.get("status", ""),
        category=request.args.get("category", ""),
        q=request.args.get("q", ""),
    )
    return jsonify({"success": True, "data": {"complaints": items}}), 200


@complaints_bp.post("/")
@require_auth()
def create_complaint():
    """Submit a new campus complaint with optional image/PDF evidence."""
    data, attachment = _extract_complaint_payload()
    complaint = submit_complaint(g.current_user, data, attachment=attachment)
    return (
        jsonify({"success": True, "data": {"complaint": complaint.to_dict(include_history=True)}}),
        201,
    )


@complaints_bp.get("/<int:complaint_id>")
@require_auth()
def complaint_detail(complaint_id: int):
    """View complaint details and status history (reporter, assignee, or admin)."""
    complaint = get_complaint_detail(complaint_id, g.current_user)
    return (
        jsonify({"success": True, "data": {"complaint": complaint.to_dict(include_history=True)}}),
        200,
    )


@complaints_bp.post("/<int:complaint_id>/assign")
@require_roles(SystemRole.ADMINISTRATOR)
def assign(complaint_id: int):
    """Assign a complaint to a department and/or staff member (ADMINISTRATOR only)."""
    payload = request.get_json(silent=True) or {}
    dept_raw = payload.get("assigned_department_id")
    user_raw = payload.get("assigned_to_user_id")
    complaint = assign_complaint(
        complaint_id=complaint_id,
        admin=g.current_user,
        department_id=int(dept_raw) if dept_raw else None,
        assignee_user_id=int(user_raw) if user_raw else None,
        note=payload.get("note", ""),
    )
    return (
        jsonify({"success": True, "data": {"complaint": complaint.to_dict(include_history=True)}}),
        200,
    )


@complaints_bp.post("/<int:complaint_id>/status")
@require_auth()
def change_status(complaint_id: int):
    """Update complaint status, staff response, and resolution remarks."""
    payload = request.get_json(silent=True) or {}
    complaint = update_complaint_status(
        complaint_id=complaint_id,
        actor=g.current_user,
        new_status_raw=payload.get("status", ""),
        staff_response=payload.get("staff_response"),
        resolution_remarks=payload.get("resolution_remarks"),
    )
    return (
        jsonify({"success": True, "data": {"complaint": complaint.to_dict(include_history=True)}}),
        200,
    )


@complaints_bp.post("/<int:complaint_id>/reopen")
@require_auth()
def reopen(complaint_id: int):
    """Reopen a resolved or rejected complaint (original reporter only)."""
    payload = request.get_json(silent=True) or {}
    complaint = reopen_complaint(
        complaint_id=complaint_id,
        reporter=g.current_user,
        reason=payload.get("reason", ""),
    )
    return (
        jsonify({"success": True, "data": {"complaint": complaint.to_dict(include_history=True)}}),
        200,
    )


@complaints_bp.get("/admin/staff-options")
@require_roles(SystemRole.ADMINISTRATOR)
def list_staff_options():
    """Return active Faculty and Administrator options for complaint assignment."""
    staff = (
        User.query.filter(
            User.is_active.is_(True),
            User.role.in_([SystemRole.FACULTY, SystemRole.ADMINISTRATOR]),
        )
        .order_by(User.email.asc())
        .all()
    )
    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "staff": [
                        {
                            "id": u.id,
                            "full_name": u.profile.full_name if u.profile else u.email,
                            "email": u.email,
                            "role": u.role.value,
                            "designation": u.designation,
                        }
                        for u in staff
                    ]
                },
            }
        ),
        200,
    )


@complaints_bp.get("/files/<path:filename>")
@require_auth()
def serve_complaint_file(filename: str):
    """Serve complaint attachment strictly to authorized viewer (reporter, assignee, admin)."""
    safe_name = os.path.basename(filename)
    complaint = Complaint.query.filter_by(attachment_filename=safe_name).first()
    if complaint is None:
        raise APIError("Attachment not found.", status_code=404, code="NOT_FOUND")
    get_complaint_detail(complaint.id, g.current_user)

    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "complaints")
    if not os.path.isfile(os.path.join(file_dir, safe_name)):
        raise APIError("Attachment not found.", status_code=404, code="NOT_FOUND")
    response = send_from_directory(file_dir, safe_name)
    response.headers["Cache-Control"] = "no-store"
    return response
