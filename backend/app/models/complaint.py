"""Complaint Management ORM models: complaints and status/assignment history."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class ComplaintCategory(str, Enum):
    INFRASTRUCTURE = "INFRASTRUCTURE"
    ELECTRICAL = "ELECTRICAL"
    INTERNET_IT = "INTERNET_IT"
    CLASSROOM_FACILITIES = "CLASSROOM_FACILITIES"
    LABORATORY_FACILITIES = "LABORATORY_FACILITIES"
    CLEANLINESS = "CLEANLINESS"
    SAFETY = "SAFETY"
    OTHER = "OTHER"


class ComplaintStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
    REOPENED = "REOPENED"


class Complaint(TimestampMixin, db.Model):
    """Campus-related complaint submitted by an authenticated student or faculty member."""

    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(
        db.Enum(ComplaintCategory, native_enum=False, length=35),
        nullable=False,
        index=True,
    )
    location_hint = db.Column(db.String(200), nullable=True)
    attachment_filename = db.Column(db.String(255), nullable=True)
    status = db.Column(
        db.Enum(ComplaintStatus, native_enum=False, length=20),
        nullable=False,
        default=ComplaintStatus.SUBMITTED,
        index=True,
    )
    assigned_department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_to_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    staff_response = db.Column(db.Text, nullable=True)
    resolution_remarks = db.Column(db.Text, nullable=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    reporter = db.relationship("User", foreign_keys=[reporter_id])
    assigned_department = db.relationship("Department", foreign_keys=[assigned_department_id])
    assigned_to = db.relationship("User", foreign_keys=[assigned_to_user_id])
    history = db.relationship(
        "ComplaintHistory",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintHistory.created_at.asc()",
    )

    def to_dict(self, include_history: bool = False) -> dict:
        reporter_name = (
            self.reporter.profile.full_name if self.reporter and self.reporter.profile else None
        )
        assignee_name = (
            self.assigned_to.profile.full_name
            if self.assigned_to and self.assigned_to.profile
            else None
        )
        data = {
            "id": self.id,
            "reporter_id": self.reporter_id,
            "reporter_name": reporter_name,
            "reporter_role": self.reporter.role.value if self.reporter else None,
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "location_hint": self.location_hint,
            "attachment_url": (
                f"/api/v1/complaints/files/{self.attachment_filename}"
                if self.attachment_filename
                else None
            ),
            "status": self.status.value,
            "assigned_department": (
                self.assigned_department.to_dict() if self.assigned_department else None
            ),
            "assigned_to_user_id": self.assigned_to_user_id,
            "assigned_to_name": assignee_name,
            "staff_response": self.staff_response,
            "resolution_remarks": self.resolution_remarks,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_history:
            data["history"] = [h.to_dict() for h in self.history]
        return data


class ComplaintHistory(db.Model):
    """Audit trail of status changes, assignments, and responses on a complaint."""

    __tablename__ = "complaint_history"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    from_status = db.Column(db.String(20), nullable=True)
    to_status = db.Column(db.String(20), nullable=False)
    note = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = db.relationship("Complaint", back_populates="history")
    actor = db.relationship("User", foreign_keys=[actor_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "complaint_id": self.complaint_id,
            "actor_user_id": self.actor_user_id,
            "actor_name": (
                self.actor.profile.full_name if self.actor and self.actor.profile else "System"
            ),
            "from_status": self.from_status,
            "to_status": self.to_status,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
