"""Ride Sharing business logic with transaction-safe seat management."""

from datetime import date, time
import json

from sqlalchemy import func, or_

from app.extensions import db
from app.models.base import utcnow
from app.models.ride import Ride, RideRequest, RideRequestStatus, RideStatus
from app.models.user import SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.services.routing_service import calculate_driving_route, validate_coordinates
from app.utils.audit import record_audit_log
from app.utils.errors import APIError


def list_rides(
    q: str = "",
    departure_date_raw: str = "",
    status: str = "",
    owner_id: int | None = None,
    include_removed: bool = False,
) -> list[dict]:
    """Browse and filter upcoming or owned rides."""
    query = Ride.query
    if not include_removed:
        query = query.filter(Ride.status != RideStatus.REMOVED)

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Ride.pickup_name).like(pattern),
                func.lower(Ride.destination_name).like(pattern),
                func.lower(Ride.vehicle_details).like(pattern),
            )
        )

    if departure_date_raw:
        try:
            dep_date = date.fromisoformat(departure_date_raw.strip())
        except ValueError as exc:
            raise APIError(
                "departure_date filter must be YYYY-MM-DD.",
                status_code=422,
                code="VALIDATION_ERROR",
            ) from exc
        query = query.filter(Ride.departure_date == dep_date)

    if status:
        try:
            parsed_status = RideStatus(status.strip().upper())
        except ValueError as exc:
            raise APIError("Invalid ride status filter.", status_code=422, code="VALIDATION_ERROR") from exc
        query = query.filter(Ride.status == parsed_status)
    elif owner_id is None:
        # Default public browse shows bookable upcoming rides
        query = query.filter(Ride.status.in_([RideStatus.ACTIVE, RideStatus.FULL]))

    items = query.order_by(Ride.departure_date.asc(), Ride.departure_time.asc()).all()
    return [r.to_dict() for r in items]


def create_ride(owner: User, payload: dict) -> Ride:
    """Create a campus carpool ride; route lookup uses OSRM with graceful fallback."""
    pickup_name = (payload.get("pickup_name") or "").strip()
    destination_name = (payload.get("destination_name") or "").strip()
    vehicle_details = (payload.get("vehicle_details") or "").strip()
    dep_date_raw = (payload.get("departure_date") or "").strip()
    dep_time_raw = (payload.get("departure_time") or "").strip()
    notes = (payload.get("notes") or "").strip() or None

    if not all([pickup_name, destination_name, vehicle_details, dep_date_raw, dep_time_raw]):
        raise APIError(
            "pickup_name, destination_name, departure_date, departure_time, and vehicle_details are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    p_lat, p_lng = validate_coordinates(
        payload.get("pickup_lat"), payload.get("pickup_lng"), "Pickup"
    )
    d_lat, d_lng = validate_coordinates(
        payload.get("destination_lat"), payload.get("destination_lng"), "Destination"
    )
    if p_lat == d_lat and p_lng == d_lng:
        raise APIError(
            "Pickup and destination locations must be different.",
            status_code=422,
            code="INVALID_COORDINATES",
        )

    try:
        departure_date = date.fromisoformat(dep_date_raw)
    except ValueError as exc:
        raise APIError("departure_date must be YYYY-MM-DD.", status_code=422, code="VALIDATION_ERROR") from exc

    try:
        parts = dep_time_raw.split(":")
        departure_time = time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError) as exc:
        raise APIError("departure_time must be HH:MM.", status_code=422, code="VALIDATION_ERROR") from exc

    try:
        total_seats = int(payload.get("total_seats", 1))
    except (TypeError, ValueError) as exc:
        raise APIError("total_seats must be an integer.", status_code=422, code="VALIDATION_ERROR") from exc
    if not (1 <= total_seats <= 8):
        raise APIError("total_seats must be between 1 and 8.", status_code=422, code="VALIDATION_ERROR")

    # Always resolve route server-side via routing_service; never trust fabricated client metrics.
    route_info = calculate_driving_route(p_lat, p_lng, d_lat, d_lng)

    ride = Ride(
        owner_id=owner.id,
        pickup_name=pickup_name[:200],
        pickup_lat=p_lat,
        pickup_lng=p_lng,
        destination_name=destination_name[:200],
        destination_lat=d_lat,
        destination_lng=d_lng,
        departure_date=departure_date,
        departure_time=departure_time,
        vehicle_details=vehicle_details[:150],
        total_seats=total_seats,
        available_seats=total_seats,
        notes=notes,
        route_distance_km=route_info["distance_km"] if route_info["verified"] else None,
        route_duration_min=route_info["duration_min"] if route_info["verified"] else None,
        route_geometry_json=(
            json.dumps(route_info["geometry"]) if route_info["verified"] else None
        ),
        route_verified=bool(route_info["verified"]),
        route_provider=route_info["provider"] if route_info["verified"] else None,
        status=RideStatus.ACTIVE,
    )
    db.session.add(ride)
    db.session.flush()
    record_audit_log(
        action="RIDE_CREATED",
        actor_user_id=owner.id,
        entity_type="ride",
        entity_id=ride.id,
        details={"route_verified": ride.route_verified},
    )
    db.session.commit()
    return ride


