"""COET Building-wise Campus Map ORM models: buildings, floors, and SVG-mapped rooms."""

from enum import Enum

from app.extensions import db
from app.models.base import TimestampMixin


class RoomType(str, Enum):
    CLASSROOM = "CLASSROOM"
    LAB = "LAB"
    FACULTY_ROOM = "FACULTY_ROOM"
    SEMINAR_HALL = "SEMINAR_HALL"
    OFFICE = "OFFICE"
    LIBRARY = "LIBRARY"
    COMMON_ROOM = "COMMON_ROOM"
    RESTROOM = "RESTROOM"
    AUDITORIUM = "AUDITORIUM"
    OTHER = "OTHER"


class CampusBuilding(TimestampMixin, db.Model):
    """Physical COET campus building linked to its clickable overview SVG element."""

    __tablename__ = "campus_buildings"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    campus_svg_element_id = db.Column(db.String(80), unique=True, nullable=True)
    accent_color = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    floors = db.relationship(
        "CampusFloor",
        back_populates="building",
        lazy="dynamic",
        order_by="CampusFloor.floor_number.asc()",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "campus_svg_element_id": self.campus_svg_element_id,
            "accent_color": self.accent_color,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CampusFloor(TimestampMixin, db.Model):
    """Individual floor (including basements: -2, -1, 0, 1, 2) mapped to an indoor SVG."""

    __tablename__ = "campus_floors"
    __table_args__ = (
        db.UniqueConstraint(
            "building_id", "floor_number", name="uq_campus_floor_building_number"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(
        db.Integer,
        db.ForeignKey("campus_buildings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    floor_number = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(80), nullable=False)
    svg_filename = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    building = db.relationship("CampusBuilding", back_populates="floors")
    rooms = db.relationship(
        "CampusRoom",
        back_populates="floor",
        lazy="dynamic",
        order_by="CampusRoom.room_number.asc()",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "building_id": self.building_id,
            "floor_number": self.floor_number,
            "label": self.label,
            "svg_filename": self.svg_filename,
            "has_floor_plan": bool(self.svg_filename),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CampusRoom(TimestampMixin, db.Model):
    """Actual COET classroom, lab, library, office, or facility mapped to an indoor SVG element."""

    __tablename__ = "campus_rooms"
    __table_args__ = (
        db.UniqueConstraint(
            "floor_id", "room_number", name="uq_campus_room_floor_number"
        ),
        db.UniqueConstraint(
            "floor_id", "svg_element_id", name="uq_campus_room_floor_svg_element"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    floor_id = db.Column(
        db.Integer,
        db.ForeignKey("campus_floors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    room_number = db.Column(db.String(40), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    room_type = db.Column(
        db.Enum(RoomType, native_enum=False, length=25),
        nullable=False,
        index=True,
    )
    svg_element_id = db.Column(db.String(80), nullable=True)
    capacity = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    floor = db.relationship("CampusFloor", back_populates="rooms")
    department = db.relationship("Department", foreign_keys=[department_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "floor_id": self.floor_id,
            "department_id": self.department_id,
            "department": self.department.to_dict() if self.department else None,
            "room_number": self.room_number,
            "name": self.name,
            "room_type": self.room_type.value,
            "svg_element_id": self.svg_element_id,
            "capacity": self.capacity,
            "description": self.description,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
