"""Campus Service Booking ORM models: catalogue, requests, items, and approval history."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class ServiceCategory(str, Enum):
    VENUE = "VENUE"
    EQUIPMENT = "EQUIPMENT"
    FACILITY = "FACILITY"
    OTHER = "OTHER"


class ServiceRequestStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


DEFAULT_CAMPUS_SERVICES: tuple[tuple[str, ServiceCategory, str], ...] = (
    (
        "Seminar Hall",
        ServiceCategory.VENUE,
        "General campus seminar hall for talks, seminars, and workshops.",
    ),
    (
        "Auditorium",
        ServiceCategory.VENUE,
        "Main campus auditorium for large events and programmes.",
    ),
    (
        "Computer Lab",
        ServiceCategory.FACILITY,
        "Computer laboratory facility for practical sessions and hackathons.",
    ),
    (
        "Projector",
        ServiceCategory.EQUIPMENT,
        "Portable or room multimedia projector unit.",
    ),
    (
        "Microphone",
        ServiceCategory.EQUIPMENT,
        "Wired or wireless microphone for presentations and events.",
    ),
    (
        "Sound System",
        ServiceCategory.EQUIPMENT,
        "Speakers, amplifier, and audio mixer setup.",
    ),
    (
        "EC Seminar Hall",
        ServiceCategory.VENUE,
        "Electronics and Communication department seminar hall.",
    ),
    (
        "CS Seminar Hall",
        ServiceCategory.VENUE,
        "Computer Science department seminar hall.",
    ),
    (
        "ASAP Room",
        ServiceCategory.FACILITY,
        "ASAP training and skill-development room.",
    ),
    (
        "EEE Seminar Hall",
        ServiceCategory.VENUE,
        "Electrical and Electronics Engineering department seminar hall.",
    ),
    (
        "Mini Auditorium",
        ServiceCategory.VENUE,
        "Mid-sized auditorium for department events and briefings.",
    ),
    (
        "Mechanical Seminar Hall",
        ServiceCategory.VENUE,
        "Mechanical Engineering department seminar hall.",
    ),
    (
        "Civil Seminar Hall",
        ServiceCategory.VENUE,
        "Civil Engineering department seminar hall.",
    ),
)


class CampusService(TimestampMixin, db.Model):
    """Administrator-configurable campus facility or equipment catalogue entry."""

    __tablename__ = "campus_services"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    category = db.Column(
        db.Enum(ServiceCategory, native_enum=False, length=20),
        nullable=False,
        default=ServiceCategory.OTHER,
        index=True,
    )
    description = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ServiceRequest(TimestampMixin, db.Model):
    """Formal student campus service booking request routed to the department HOD."""

    __tablename__ = "service_requests"

    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_hod_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    organizing_team = db.Column(db.String(300), nullable=False)
    purpose = db.Column(db.String(300), nullable=False)
    event_description = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    venue = db.Column(db.String(200), nullable=True)
    additional_requirements = db.Column(db.Text, nullable=True)
    letter_filename = db.Column(db.String(255), nullable=False, unique=True)
    letter_original_name = db.Column(db.String(255), nullable=True)
    status = db.Column(
        db.Enum(ServiceRequestStatus, native_enum=False, length=20),
        nullable=False,
        default=ServiceRequestStatus.PENDING,
        index=True,
    )
    decided_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_at = db.Column(db.DateTime(timezone=True), nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    requester = db.relationship("User", foreign_keys=[requester_id])
    department = db.relationship("Department", foreign_keys=[department_id])
    assigned_hod = db.relationship("User", foreign_keys=[assigned_hod_user_id])
    decided_by = db.relationship("User", foreign_keys=[decided_by_user_id])
    items = db.relationship(
        "ServiceRequestItem",
        back_populates="service_request",
        cascade="all, delete-orphan",
    )
    history = db.relationship(
        "ServiceRequestHistory",
        back_populates="service_request",
        cascade="all, delete-orphan",
        order_by="ServiceRequestHistory.created_at.asc()",
    )

    def to_dict(self, include_history: bool = False) -> dict:
        requester_profile = self.requester.profile if self.requester else None
        student_profile = self.requester.student_profile if self.requester else None
        hod_profile = self.assigned_hod.profile if self.assigned_hod else None
        decider_profile = self.decided_by.profile if self.decided_by else None

        data = {
            "id": self.id,
            "requester_id": self.requester_id,
            "requester_name": requester_profile.full_name if requester_profile else None,
            "requester_email": self.requester.email if self.requester else None,
            "requester_student_id": student_profile.student_id if student_profile else None,
            "requester_semester": student_profile.semester if student_profile else None,
            "department": self.department.to_dict() if self.department else None,
            "assigned_hod_user_id": self.assigned_hod_user_id,
            "assigned_hod_name": hod_profile.full_name if hod_profile else None,
            "title": self.title,
            "organizing_team": self.organizing_team,
            "purpose": self.purpose,
            "event_description": self.event_description,
            "event_date": self.event_date.isoformat() if self.event_date else None,
            "start_time": self.start_time.strftime("%H:%M") if self.start_time else None,
            "end_time": self.end_time.strftime("%H:%M") if self.end_time else None,
            "venue": self.venue,
            "additional_requirements": self.additional_requirements,
            "services": [
                {
                    "id": item.service.id,
                    "name": item.service.name,
                    "category": item.service.category.value,
                }
                for item in self.items
                if item.service is not None
            ],
            "letter_url": f"/api/v1/services/files/{self.letter_filename}",
            "letter_original_name": self.letter_original_name or "request-letter.pdf",
            "status": self.status.value,
            "decided_by_user_id": self.decided_by_user_id,
            "decided_by_name": decider_profile.full_name if decider_profile else None,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "rejection_reason": self.rejection_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_history:
            data["history"] = [h.to_dict() for h in self.history]
        return data


class ServiceRequestItem(db.Model):
    """Association row linking a service request to a catalogue entry."""

    __tablename__ = "service_request_items"
    __table_args__ = (
        db.UniqueConstraint("service_request_id", "service_id", name="uq_service_request_item"),
    )

    id = db.Column(db.Integer, primary_key=True)
    service_request_id = db.Column(
        db.Integer,
        db.ForeignKey("service_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_id = db.Column(
        db.Integer,
        db.ForeignKey("campus_services.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    service_request = db.relationship("ServiceRequest", back_populates="items")
    service = db.relationship("CampusService")


class ServiceRequestHistory(db.Model):
    """Immutable audit trail of submissions, approvals, rejections, and cancellations."""

    __tablename__ = "service_request_history"

    id = db.Column(db.Integer, primary_key=True)
    service_request_id = db.Column(
        db.Integer,
        db.ForeignKey("service_requests.id", ondelete="CASCADE"),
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

    service_request = db.relationship("ServiceRequest", back_populates="history")
    actor = db.relationship("User", foreign_keys=[actor_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "service_request_id": self.service_request_id,
            "actor_user_id": self.actor_user_id,
            "actor_name": (
                self.actor.profile.full_name if self.actor and self.actor.profile else "System"
            ),
            "from_status": self.from_status,
            "to_status": self.to_status,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