def request_ride_seat(
    ride_id: int,
    passenger: User,
    seats_requested: int = 1,
    pickup_note: str = "",
    passenger_pickup_lat: float | None = None,
    passenger_pickup_lng: float | None = None,
    passenger_pickup_name: str = "",
) -> RideRequest:
    """Request seats on an active ride with optional pinned passenger pickup coordinates."""
    ride = db.session.get(Ride, ride_id)
    if ride is None or ride.status == RideStatus.REMOVED:
        raise APIError("Ride not found.", status_code=404, code="NOT_FOUND")

    if ride.owner_id == passenger.id:
        raise APIError(
            "You cannot book a seat on your own ride.",
            status_code=400,
            code="SELF_BOOKING_NOT_ALLOWED",
        )

    if ride.status in (RideStatus.CANCELLED, RideStatus.COMPLETED, RideStatus.FULL):
        raise APIError(
            f"Cannot request a seat because ride status is {ride.status.value}.",
            status_code=400,
            code="RIDE_NOT_BOOKABLE",
        )

    if ride.departure_date < utcnow().date():
        raise APIError("Cannot request seats on an expired ride.", status_code=400, code="RIDE_EXPIRED")

    try:
        seats = int(seats_requested)
    except (TypeError, ValueError) as exc:
        raise APIError("seats_requested must be an integer.", status_code=422, code="VALIDATION_ERROR") from exc

    if seats < 1 or seats > ride.available_seats:
        raise APIError(
            f"Requested seats ({seats}) exceed available seats ({ride.available_seats}).",
            status_code=400,
            code="INSUFFICIENT_SEATS",
        )

    existing = RideRequest.query.filter(
        RideRequest.ride_id == ride.id,
        RideRequest.passenger_id == passenger.id,
        RideRequest.status.in_([RideRequestStatus.PENDING, RideRequestStatus.APPROVED]),
    ).first()
    if existing is not None:
        raise APIError(
            "You already have an active seat request for this ride.",
            status_code=409,
            code="DUPLICATE_REQUEST",
        )

    p_lat, p_lng = None, None
    if passenger_pickup_lat is not None or passenger_pickup_lng is not None:
        if passenger_pickup_lat is None or passenger_pickup_lng is None:
            raise APIError(
                "Both passenger_pickup_lat and passenger_pickup_lng must be provided together.",
                status_code=422,
                code="INVALID_COORDINATES",
            )
        p_lat, p_lng = validate_coordinates(
            passenger_pickup_lat, passenger_pickup_lng, "Passenger pickup"
        )

    req = RideRequest(
        ride_id=ride.id,
        passenger_id=passenger.id,
        seats_requested=seats,
        pickup_note=(pickup_note or "").strip()[:300] or None,
        passenger_pickup_name=(passenger_pickup_name or "").strip()[:200] or None,
        passenger_pickup_lat=p_lat,
        passenger_pickup_lng=p_lng,
        status=RideRequestStatus.PENDING,
    )
    db.session.add(req)
    if ride.owner_id != passenger.id:
        create_notifications_for_users(
            [ride.owner_id],
            category="RIDE_SHARING",
            title=f"New Seat Request: {ride.destination_name}",
            message=f"A passenger requested {seats} seat(s) for your ride on {ride.departure_date.isoformat()}.",
            link_path="/rides",
        )
    db.session.commit()
    return req


