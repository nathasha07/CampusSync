"""Resource Exchange ORM models: listings, borrow/exchange requests, and reports."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin


class ResourceCategory(str, Enum):
    BOOKS = "BOOKS"
    ELECTRONICS = "ELECTRONICS"
    LAB_EQUIPMENT = "LAB_EQUIPMENT"
    STATIONERY = "STATIONERY"
    SPORTS_EQUIPMENT = "SPORTS_EQUIPMENT"
    OTHER = "OTHER"


class ResourceCondition(str, Enum):
    NEW = "NEW"
    LIKE_NEW = "LIKE_NEW"
    GOOD = "GOOD"
    FAIR = "FAIR"


class ExchangePreference(str, Enum):
    LEND = "LEND"
    EXCHANGE = "EXCHANGE"
    GIVE_AWAY = "GIVE_AWAY"


class ResourceStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    LENT_OUT = "LENT_OUT"
    UNAVAILABLE = "UNAVAILABLE"
    REMOVED = "REMOVED"


class ResourceRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    RETURNED = "RETURNED"
    COMPLETED = "COMPLETED"


class ReportStatus(str, Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class ResourceListing(TimestampMixin, db.Model):
    """A campus resource shared for lending, exchange, or giveaway."""

    __tablename__ = "resource_listings"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(
        db.Enum(ResourceCategory, native_enum=False, length=30),
        nullable=False,
        index=True,
    )
    condition = db.Column(
        db.Enum(ResourceCondition, native_enum=False, length=20),
        nullable=False,
    )
    preference = db.Column(
        db.Enum(ExchangePreference, native_enum=False, length=20),
        nullable=False,
        index=True,
    )
    status = db.Column(
        db.Enum(ResourceStatus, native_enum=False, length=20),
        nullable=False,
        default=ResourceStatus.AVAILABLE,
        index=True,
    )
    pickup_location = db.Column(db.String(150), nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    moderation_note = db.Column(db.String(500), nullable=True)

    owner = db.relationship("User", foreign_keys=[owner_id])
    requests = db.relationship(
        "ResourceRequest",
        back_populates="listing",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reports = db.relationship(
        "ResourceReport",
        back_populates="listing",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        owner_name = (
            self.owner.profile.full_name
            if self.owner and self.owner.profile
            else (self.owner.email if self.owner else None)
        )
        owner_dept = None
        if self.owner:
            if self.owner.student_profile and self.owner.student_profile.department:
                owner_dept = self.owner.student_profile.department.code
            elif self.owner.faculty_profile and self.owner.faculty_profile.department:
                owner_dept = self.owner.faculty_profile.department.code

        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "owner_name": owner_name,
            "owner_department": owner_dept,
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "condition": self.condition.value,
            "preference": self.preference.value,
            "status": self.status.value,
            "pickup_location": self.pickup_location,
            "image_url": (
                f"/api/v1/resources/images/{self.image_filename}"
                if self.image_filename
                else None
            ),
            "moderation_note": self.moderation_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ResourceRequest(TimestampMixin, db.Model):
    """Borrow, exchange, or claim request for a ResourceListing."""

    __tablename__ = "resource_requests"

    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(
        db.Integer,
        db.ForeignKey("resource_listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requester_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    message = db.Column(db.Text, nullable=False)
    proposed_return_date = db.Column(db.Date, nullable=True)
    status = db.Column(
        db.Enum(ResourceRequestStatus, native_enum=False, length=20),
        nullable=False,
        default=ResourceRequestStatus.PENDING,
        index=True,
    )
    owner_response_note = db.Column(db.String(500), nullable=True)
    decided_at = db.Column(db.DateTime(timezone=True), nullable=True)
    owner_confirmed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    requester_confirmed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    returned_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    listing = db.relationship("ResourceListing", back_populates="requests")
    requester = db.relationship("User", foreign_keys=[requester_id])

    def to_dict(self, include_contact: bool = False) -> dict:
        requester_name = (
            self.requester.profile.full_name
            if self.requester and self.requester.profile
            else (self.requester.email if self.requester else None)
        )
        data = {
            "id": self.id,
            "listing_id": self.listing_id,
            "listing_title": self.listing.title if self.listing else None,
            "listing_status": self.listing.status.value if self.listing else None,
            "listing_preference": (
                self.listing.preference.value
                if self.listing and self.listing.preference
                else None
            ),
            "requester_id": self.requester_id,
            "requester_name": requester_name,
            "message": self.message,
            "proposed_return_date": (
                self.proposed_return_date.isoformat() if self.proposed_return_date else None
            ),
            "status": self.status.value,
            "owner_response_note": self.owner_response_note,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "owner_confirmed_at": (
                self.owner_confirmed_at.isoformat() if self.owner_confirmed_at else None
            ),
            "requester_confirmed_at": (
                self.requester_confirmed_at.isoformat() if self.requester_confirmed_at else None
            ),
            "returned_at": self.returned_at.isoformat() if self.returned_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        # Only reveal institutional contact info between approved parties, never publicly.
        if include_contact and self.status == ResourceRequestStatus.APPROVED:
            data["owner_email"] = (
                self.listing.owner.email if self.listing and self.listing.owner else None
            )
            data["requester_email"] = self.requester.email if self.requester else None
        return data


class ResourceReport(TimestampMixin, db.Model):
    """User report flagging an inappropriate resource listing for admin review."""

    __tablename__ = "resource_reports"

    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(
        db.Integer,
        db.ForeignKey("resource_listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reporter_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(
        db.Enum(ReportStatus, native_enum=False, length=20),
        nullable=False,
        default=ReportStatus.OPEN,
        index=True,
    )
    reviewed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_note = db.Column(db.String(500), nullable=True)

    listing = db.relationship("ResourceListing", back_populates="reports")
    reporter = db.relationship("User", foreign_keys=[reporter_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "listing_id": self.listing_id,
            "listing_title": self.listing.title if self.listing else None,
            "listing_status": self.listing.status.value if self.listing else None,
            "reporter_id": self.reporter_id,
            "reporter_name": (
                self.reporter.profile.full_name
                if self.reporter and self.reporter.profile
                else None
            ),
            "reason": self.reason,
            "status": self.status.value,
            "resolution_note": self.resolution_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
