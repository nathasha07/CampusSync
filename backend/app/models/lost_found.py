"""Lost and Found ORM models: reports, claims, and protected participant messages."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class LostFoundType(str, Enum):
    LOST = "LOST"
    FOUND = "FOUND"


class LostFoundCategory(str, Enum):
    ID_CARD = "ID_CARD"
    ELECTRONICS = "ELECTRONICS"
    BOOKS_NOTES = "BOOKS_NOTES"
    BAGS_WALLETS = "BAGS_WALLETS"
    KEYS = "KEYS"
    ACCESSORIES = "ACCESSORIES"
    OTHER = "OTHER"


class LostFoundItemStatus(str, Enum):
    OPEN = "OPEN"
    CLAIM_PENDING = "CLAIM_PENDING"
    RESOLVED = "RESOLVED"
    DISPUTED = "DISPUTED"
    REMOVED = "REMOVED"


class ClaimStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    RESOLVED = "RESOLVED"
    DISPUTED = "DISPUTED"
    CANCELLED = "CANCELLED"


class LostFoundItem(TimestampMixin, db.Model):
    """A lost or found item report submitted by an authenticated campus user."""

    __tablename__ = "lost_found_items"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_type = db.Column(
        db.Enum(LostFoundType, native_enum=False, length=10),
        nullable=False,
        index=True,
    )
    item_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(
        db.Enum(LostFoundCategory, native_enum=False, length=25),
        nullable=False,
        index=True,
    )
    incident_date = db.Column(db.Date, nullable=False, index=True)
    location_hint = db.Column(db.String(200), nullable=False)
    verification_prompt = db.Column(db.String(300), nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    status = db.Column(
        db.Enum(LostFoundItemStatus, native_enum=False, length=20),
        nullable=False,
        default=LostFoundItemStatus.OPEN,
        index=True,
    )
    moderation_note = db.Column(db.String(500), nullable=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    reporter = db.relationship("User", foreign_keys=[reporter_id])
    claims = db.relationship(
        "LostFoundClaim",
        back_populates="item",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        reporter_name = (
            self.reporter.profile.full_name if self.reporter and self.reporter.profile else None
        )
        reporter_dept = None
        if self.reporter:
            if self.reporter.student_profile and self.reporter.student_profile.department:
                reporter_dept = self.reporter.student_profile.department.code
            elif self.reporter.faculty_profile and self.reporter.faculty_profile.department:
                reporter_dept = self.reporter.faculty_profile.department.code

        # Do NOT expose email, phone, or institutional ID publicly.
        return {
            "id": self.id,
            "reporter_id": self.reporter_id,
            "reporter_name": reporter_name,
            "reporter_department": reporter_dept,
            "report_type": self.report_type.value,
            "item_name": self.item_name,
            "description": self.description,
            "category": self.category.value,
            "incident_date": self.incident_date.isoformat() if self.incident_date else None,
            "location_hint": self.location_hint,
            "verification_prompt": self.verification_prompt,
            "image_url": (
                f"/api/v1/lost-found/images/{self.image_filename}"
                if self.image_filename
                else None
            ),
            "status": self.status.value,
            "moderation_note": self.moderation_note,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class LostFoundClaim(TimestampMixin, db.Model):
    """Ownership or finder claim against a LostFoundItem."""

    __tablename__ = "lost_found_claims"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(
        db.Integer,
        db.ForeignKey("lost_found_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    claimant_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    verification_answer = db.Column(db.Text, nullable=False)
    status = db.Column(
        db.Enum(ClaimStatus, native_enum=False, length=20),
        nullable=False,
        default=ClaimStatus.PENDING,
        index=True,
    )
    decision_note = db.Column(db.String(500), nullable=True)
    is_suspicious = db.Column(db.Boolean, default=False, nullable=False, index=True)
    suspicious_reason = db.Column(db.String(500), nullable=True)
    decided_at = db.Column(db.DateTime(timezone=True), nullable=True)

    item = db.relationship("LostFoundItem", back_populates="claims")
    claimant = db.relationship("User", foreign_keys=[claimant_id])
    messages = db.relationship(
        "LostFoundMessage",
        back_populates="claim",
        cascade="all, delete-orphan",
        order_by="LostFoundMessage.created_at.asc()",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "item_id": self.item_id,
            "item_name": self.item.item_name if self.item else None,
            "item_type": self.item.report_type.value if self.item else None,
            "item_status": self.item.status.value if self.item else None,
            "claimant_id": self.claimant_id,
            "claimant_name": (
                self.claimant.profile.full_name
                if self.claimant and self.claimant.profile
                else None
            ),
            "verification_answer": self.verification_answer,
            "status": self.status.value,
            "decision_note": self.decision_note,
            "is_suspicious": self.is_suspicious,
            "suspicious_reason": self.suspicious_reason,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class LostFoundMessage(db.Model):
    """Protected in-app communication between item reporter and claimant."""

    __tablename__ = "lost_found_messages"

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("lost_found_claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    claim = db.relationship("LostFoundClaim", back_populates="messages")
    sender = db.relationship("User", foreign_keys=[sender_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "claim_id": self.claim_id,
            "sender_id": self.sender_id,
            "sender_name": (
                self.sender.profile.full_name
                if self.sender and self.sender.profile
                else "Campus User"
            ),
            "body": self.body,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