def decide_ride_request(
    request_id: int, actor: User, action: str, decision_note: str = ""
) -> RideRequest:
    """Owner or admin approves or rejects a seat request with transaction-safe seat checks."""
    req = db.session.get(RideRequest, request_id)
    if req is None:
        raise APIError("Ride request not found.", status_code=404, code="NOT_FOUND")

    if req.ride.owner_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only the ride owner or an administrator can decide seat requests.",
            status_code=403,
            code="FORBIDDEN",
        )

    if req.status != RideRequestStatus.PENDING:
        raise APIError("Only PENDING seat requests can be decided.", status_code=400, code="INVALID_STATE")

    normalized = (action or "").strip().upper()
    if normalized not in ("APPROVE", "REJECT"):
        raise APIError("Action must be APPROVE or REJECT.", status_code=400, code="VALIDATION_ERROR")

    now = utcnow()
    note = (decision_note or "").strip()[:500] or None

    if normalized == "REJECT":
        req.status = RideRequestStatus.REJECTED
        req.decision_note = note
        req.decided_at = now
        if req.passenger_id != actor.id:
            create_notifications_for_users(
                [req.passenger_id],
                category="RIDE_SHARING",
                title=f"Seat Request Rejected: {req.ride.destination_name}",
                message=(note or "Your ride seat request was declined.")[:240],
                link_path="/rides",
            )
        db.session.commit()
        return req

    # Lock ride row inside transaction to prevent concurrent overbooking.
    ride = db.session.query(Ride).filter(Ride.id == req.ride_id).with_for_update().first()
    if ride is None or ride.status != RideStatus.ACTIVE:
        raise APIError("Ride is no longer ACTIVE for booking.", status_code=409, code="RIDE_NOT_BOOKABLE")

    if ride.available_seats < req.seats_requested:
        raise APIError(
            "Not enough available seats remaining to approve this request.",
            status_code=409,
            code="INSUFFICIENT_SEATS",
        )

    ride.available_seats -= req.seats_requested
    if ride.available_seats == 0:
        ride.status = RideStatus.FULL

    req.status = RideRequestStatus.APPROVED
    req.decision_note = note
    req.decided_at = now
    if req.passenger_id != actor.id:
        create_notifications_for_users(
            [req.passenger_id],
            category="RIDE_SHARING",
            title=f"Seat Request Approved: {ride.destination_name}",
            message=(
                note
                or f"Your request for {req.seats_requested} seat(s) on {ride.departure_date.isoformat()} was approved."
            )[:240],
            link_path="/rides",
        )
    db.session.commit()
    return req


def cancel_ride_request(request_id: int, passenger: User) -> RideRequest:
    """Passenger cancels a pending or approved seat request; restores seats atomically."""
    req = db.session.get(RideRequest, request_id)
    if req is None:
        raise APIError("Ride request not found.", status_code=404, code="NOT_FOUND")

    if req.passenger_id != passenger.id:
        raise APIError("You can only cancel your own seat requests.", status_code=403, code="FORBIDDEN")

    if req.status not in (RideRequestStatus.PENDING, RideRequestStatus.APPROVED):
        raise APIError("Only PENDING or APPROVED requests can be cancelled.", status_code=400, code="INVALID_STATE")

    ride = db.session.query(Ride).filter(Ride.id == req.ride_id).with_for_update().first()
    if ride.status in (RideStatus.COMPLETED, RideStatus.CANCELLED, RideStatus.REMOVED):
        raise APIError(
            f"Cannot cancel request because ride is already {ride.status.value}.",
            status_code=400,
            code="INVALID_STATE",
        )

    was_approved = req.status == RideRequestStatus.APPROVED
    req.status = RideRequestStatus.CANCELLED
    if was_approved:
        ride.available_seats = min(ride.total_seats, ride.available_seats + req.seats_requested)
        if ride.status == RideStatus.FULL and ride.available_seats > 0:
            ride.status = RideStatus.ACTIVE

    if ride.owner_id != passenger.id:
        create_notifications_for_users(
            [ride.owner_id],
            category="RIDE_SHARING",
            title=f"Seat Request Cancelled: {ride.destination_name}",
            message="A passenger cancelled their seat request for your ride.",
            link_path="/rides",
        )

    db.session.commit()
    return req


