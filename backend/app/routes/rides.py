"""Campus Ride Sharing and OpenStreetMap routing REST API routes."""

from flask import Blueprint, g, jsonify, request

from app.extensions import db, limiter
from app.middleware.auth import require_auth, require_roles
from app.models.ride import Ride, RideRequest
from app.models.user import SystemRole
from app.services.ride_service import (
    cancel_ride_request,
    create_ride,
    decide_ride_request,
    list_rides,
    request_ride_seat,
    update_ride_status,
)
from app.services.routing_service import calculate_driving_route, geocode_place
from app.utils.errors import APIError

rides_bp = Blueprint("rides", __name__)


@rides_bp.get("/geocode")
@require_auth()
@limiter.limit("15 per minute")
def geocode_search():
    """Rate-limited explicit place search backed by Nominatim + DB cache."""
    result = geocode_place(request.args.get("q", ""))
    return jsonify({"success": True, "data": result}), 200


@rides_bp.post("/route-preview")
@require_auth()
@limiter.limit("30 per minute")
def preview_route():
    """Calculate driving route between pickup and destination via OSRM + DB cache."""
    payload = request.get_json(silent=True) or {}
    result = calculate_driving_route(
        payload.get("pickup_lat"),
        payload.get("pickup_lng"),
        payload.get("destination_lat"),
        payload.get("destination_lng"),
    )
    return jsonify({"success": True, "data": result}), 200


@rides_bp.get("/")
@require_auth()
def get_rides():
    """Browse upcoming rides or filter by location, date, status, or owner."""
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
    rides = list_rides(
        q=request.args.get("q", ""),
        departure_date_raw=request.args.get("departure_date", ""),
        status=request.args.get("status", ""),
        owner_id=owner_id,
        include_removed=include_removed,
    )
    return jsonify({"success": True, "data": {"rides": rides}}), 200


@rides_bp.post("/")
@require_auth()
def post_ride():
    """Publish a new campus carpool ride offering."""
    payload = request.get_json(silent=True) or {}
    ride = create_ride(g.current_user, payload)
    return jsonify({"success": True, "data": {"ride": ride.to_dict()}}), 201


@rides_bp.get("/<int:ride_id>")
@require_auth()
def get_ride_detail(ride_id: int):
    """Fetch ride details and planned route for passenger inspection."""
    ride = db.session.get(Ride, ride_id)
    if ride is None or (
        ride.status.value == "REMOVED" and g.current_user.role != SystemRole.ADMINISTRATOR
    ):
        raise APIError("Ride not found.", status_code=404, code="NOT_FOUND")
    return jsonify({"success": True, "data": {"ride": ride.to_dict()}}), 200


@rides_bp.post("/<int:ride_id>/status")
@require_auth()
def change_ride_status(ride_id: int):
    """Owner marks ride COMPLETED/CANCELLED, or administrator moderates."""
    payload = request.get_json(silent=True) or {}
    ride = update_ride_status(
        ride_id=ride_id,
        actor=g.current_user,
        new_status_raw=payload.get("status", ""),
        moderation_note=payload.get("moderation_note", ""),
    )
    return jsonify({"success": True, "data": {"ride": ride.to_dict()}}), 200


@rides_bp.post("/<int:ride_id>/requests")
@require_auth()
def book_ride_seat(ride_id: int):
    """Submit a seat request for an upcoming ride."""
    payload = request.get_json(silent=True) or {}
    req = request_ride_seat(
        ride_id=ride_id,
        passenger=g.current_user,
        seats_requested=payload.get("seats_requested", 1),
        pickup_note=payload.get("pickup_note", ""),
        passenger_pickup_lat=payload.get("passenger_pickup_lat"),
        passenger_pickup_lng=payload.get("passenger_pickup_lng"),
        passenger_pickup_name=payload.get("passenger_pickup_name", ""),
    )
    return jsonify({"success": True, "data": {"request": req.to_dict()}}), 201


@rides_bp.get("/requests/mine")
@require_auth()
def my_ride_requests():
    """List seat requests and booking history for the current passenger."""
    reqs = (
        RideRequest.query.filter_by(passenger_id=g.current_user.id)
        .order_by(RideRequest.created_at.desc())
        .all()
    )
    return (
        jsonify(
            {"success": True, "data": {"requests": [r.to_dict(include_contact=True) for r in reqs]}}
        ),
        200,
    )


@rides_bp.get("/requests/incoming")
@require_auth()
def incoming_ride_requests():
    """List seat requests received for rides offered by the current user."""
    reqs = (
        RideRequest.query.join(Ride)
        .filter(Ride.owner_id == g.current_user.id)
        .order_by(RideRequest.created_at.desc())
        .all()
    )
    return (
        jsonify(
            {"success": True, "data": {"requests": [r.to_dict(include_contact=True) for r in reqs]}}
        ),
        200,
    )


@rides_bp.post("/requests/<int:request_id>/decide")
@require_auth()
def decide_seat_request(request_id: int):
    """Approve or reject a seat request (ride owner or administrator)."""
    payload = request.get_json(silent=True) or {}
    req = decide_ride_request(
        request_id=request_id,
        actor=g.current_user,
        action=payload.get("action", ""),
        decision_note=payload.get("decision_note", ""),
    )
    return (
        jsonify({"success": True, "data": {"request": req.to_dict(include_contact=True)}}),
        200,
    )


@rides_bp.post("/requests/<int:request_id>/cancel")
@require_auth()
def cancel_seat_request(request_id: int):
    """Passenger cancels their pending or approved seat request."""
    req = cancel_ride_request(request_id=request_id, passenger=g.current_user)
    return jsonify({"success": True, "data": {"request": req.to_dict()}}), 200


@rides_bp.post("/admin/<int:ride_id>/moderate")
@require_roles(SystemRole.ADMINISTRATOR)
def moderate_ride(ride_id: int):
    """Administrator removes a ride listing."""
    payload = request.get_json(silent=True) or {}
    ride = update_ride_status(
        ride_id=ride_id,
        actor=g.current_user,
        new_status_raw=payload.get("status", "REMOVED"),
        moderation_note=payload.get("moderation_note", ""),
    )
    return jsonify({"success": True, "data": {"ride": ride.to_dict()}}), 200
