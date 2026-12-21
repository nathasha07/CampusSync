"""Ride Sharing ORM models: rides, seat requests, and geocoding/routing cache."""

from enum import Enum
import json

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class RideStatus(str, Enum):
    ACTIVE = "ACTIVE"
    FULL = "FULL"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    REMOVED = "REMOVED"


class RideRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class Ride(TimestampMixin, db.Model):
    """A campus carpool ride offered by an authenticated student or faculty member."""

    __tablename__ = "rides"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pickup_name = db.Column(db.String(200), nullable=False)
    pickup_lat = db.Column(db.Float, nullable=False)
    pickup_lng = db.Column(db.Float, nullable=False)
    destination_name = db.Column(db.String(200), nullable=False)
    destination_lat = db.Column(db.Float, nullable=False)
    destination_lng = db.Column(db.Float, nullable=False)
    departure_date = db.Column(db.Date, nullable=False, index=True)
    departure_time = db.Column(db.Time, nullable=False)
    vehicle_details = db.Column(db.String(150), nullable=False)
    total_seats = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text, nullable=True)

    # Routing metadata (stored only when OSRM/provider succeeds; never fabricated)
    route_distance_km = db.Column(db.Float, nullable=True)
    route_duration_min = db.Column(db.Float, nullable=True)
    route_geometry_json = db.Column(db.Text, nullable=True)
    route_verified = db.Column(db.Boolean, default=False, nullable=False)
    route_provider = db.Column(db.String(60), nullable=True)

    status = db.Column(
        db.Enum(RideStatus, native_enum=False, length=20),
        nullable=False,
        default=RideStatus.ACTIVE,
        index=True,
    )
    moderation_note = db.Column(db.String(500), nullable=True)

    owner = db.relationship("User", foreign_keys=[owner_id])
    requests = db.relationship(
        "RideRequest",
        back_populates="ride",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        owner_name = (
            self.owner.profile.full_name if self.owner and self.owner.profile else None
        )
        owner_dept = None
        if self.owner:
            if self.owner.student_profile and self.owner.student_profile.department:
                owner_dept = self.owner.student_profile.department.code
            elif self.owner.faculty_profile and self.owner.faculty_profile.department:
                owner_dept = self.owner.faculty_profile.department.code

        geometry = None
        if self.route_geometry_json:
            try:
                geometry = json.loads(self.route_geometry_json)
            except json.JSONDecodeError:
                geometry = None

        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "owner_name": owner_name,
            "owner_department": owner_dept,
            "owner_role": self.owner.role.value if self.owner else None,
            "pickup_name": self.pickup_name,
            "pickup_lat": self.pickup_lat,
            "pickup_lng": self.pickup_lng,
            "destination_name": self.destination_name,
            "destination_lat": self.destination_lat,
            "destination_lng": self.destination_lng,
            "departure_date": self.departure_date.isoformat() if self.departure_date else None,
            "departure_time": (
                self.departure_time.strftime("%H:%M") if self.departure_time else None
            ),
            "vehicle_details": self.vehicle_details,
            "total_seats": self.total_seats,
            "available_seats": self.available_seats,
            "notes": self.notes,
            "route_distance_km": self.route_distance_km,
            "route_duration_min": self.route_duration_min,
            "route_geometry": geometry,
            "route_verified": self.route_verified,
            "route_provider": self.route_provider,
            "status": self.status.value,
            "moderation_note": self.moderation_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RideRequest(TimestampMixin, db.Model):
    """Seat request submitted by a student or faculty passenger for an offered ride."""

    __tablename__ = "ride_requests"

    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(
        db.Integer,
        db.ForeignKey("rides.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    passenger_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seats_requested = db.Column(db.Integer, nullable=False, default=1)
    pickup_note = db.Column(db.String(300), nullable=True)
    passenger_pickup_name = db.Column(db.String(200), nullable=True)
    passenger_pickup_lat = db.Column(db.Float, nullable=True)
    passenger_pickup_lng = db.Column(db.Float, nullable=True)
    status = db.Column(
        db.Enum(RideRequestStatus, native_enum=False, length=20),
        nullable=False,
        default=RideRequestStatus.PENDING,
        index=True,
    )
    decision_note = db.Column(db.String(500), nullable=True)
    decided_at = db.Column(db.DateTime(timezone=True), nullable=True)

    ride = db.relationship("Ride", back_populates="requests")
    passenger = db.relationship("User", foreign_keys=[passenger_id])

    def to_dict(self, include_contact: bool = False) -> dict:
        geometry = None
        if self.ride and self.ride.route_geometry_json:
            try:
                geometry = json.loads(self.ride.route_geometry_json)
            except json.JSONDecodeError:
                geometry = None

        data = {
            "id": self.id,
            "ride_id": self.ride_id,
            "ride_pickup": self.ride.pickup_name if self.ride else None,
            "ride_pickup_lat": self.ride.pickup_lat if self.ride else None,
            "ride_pickup_lng": self.ride.pickup_lng if self.ride else None,
            "ride_destination": self.ride.destination_name if self.ride else None,
            "ride_destination_lat": self.ride.destination_lat if self.ride else None,
            "ride_destination_lng": self.ride.destination_lng if self.ride else None,
            "ride_route_geometry": geometry,
            "ride_route_verified": self.ride.route_verified if self.ride else False,
            "ride_departure_date": (
                self.ride.departure_date.isoformat()
                if self.ride and self.ride.departure_date
                else None
            ),
            "ride_departure_time": (
                self.ride.departure_time.strftime("%H:%M")
                if self.ride and self.ride.departure_time
                else None
            ),
            "ride_status": self.ride.status.value if self.ride else None,
            "passenger_id": self.passenger_id,
            "passenger_name": (
                self.passenger.profile.full_name
                if self.passenger and self.passenger.profile
                else None
            ),
            "seats_requested": self.seats_requested,
            "pickup_note": self.pickup_note,
            "passenger_pickup_name": self.passenger_pickup_name,
            "passenger_pickup_lat": self.passenger_pickup_lat,
            "passenger_pickup_lng": self.passenger_pickup_lng,
            "status": self.status.value,
            "decision_note": self.decision_note,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        # Only reveal institutional contact info between approved carpool participants.
        if include_contact and self.status == RideRequestStatus.APPROVED:
            data["owner_email"] = (
                self.ride.owner.email if self.ride and self.ride.owner else None
            )
            data["passenger_email"] = self.passenger.email if self.passenger else None
        return data


class GeoRouteCache(db.Model):
    """Short-lived cache for Nominatim geocoding and OSRM routing responses."""

    __tablename__ = "geo_route_cache"

    id = db.Column(db.Integer, primary_key=True)
    cache_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    cache_type = db.Column(db.String(20), nullable=False)
    payload_json = db.Column(db.Text, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
