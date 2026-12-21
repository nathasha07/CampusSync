"""User account, role, profile, student, and faculty ORM models."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin


class SystemRole(str, Enum):
    """Strict system-wide authorization roles."""

    STUDENT = "STUDENT"
    FACULTY = "FACULTY"
    ADMINISTRATOR = "ADMINISTRATOR"


class FacultyDesignation(str, Enum):
    """Faculty-specific designations. HOD is NOT a system administrator role."""

    LECTURER = "LECTURER"
    HOD = "HOD"


class User(TimestampMixin, db.Model):
    """Core authenticated account record."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum(SystemRole, native_enum=False, length=20),
        nullable=False,
        index=True,
    )
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    must_change_password = db.Column(db.Boolean, default=True, nullable=False)
    password_changed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    # Incremented on password change or forced revocation to invalidate older JWTs.
    token_version = db.Column(db.Integer, default=1, nullable=False)

    profile = db.relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    student_profile = db.relationship(
        "StudentProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    faculty_profile = db.relationship(
        "FacultyProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def designation(self) -> str | None:
        if self.role == SystemRole.FACULTY and self.faculty_profile is not None:
            return self.faculty_profile.designation.value
        return None

    def to_dict(self) -> dict:
        """Serialize safe account metadata without secrets."""
        department = None
        if self.student_profile and self.student_profile.department:
            department = self.student_profile.department.to_dict()
        elif self.faculty_profile and self.faculty_profile.department:
            department = self.faculty_profile.department.to_dict()

        return {
            "id": self.id,
            "email": self.email,
            "role": self.role.value,
            "designation": self.designation,
            "is_active": self.is_active,
            "must_change_password": self.must_change_password,
            "full_name": self.profile.full_name if self.profile else None,
            "phone": self.profile.phone if self.profile else None,
            "department": department,
            "student_id": self.student_profile.student_id if self.student_profile else None,
            "semester": self.student_profile.semester if self.student_profile else None,
            "academic_year": (
                self.student_profile.academic_year if self.student_profile else None
            ),
            "admission_year": (
                self.student_profile.admission_year if self.student_profile else None
            ),
            "gender": self.student_profile.gender if self.student_profile else None,
            "faculty_id": self.faculty_profile.faculty_id if self.faculty_profile else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class UserProfile(TimestampMixin, db.Model):
    """Shared personal profile attributes for any user role."""

    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    avatar_url = db.Column(db.String(500), nullable=True)
    bio = db.Column(db.Text, nullable=True)

    user = db.relationship("User", back_populates="profile")


class StudentProfile(TimestampMixin, db.Model):
    """Academic metadata specific to STUDENT accounts."""

    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    student_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    semester = db.Column(db.Integer, nullable=True)
    academic_year = db.Column(db.Integer, nullable=True)
    admission_year = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=True)

    user = db.relationship("User", back_populates="student_profile")
    department = db.relationship("Department", back_populates="students")


class FacultyProfile(TimestampMixin, db.Model):
    """Academic metadata specific to FACULTY accounts (LECTURER or HOD)."""

    __tablename__ = "faculty_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    faculty_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    designation = db.Column(
        db.Enum(FacultyDesignation, native_enum=False, length=20),
        nullable=False,
        default=FacultyDesignation.LECTURER,
        index=True,
    )

    user = db.relationship("User", back_populates="faculty_profile")
    department = db.relationship("Department", back_populates="faculty_members")
