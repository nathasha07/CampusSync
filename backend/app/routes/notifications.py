"""In-app notifications REST API routes."""

from flask import Blueprint, g, jsonify, request

from app.middleware.auth import require_auth
from app.services.notification_service import (
    count_unread_notifications,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.get("/")
@require_auth()
def get_notifications():
    """Return the authenticated user's notifications and unread count."""
    unread_only = request.args.get("unread_only", "false").lower() == "true"
    items = list_user_notifications(g.current_user.id, unread_only=unread_only)
    unread_count = count_unread_notifications(g.current_user.id)
    return (
        jsonify(
            {
                "success": True,
                "data": {"notifications": items, "unread_count": unread_count},
            }
        ),
        200,
    )


@notifications_bp.post("/<int:notification_id>/read")
@require_auth()
def read_notification(notification_id: int):
    """Mark one notification as read."""
    notif = mark_notification_read(notification_id, g.current_user.id)
    return jsonify({"success": True, "data": {"notification": notif.to_dict()}}), 200


@notifications_bp.post("/read-all")
@require_auth()
def read_all_notifications():
    """Mark all unread notifications as read."""
    updated = mark_all_notifications_read(g.current_user.id)
    return jsonify({"success": True, "data": {"marked_count": updated}}), 200
