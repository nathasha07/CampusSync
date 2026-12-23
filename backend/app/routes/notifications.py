"""In-app notifications REST API routes."""

from flask import Blueprint, g, jsonify, request

from app.middleware.auth import require_auth
from app.services.notification_service import (
    list_user_notifications_paginated,
    mark_all_notifications_read,
    mark_notification_read,
)

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.get("/")
@require_auth()
def get_notifications():
    """Return paginated, filterable notifications and global unread count for current user."""
    unread_only = request.args.get("unread_only", "false").lower() == "true"
    data = list_user_notifications_paginated(
        g.current_user.id,
        unread_only=unread_only,
        category=request.args.get("category"),
        page_raw=request.args.get("page"),
        per_page_raw=request.args.get("per_page"),
    )
    return jsonify({"success": True, "data": data}), 200


@notifications_bp.post("/<int:notification_id>/read")
@require_auth()
def read_notification(notification_id: int):
    """Mark one notification belonging to the authenticated user as read."""
    notif = mark_notification_read(notification_id, g.current_user.id)
    return jsonify({"success": True, "data": {"notification": notif.to_dict()}}), 200


@notifications_bp.post("/read-all")
@require_auth()
def read_all_notifications():
    """Mark all unread notifications belonging to the authenticated user as read."""
    updated = mark_all_notifications_read(g.current_user.id)
    return jsonify({"success": True, "data": {"marked_count": updated}}), 200
