"""Unified Campus Bulletin REST API routes (Notices + Events)."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory
from sqlalchemy import or_

from app.extensions import db
from app.middleware.auth import require_auth, require_roles
from app.models.bulletin import Bulletin, BulletinStatus, EventDetail, NoticeDetail
from app.models.user import SystemRole
from app.services.bulletin_service import (
    _can_user_view_bulletin,
    create_bulletin,
    delete_bulletin,
    expire_due_bulletins,
    list_active_bulletins,
    list_archive_bulletins,
    mark_bulletin_read,
    update_bulletin,
)
from app.utils.errors import APIError

bulletins_bp = Blueprint("bulletins", __name__)


def _extract_bulletin_payload() -> tuple[dict, object]:
    if request.content_type and "multipart/form-data" in request.content_type:
        return dict(request.form), request.files.get("file")
    return request.get_json(silent=True) or {}, None


@bulletins_bp.get("/")
@require_auth()
def get_bulletins():
    """List active, non-expired Campus Bulletin items (All, Notices, or Events)."""
    items = list_active_bulletins(
        user=g.current_user,
        content_type=request.args.get("content_type", ""),
        q=request.args.get("q", ""),
        category=request.args.get("category", ""),
        priority=request.args.get("priority", ""),
    )
    return jsonify({"success": True, "data": {"bulletins": items}}), 200


@bulletins_bp.get("/mine")
@require_auth()
def get_my_bulletins():
    """List bulletins authored by the current faculty member or administrator."""
    expire_due_bulletins()
    items = (
        Bulletin.query.filter_by(author_id=g.current_user.id)
        .order_by(Bulletin.created_at.desc())
        .all()
    )
    return jsonify({"success": True, "data": {"bulletins": [b.to_dict() for b in items]}}), 200


@bulletins_bp.get("/archive")
@require_roles(SystemRole.ADMINISTRATOR)
def get_archived_bulletins():
    """Administrator archive access for EXPIRED, ARCHIVED, CANCELLED, and DRAFT entries."""
    items = list_archive_bulletins(
        content_type=request.args.get("content_type", ""),
        status=request.args.get("status", ""),
        q=request.args.get("q", ""),
    )
    return jsonify({"success": True, "data": {"bulletins": items}}), 200


@bulletins_bp.post("/")
@require_roles(SystemRole.FACULTY, SystemRole.ADMINISTRATOR)
def post_bulletin():
    """Create and publish a Notice or Event directly (Faculty and Admin)."""
    data, file_upload = _extract_bulletin_payload()
    bulletin = create_bulletin(g.current_user, data, file_upload=file_upload)
    return jsonify({"success": True, "data": {"bulletin": bulletin.to_dict()}}), 201


@bulletins_bp.patch("/<int:bulletin_id>")
@require_roles(SystemRole.FACULTY, SystemRole.ADMINISTRATOR)
def patch_bulletin(bulletin_id: int):
    """Edit own bulletin or moderate/archive as Administrator."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise APIError(
            "Request body must be a JSON object.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    bulletin = update_bulletin(bulletin_id, g.current_user, payload)
    return jsonify({"success": True, "data": {"bulletin": bulletin.to_dict()}}), 200


@bulletins_bp.delete("/<int:bulletin_id>")
@require_roles(SystemRole.FACULTY, SystemRole.ADMINISTRATOR)
def remove_bulletin(bulletin_id: int):
    """Delete a bulletin entry (author or administrator)."""
    delete_bulletin(bulletin_id, g.current_user)
    return jsonify({"success": True, "data": {"message": "Bulletin deleted."}}), 200


@bulletins_bp.post("/<int:bulletin_id>/read")
@require_auth()
def mark_read(bulletin_id: int):
    """Mark a bulletin item as read for unread indicator tracking."""
    mark_bulletin_read(bulletin_id, g.current_user)
    return jsonify({"success": True, "data": {"message": "Marked as read."}}), 200


@bulletins_bp.get("/files/<path:filename>")
@require_auth()
def serve_bulletin_file(filename: str):
    """Serve notice attachments and event posters strictly to authorized viewers."""
    safe_name = os.path.basename(filename)
    if not safe_name or safe_name in (".", ".."):
        raise APIError("Attachment not found.", status_code=404, code="NOT_FOUND")

    bulletin = (
        Bulletin.query.outerjoin(NoticeDetail, NoticeDetail.bulletin_id == Bulletin.id)
        .outerjoin(EventDetail, EventDetail.bulletin_id == Bulletin.id)
        .filter(
            or_(
                NoticeDetail.attachment_filename == safe_name,
                EventDetail.poster_filename == safe_name,
            )
        )
        .first()
    )
    if bulletin is None:
        raise APIError("Attachment not found.", status_code=404, code="NOT_FOUND")

    user = g.current_user
    if user.role != SystemRole.ADMINISTRATOR and bulletin.author_id != user.id:
        if bulletin.status != BulletinStatus.PUBLISHED or not _can_user_view_bulletin(
            bulletin, user
        ):
            raise APIError(
                "You do not have permission to access this attachment.",
                status_code=403,
                code="FORBIDDEN",
            )

    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "bulletins")
    if not os.path.isfile(os.path.join(file_dir, safe_name)):
        raise APIError("Attachment not found.", status_code=404, code="NOT_FOUND")

    response = send_from_directory(file_dir, safe_name)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
