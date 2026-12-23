"""Administrator-only aggregate analytics REST API routes (no PII, no leaderboard)."""

from flask import Blueprint, jsonify, request

from app.middleware.auth import require_roles
from app.models.user import SystemRole
from app.services.analytics_service import (
    get_complaint_analytics,
    get_department_analytics,
    get_module_analytics,
    get_overview_analytics,
    get_service_analytics,
)

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/overview")
@require_roles(SystemRole.ADMINISTRATOR)
def analytics_overview():
    """Return high-level aggregate KPIs and daily cross-module trends (ADMINISTRATOR only)."""
    data = get_overview_analytics(
        date_from_raw=request.args.get("date_from"),
        date_to_raw=request.args.get("date_to"),
    )
    return jsonify({"success": True, "data": data}), 200


@analytics_bp.get("/departments")
@require_roles(SystemRole.ADMINISTRATOR)
def analytics_departments():
    """Return department-wise active user counts and activity totals (ADMINISTRATOR only)."""
    include_inactive = request.args.get("include_inactive", "false").lower() == "true"
    data = get_department_analytics(
        date_from_raw=request.args.get("date_from"),
        date_to_raw=request.args.get("date_to"),
        include_inactive=include_inactive,
    )
    return jsonify({"success": True, "data": data}), 200


@analytics_bp.get("/complaints")
@require_roles(SystemRole.ADMINISTRATOR)
def analytics_complaints():
    """Return aggregate complaint breakdown, reopen count, and resolution time (ADMINISTRATOR only)."""
    data = get_complaint_analytics(
        date_from_raw=request.args.get("date_from"),
        date_to_raw=request.args.get("date_to"),
    )
    return jsonify({"success": True, "data": data}), 200


@analytics_bp.get("/services")
@require_roles(SystemRole.ADMINISTRATOR)
def analytics_services():
    """Return aggregate Campus Service Booking rates, turnaround, and demand (ADMINISTRATOR only)."""
    data = get_service_analytics(
        date_from_raw=request.args.get("date_from"),
        date_to_raw=request.args.get("date_to"),
    )
    return jsonify({"success": True, "data": data}), 200


@analytics_bp.get("/modules")
@require_roles(SystemRole.ADMINISTRATOR)
def analytics_modules():
    """Return aggregate analytics across all CampusSync modules (ADMINISTRATOR only)."""
    data = get_module_analytics(
        date_from_raw=request.args.get("date_from"),
        date_to_raw=request.args.get("date_to"),
    )
    return jsonify({"success": True, "data": data}), 200