def update_ride_status(
    ride_id: int, actor: User, new_status_raw: str, moderation_note: str = ""
) -> Ride:
    """Allow owner to complete/cancel own ride, or administrator to moderate."""
    ride = db.session.get(Ride, ride_id)
    if ride is None:
        raise APIError("Ride not found.", status_code=404, code="NOT_FOUND")

    try:
        target_status = RideStatus(new_status_raw.strip().upper())
    except ValueError as exc:
        raise APIError("Invalid ride status.", status_code=422, code="VALIDATION_ERROR") from exc

    is_admin = actor.role == SystemRole.ADMINISTRATOR
    if target_status == RideStatus.REMOVED:
        if not is_admin:
            raise APIError("Only administrators can remove rides.", status_code=403, code="FORBIDDEN")
    elif ride.owner_id != actor.id and not is_admin:
        raise APIError("Only the ride owner can manage this ride.", status_code=403, code="FORBIDDEN")

    terminal_statuses = (RideStatus.COMPLETED, RideStatus.CANCELLED, RideStatus.REMOVED)
    if target_status not in terminal_statuses:
        raise APIError(
            "Ride status can only transition to CANCELLED, COMPLETED, or REMOVED.",
            status_code=400,
            code="INVALID_STATE",
        )

    if ride.status in terminal_statuses:
        raise APIError(
            f"Cannot change status of a ride that is already {ride.status.value}.",
            status_code=409,
            code="INVALID_STATE",
        )

    if target_status == RideStatus.REMOVED:
        ride.moderation_note = (moderation_note or "").strip()[:500] or None

    old_status = ride.status
    ride.status = target_status
    if target_status in (RideStatus.CANCELLED, RideStatus.REMOVED):
        now = utcnow()
        open_reqs = RideRequest.query.filter(
            RideRequest.ride_id == ride.id,
            RideRequest.status.in_([RideRequestStatus.PENDING, RideRequestStatus.APPROVED]),
        ).all()
        for r in open_reqs:
            r.status = RideRequestStatus.CANCELLED
            r.decision_note = f"Ride was {target_status.value.lower()}."
            r.decided_at = now
        if old_status != target_status:
            passenger_ids = [r.passenger_id for r in open_reqs if r.passenger_id != actor.id]
            if passenger_ids:
                create_notifications_for_users(
                    passenger_ids,
                    category="RIDE_SHARING",
                    title=f"Ride {target_status.value.title()}: {ride.destination_name}",
                    message=f"The ride scheduled for {ride.departure_date.isoformat()} was {target_status.value.lower()}.",
                    link_path="/rides",
                )
            if target_status == RideStatus.REMOVED and ride.owner_id != actor.id:
                create_notifications_for_users(
                    [ride.owner_id],
                    category="RIDE_SHARING",
                    title=f"Ride Removed: {ride.destination_name}",
                    message=(ride.moderation_note or "Your ride was removed by an administrator.")[:240],
                    link_path="/rides",
                )
    elif target_status == RideStatus.COMPLETED and old_status != RideStatus.COMPLETED:
        approved_ids = [
            uid
            for (uid,) in db.session.query(RideRequest.passenger_id)
            .filter(
                RideRequest.ride_id == ride.id,
                RideRequest.status == RideRequestStatus.APPROVED,
            )
            .all()
            if uid != actor.id
        ]
        if approved_ids:
            create_notifications_for_users(
                approved_ids,
                category="RIDE_SHARING",
                title=f"Ride Completed: {ride.destination_name}",
                message=f"The ride on {ride.departure_date.isoformat()} has been marked completed.",
                link_path="/rides",
            )

    record_audit_log(
        action="RIDE_STATUS_UPDATED",
        actor_user_id=actor.id,
        entity_type="ride",
        entity_id=ride.id,
        details={"status": target_status.value},
    )
    db.session.commit()
    return ride
