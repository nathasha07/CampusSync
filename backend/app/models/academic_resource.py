"""Academic Resources ORM models: shared study materials and moderation reports."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.resource import ReportStatus


class AcademicResourceType(str, Enum):
    NOTES = "NOTES"
    QUESTION_PAPER = "QUESTION_PAPER"
    LAB_MANUAL = "LAB_MANUAL"
    PRESENTATION = "PRESENTATION"
    ASSIGNMENT = "ASSIGNMENT"
    STUDY_MATERIAL = "STUDY_MATERIAL"


class AcademicResourceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    REMOVED = "REMOVED"


class AcademicResource(TimestampMixin, db.Model):
    """Subject-organized academic material uploaded by students, faculty, or admins."""

    __tablename__ = "academic_resources"

    id = db.Column(db.Integer, primary_key=True)
    uploader_id = db.Column(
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
    semester = db.Column(db.Integer, nullable=False, index=True)
    subject_code = db.Column(db.String(30), nullable=True, index=True)
    subject_name = db.Column(db.String(150), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    resource_type = db.Column(
        db.Enum(AcademicResourceType, native_enum=False, length=25),
        nullable=False,
        index=True,
    )
    file_filename = db.Column(db.String(255), nullable=False, unique=True)
    original_filename = db.Column(db.String(255), nullable=False)
    file_extension = db.Column(db.String(15), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    mime_type = db.Column(db.String(120), nullable=False)
    download_count = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(
        db.Enum(AcademicResourceStatus, native_enum=False, length=20),
        nullable=False,
        default=AcademicResourceStatus.ACTIVE,
        index=True,
    )
    is_verified = db.Column(db.Boolean, default=False, nullable=False, index=True)
    verified_by_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            name="fk_academic_resources_verified_by_id_users",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    verification_note = db.Column(db.String(500), nullable=True)
    moderation_note = db.Column(db.String(500), nullable=True)
    moderated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    moderated_at = db.Column(db.DateTime(timezone=True), nullable=True)

    uploader = db.relationship("User", foreign_keys=[uploader_id])
    department = db.relationship("Department", foreign_keys=[department_id])
    verified_by = db.relationship("User", foreign_keys=[verified_by_id])
    moderated_by = db.relationship("User", foreign_keys=[moderated_by_id])
    reports = db.relationship(
        "AcademicResourceReport",
        back_populates="resource",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        uploader_name = (
            self.uploader.profile.full_name
            if self.uploader and self.uploader.profile
            else "Campus User"
        )
        uploader_dept = None
        if self.uploader:
            if self.uploader.student_profile and self.uploader.student_profile.department:
                uploader_dept = self.uploader.student_profile.department.code
            elif self.uploader.faculty_profile and self.uploader.faculty_profile.department:
                uploader_dept = self.uploader.faculty_profile.department.code

        # Privacy rule: never expose uploader email or phone in resource listings.
        return {
            "id": self.id,
            "uploader_id": self.uploader_id,
            "uploader_name": uploader_name,
            "uploader_role": self.uploader.role.value if self.uploader else None,
            "uploader_designation": self.uploader.designation if self.uploader else None,
            "uploader_department": uploader_dept,
            "department": self.department.to_dict() if self.department else None,
            "semester": self.semester,
            "subject_code": self.subject_code,
            "subject_name": self.subject_name,
            "title": self.title,
            "description": self.description,
            "resource_type": self.resource_type.value,
            "original_filename": self.original_filename,
            "file_extension": self.file_extension,
            "file_size_bytes": self.file_size_bytes,
            "mime_type": self.mime_type,
            "download_url": f"/api/v1/academic-resources/{self.id}/download",
            "can_preview_pdf": self.file_extension == ".pdf",
            "download_count": self.download_count,
            "status": self.status.value,
            "is_verified": self.is_verified,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "verification_note": self.verification_note,
            "moderation_note": self.moderation_note,
            "moderated_at": self.moderated_at.isoformat() if self.moderated_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class AcademicResourceReport(TimestampMixin, db.Model):
    """User report flagging an inappropriate academic resource for admin moderation."""

    __tablename__ = "academic_resource_reports"

    id = db.Column(db.Integer, primary_key=True)
    academic_resource_id = db.Column(
        db.Integer,
        db.ForeignKey("academic_resources.id", ondelete="CASCADE"),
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
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    resource = db.relationship("AcademicResource", back_populates="reports")
    reporter = db.relationship("User", foreign_keys=[reporter_id])
    reviewed_by = db.relationship("User", foreign_keys=[reviewed_by_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "academic_resource_id": self.academic_resource_id,
            "resource_title": self.resource.title if self.resource else None,
            "resource_status": self.resource.status.value if self.resource else None,
            "resource_subject": self.resource.subject_name if self.resource else None,
            "reporter_id": self.reporter_id,
            "reporter_name": (
                self.reporter.profile.full_name
                if self.reporter and self.reporter.profile
                else "Campus User"
            ),
            "reason": self.reason,
            "status": self.status.value,
            "resolution_note": self.resolution_note,
            "reviewed_by_name": (
                self.reviewed_by.profile.full_name
                if self.reviewed_by and self.reviewed_by.profile
                else None
            ),
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
