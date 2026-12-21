"""Department model representing academic departments in the institution."""

from app.extensions import db
from app.models.base import TimestampMixin


class Department(TimestampMixin, db.Model):
    """Academic department lookup and ownership boundary."""

    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    students = db.relationship("StudentProfile", back_populates="department", lazy="dynamic")
    faculty_members = db.relationship(
        "FacultyProfile", back_populates="department", lazy="dynamic"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "is_active": self.is_active,
        }
