"""Unified Campus Bulletin ORM models: bulletins, notice_details, event_details, and reads."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class BulletinType(str, Enum):
    NOTICE = "NOTICE"
    EVENT = "EVENT"


class BulletinStatus(str, Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    EXPIRED = "EXPIRED"
    ARCHIVED = "ARCHIVED"
    CANCELLED = "CANCELLED"


class NoticePriority(str, Enum):
    NORMAL = "NORMAL"
    IMPORTANT = "IMPORTANT"
    URGENT = "URGENT"


class Bulletin(TimestampMixin, db.Model):
    """Shared Campus Bulletin entity containing both NOTICE and EVENT content types."""

    __tablename__ = "bulletins"

    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(
        db.Enum(BulletinType, native_enum=False, length=15),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), nullable=False, index=True)
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # ALL (entire college), STUDENTS, FACULTY, or DEPARTMENT (notice targeting)
    target_audience = db.Column(db.String(30), nullable=False, default="ALL", index=True)
    published_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    status = db.Column(
        db.Enum(BulletinStatus, native_enum=False, length=20),
        nullable=False,
        default=BulletinStatus.PUBLISHED,
        index=True,
    )
    moderation_note = db.Column(db.String(500), nullable=True)

    author = db.relationship("User", foreign_keys=[author_id])
    department = db.relationship("Department", foreign_keys=[department_id])
    notice_detail = db.relationship(
        "NoticeDetail",
        back_populates="bulletin",
        uselist=False,
        cascade="all, delete-orphan",
    )
    event_detail = db.relationship(
        "EventDetail",
        back_populates="bulletin",
        uselist=False,
        cascade="all, delete-orphan",
    )
    reads = db.relationship(
        "BulletinRead",
        back_populates="bulletin",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self, is_read: bool = False) -> dict:
        author_name = (
            self.author.profile.full_name if self.author and self.author.profile else None
        )
        data = {
            "id": self.id,
            "content_type": self.content_type.value,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "author_id": self.author_id,
            "author_name": author_name,
            "author_role": self.author.role.value if self.author else None,
            "department": self.department.to_dict() if self.department else None,
            "target_audience": self.target_audience,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "status": self.status.value,
            "moderation_note": self.moderation_note,
            "is_read": is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if self.content_type == BulletinType.NOTICE and self.notice_detail:
            data["notice"] = self.notice_detail.to_dict()
        elif self.content_type == BulletinType.EVENT and self.event_detail:
            data["event"] = self.event_detail.to_dict()
        return data


class NoticeDetail(db.Model):
    """Notice-specific attributes attached one-to-one to a Bulletin."""

    __tablename__ = "notice_details"

    id = db.Column(db.Integer, primary_key=True)
    bulletin_id = db.Column(
        db.Integer,
        db.ForeignKey("bulletins.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    priority = db.Column(
        db.Enum(NoticePriority, native_enum=False, length=20),
        nullable=False,
        default=NoticePriority.NORMAL,
        index=True,
    )
    is_pinned = db.Column(db.Boolean, default=False, nullable=False, index=True)
    attachment_filename = db.Column(db.String(255), nullable=True)

    bulletin = db.relationship("Bulletin", back_populates="notice_detail")

    def to_dict(self) -> dict:
        return {
            "priority": self.priority.value,
            "is_pinned": self.is_pinned,
            "attachment_url": (
                f"/api/v1/bulletins/files/{self.attachment_filename}"
                if self.attachment_filename
                else None
            ),
        }


class EventDetail(db.Model):
    """Event-specific attributes attached one-to-one to a Bulletin (Google Forms registration only)."""

    __tablename__ = "event_details"

    id = db.Column(db.Integer, primary_key=True)
    bulletin_id = db.Column(
        db.Integer,
        db.ForeignKey("bulletins.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    organizer = db.Column(db.String(150), nullable=False)
    venue = db.Column(db.String(200), nullable=False)
    start_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    end_at = db.Column(db.DateTime(timezone=True), nullable=False)
    registration_url = db.Column(db.String(500), nullable=True)
    registration_deadline = db.Column(db.DateTime(timezone=True), nullable=True)
    poster_filename = db.Column(db.String(255), nullable=True)

    bulletin = db.relationship("Bulletin", back_populates="event_detail")

    def to_dict(self) -> dict:
        return {
            "organizer": self.organizer,
            "venue": self.venue,
            "start_at": self.start_at.isoformat() if self.start_at else None,
            "end_at": self.end_at.isoformat() if self.end_at else None,
            "registration_url": self.registration_url,
            "registration_deadline": (
                self.registration_deadline.isoformat() if self.registration_deadline else None
            ),
            "poster_url": (
                f"/api/v1/bulletins/files/{self.poster_filename}"
                if self.poster_filename
                else None
            ),
        }


class BulletinRead(db.Model):
    """Tracks which authenticated users have read each bulletin post."""

    __tablename__ = "bulletin_reads"
    __table_args__ = (
        db.UniqueConstraint("bulletin_id", "user_id", name="uq_bulletin_user_read"),
    )

    id = db.Column(db.Integer, primary_key=True)
    bulletin_id = db.Column(
        db.Integer,
        db.ForeignKey("bulletins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    read_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    bulletin = db.relationship("Bulletin", back_populates="reads")
