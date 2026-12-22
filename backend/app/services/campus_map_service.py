"""COET Campus Map business logic: overview SVG, buildings, floors, rooms, and search."""

import os
import re
import uuid

from flask import current_app
from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.campus_map import CampusBuilding, CampusFloor, CampusRoom, RoomType
from app.models.department import Department
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import (
    delete_uploaded_file,
    extract_svg_element_ids,
    save_sanitized_svg,
)

CAMPUS_MAP_SUBFOLDER = "campus_map"
FLOOR_PLAN_SUBFOLDER = "floor_plans"
OVERVIEW_SVG_FILENAME = "campus_overview.svg"
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _parse_room_type(raw: str) -> RoomType:
    try:
        return RoomType((raw or "").strip().upper())
    except ValueError as exc:
        allowed = ", ".join(t.value for t in RoomType)
        raise APIError(
            f"Invalid room_type. Allowed values: {allowed}.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_optional_int(raw, field_name: str, min_val: int | None = None) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        val = int(raw)
    except (ValueError, TypeError) as exc:
        raise APIError(
            f"{field_name} must be an integer.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc
    if min_val is not None and val < min_val:
        raise APIError(
            f"{field_name} must be at least {min_val}.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return val


def _validate_accent_color(raw) -> str | None:
    val = (raw or "").strip()
    if not val:
        return None
    if not HEX_COLOR_RE.match(val):
        raise APIError(
            "accent_color must be a 6-digit hex color like #4f46e5.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return val.lower()


def _validate_department(dept_raw) -> int | None:
    if dept_raw is None or dept_raw == "":
        return None
    dept_id = _parse_optional_int(dept_raw, "department_id", min_val=1)
    dept = db.session.get(Department, dept_id)
    if dept is None:
        raise APIError(
            "Selected department does not exist.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return dept.id


def _floor_svg_path(floor: CampusFloor) -> str | None:
    if not floor.svg_filename:
        return None
    safe_name = os.path.basename(floor.svg_filename)
    return os.path.join(current_app.config["UPLOAD_FOLDER"], FLOOR_PLAN_SUBFOLDER, safe_name)


def _serialize_floor(floor: CampusFloor, include_inactive_rooms: bool = False) -> dict:
    data = floor.to_dict()
    data["svg_url"] = f"/api/v1/campus-map/floors/{floor.id}/svg" if floor.svg_filename else None
    room_query = floor.rooms
    if not include_inactive_rooms:
        room_query = room_query.filter(CampusRoom.is_active.is_(True))
    data["room_count"] = room_query.count()
    return data


def _serialize_room_with_context(room: CampusRoom) -> dict:
    data = room.to_dict()
    floor = room.floor
    building = floor.building if floor else None
    data["floor"] = (
        {
            "id": floor.id,
            "floor_number": floor.floor_number,
            "label": floor.label,
            "has_floor_plan": bool(floor.svg_filename),
            "is_active": floor.is_active,
        }
        if floor
        else None
    )
    data["building"] = (
        {
            "id": building.id,
            "code": building.code,
            "name": building.name,
            "campus_svg_element_id": building.campus_svg_element_id,
            "accent_color": building.accent_color,
            "is_active": building.is_active,
        }
        if building
        else None
    )
    return data


def get_overview_summary(include_inactive: bool = False) -> dict:
    """Return overview SVG availability and building summaries for the campus map."""
    overview_path = os.path.join(
        current_app.config["UPLOAD_FOLDER"], CAMPUS_MAP_SUBFOLDER, OVERVIEW_SVG_FILENAME
    )
    has_overview_svg = os.path.isfile(overview_path)
    return {
        "has_overview_svg": has_overview_svg,
        "overview_svg_url": "/api/v1/campus-map/overview/svg" if has_overview_svg else None,
        "buildings": list_buildings(include_inactive=include_inactive),
    }


def upload_overview_svg(file_storage: FileStorage | None, actor_user_id: int) -> dict:
    """Validate, sanitize, and atomically save the campus overview SVG (Administrator only)."""
    if file_storage is None or not file_storage.filename:
        raise APIError(
            "An SVG overview map file is required.",
            status_code=400,
            code="FILE_REQUIRED",
        )
    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], CAMPUS_MAP_SUBFOLDER)
    target_path = os.path.join(target_dir, OVERVIEW_SVG_FILENAME)
    tmp_filename = f".tmp_{uuid.uuid4().hex}.svg"

    stored_tmp_name = save_sanitized_svg(
        file_storage,
        CAMPUS_MAP_SUBFOLDER,
        fixed_filename=tmp_filename,
    )
    tmp_path = os.path.join(target_dir, stored_tmp_name)

    audit_entry = None
    try:
        audit_entry = record_audit_log(
            action="OVERVIEW_SVG_UPLOADED",
            actor_user_id=actor_user_id,
            entity_type="campus_overview",
            entity_id=OVERVIEW_SVG_FILENAME,
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        delete_uploaded_file(CAMPUS_MAP_SUBFOLDER, stored_tmp_name)
        raise

    try:
        os.replace(tmp_path, target_path)
    except OSError as exc:
        delete_uploaded_file(CAMPUS_MAP_SUBFOLDER, stored_tmp_name)
        if audit_entry is not None:
            try:
                db.session.delete(audit_entry)
                db.session.commit()
            except Exception:
                db.session.rollback()
        raise APIError(
            "Failed to finalize campus overview SVG replacement.",
            status_code=500,
            code="SVG_REPLACE_FAILED",
        ) from exc

    return {
        "has_overview_svg": True,
        "overview_svg_url": "/api/v1/campus-map/overview/svg",
    }


def get_overview_svg_file() -> tuple[str, str]:
    """Locate the stored sanitized campus overview SVG file."""
    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], CAMPUS_MAP_SUBFOLDER)
    full_path = os.path.join(file_dir, OVERVIEW_SVG_FILENAME)
    if not os.path.isfile(full_path):
        raise APIError(
            "Campus overview SVG has not been uploaded yet.",
            status_code=404,
            code="NOT_FOUND",
        )
    return file_dir, OVERVIEW_SVG_FILENAME


def list_buildings(include_inactive: bool = False) -> list[dict]:
    query = CampusBuilding.query
    if not include_inactive:
        query = query.filter(CampusBuilding.is_active.is_(True))
    buildings = query.order_by(CampusBuilding.name.asc()).all()
    result = []
    for b in buildings:
        item = b.to_dict()
        floors_q = b.floors
        if not include_inactive:
            floors_q = floors_q.filter(CampusFloor.is_active.is_(True))
        item["floor_count"] = floors_q.count()
        room_count = (
            db.session.query(func.count(CampusRoom.id))
            .join(CampusFloor, CampusRoom.floor_id == CampusFloor.id)
            .filter(CampusFloor.building_id == b.id)
        )
        if not include_inactive:
            room_count = room_count.filter(
                CampusFloor.is_active.is_(True), CampusRoom.is_active.is_(True)
            )
        item["room_count"] = room_count.scalar() or 0
        result.append(item)
    return result


def create_building(data: dict, actor_user_id: int) -> CampusBuilding:
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip() or None
    campus_svg_element_id = (data.get("campus_svg_element_id") or "").strip()[:80] or None
    accent_color = _validate_accent_color(data.get("accent_color"))

    if not code or not name:
        raise APIError(
            "Both building code and name are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(code) > 20:
        raise APIError(
            "Building code must be 20 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    if len(name) > 150:
        raise APIError(
            "Building name must be 150 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    existing = CampusBuilding.query.filter(
        or_(
            func.lower(CampusBuilding.code) == code.lower(),
            func.lower(CampusBuilding.name) == name.lower(),
        )
    ).first()
    if existing is not None:
        raise APIError(
            f"Building code '{code}' or name '{name}' already exists.",
            status_code=409,
            code="DUPLICATE_BUILDING",
        )
    if campus_svg_element_id and CampusBuilding.query.filter_by(
        campus_svg_element_id=campus_svg_element_id
    ).first():
        raise APIError(
            f"Overview SVG element '{campus_svg_element_id}' is already linked to another building.",
            status_code=409,
            code="DUPLICATE_SVG_MAPPING",
        )

    building = CampusBuilding(
        code=code,
        name=name,
        description=description,
        campus_svg_element_id=campus_svg_element_id,
        accent_color=accent_color,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(building)
    db.session.flush()
    record_audit_log(
        action="BUILDING_CREATED",
        actor_user_id=actor_user_id,
        entity_type="campus_building",
        entity_id=building.id,
        details={"code": building.code, "name": building.name},
    )
    db.session.commit()
    return building


def update_building(building_id: int, data: dict, actor_user_id: int) -> CampusBuilding:
    building = db.session.get(CampusBuilding, building_id)
    if building is None:
        raise APIError("Building not found.", status_code=404, code="NOT_FOUND")

    if "code" in data:
        new_code = (data.get("code") or "").strip().upper()
        if not new_code or len(new_code) > 20:
            raise APIError(
                "Building code must be between 1 and 20 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        dup = CampusBuilding.query.filter(
            func.lower(CampusBuilding.code) == new_code.lower(),
            CampusBuilding.id != building.id,
        ).first()
        if dup is not None:
            raise APIError(
                f"Building code '{new_code}' is already in use.",
                status_code=409,
                code="DUPLICATE_BUILDING",
            )
        building.code = new_code

    if "name" in data:
        new_name = (data.get("name") or "").strip()
        if not new_name or len(new_name) > 150:
            raise APIError(
                "Building name must be between 1 and 150 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        dup = CampusBuilding.query.filter(
            func.lower(CampusBuilding.name) == new_name.lower(),
            CampusBuilding.id != building.id,
        ).first()
        if dup is not None:
            raise APIError(
                f"Building name '{new_name}' is already in use.",
                status_code=409,
                code="DUPLICATE_BUILDING",
            )
        building.name = new_name

    if "campus_svg_element_id" in data:
        new_svg_id = (data.get("campus_svg_element_id") or "").strip()[:80] or None
        if new_svg_id:
            dup = CampusBuilding.query.filter(
                CampusBuilding.campus_svg_element_id == new_svg_id,
                CampusBuilding.id != building.id,
            ).first()
            if dup is not None:
                raise APIError(
                    f"Overview SVG element '{new_svg_id}' is already linked to another building.",
                    status_code=409,
                    code="DUPLICATE_SVG_MAPPING",
                )
        building.campus_svg_element_id = new_svg_id

    if "accent_color" in data:
        building.accent_color = _validate_accent_color(data.get("accent_color"))
    if "description" in data:
        building.description = (data.get("description") or "").strip() or None
    if "is_active" in data:
        building.is_active = bool(data.get("is_active"))

    record_audit_log(
        action="BUILDING_UPDATED",
        actor_user_id=actor_user_id,
        entity_type="campus_building",
        entity_id=building.id,
        details={"updated_keys": sorted(data.keys())},
    )
    db.session.commit()
    return building


def list_floors_for_building(building_id: int, include_inactive: bool = False) -> list[dict]:
    building = db.session.get(CampusBuilding, building_id)
    if building is None or (not include_inactive and not building.is_active):
        raise APIError("Building not found.", status_code=404, code="NOT_FOUND")
    query = CampusFloor.query.filter_by(building_id=building.id)
    if not include_inactive:
        query = query.filter(CampusFloor.is_active.is_(True))
    floors = query.order_by(CampusFloor.floor_number.asc()).all()
    return [_serialize_floor(f, include_inactive_rooms=include_inactive) for f in floors]


def create_floor(building_id: int, data: dict, actor_user_id: int) -> CampusFloor:
    building = db.session.get(CampusBuilding, building_id)
    if building is None:
        raise APIError("Building not found.", status_code=404, code="NOT_FOUND")

    floor_number = _parse_optional_int(data.get("floor_number"), "floor_number")
    label = (data.get("label") or "").strip()
    if floor_number is None or not label:
        raise APIError(
            "Both floor_number and label are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(label) > 80:
        raise APIError(
            "Floor label must be 80 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    existing = CampusFloor.query.filter_by(
        building_id=building.id, floor_number=floor_number
    ).first()
    if existing is not None:
        raise APIError(
            f"Floor number {floor_number} already exists in building '{building.code}'.",
            status_code=409,
            code="DUPLICATE_FLOOR",
        )

    floor = CampusFloor(
        building_id=building.id,
        floor_number=floor_number,
        label=label,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(floor)
    db.session.flush()
    record_audit_log(
        action="FLOOR_CREATED",
        actor_user_id=actor_user_id,
        entity_type="campus_floor",
        entity_id=floor.id,
        details={"building_id": building.id, "floor_number": floor_number, "label": label},
    )
    db.session.commit()
    return floor


def update_floor(floor_id: int, data: dict, actor_user_id: int) -> CampusFloor:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None:
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")

    if "floor_number" in data:
        new_num = _parse_optional_int(data.get("floor_number"), "floor_number")
        if new_num is None:
            raise APIError(
                "floor_number cannot be empty.", status_code=422, code="VALIDATION_ERROR"
            )
        dup = CampusFloor.query.filter(
            CampusFloor.building_id == floor.building_id,
            CampusFloor.floor_number == new_num,
            CampusFloor.id != floor.id,
        ).first()
        if dup is not None:
            raise APIError(
                f"Floor number {new_num} already exists in this building.",
                status_code=409,
                code="DUPLICATE_FLOOR",
            )
        floor.floor_number = new_num

    if "label" in data:
        new_label = (data.get("label") or "").strip()
        if not new_label or len(new_label) > 80:
            raise APIError(
                "Floor label must be between 1 and 80 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        floor.label = new_label
    if "is_active" in data:
        floor.is_active = bool(data.get("is_active"))

    record_audit_log(
        action="FLOOR_UPDATED",
        actor_user_id=actor_user_id,
        entity_type="campus_floor",
        entity_id=floor.id,
        details={"updated_keys": sorted(data.keys())},
    )
    db.session.commit()
    return floor


def get_floor_detail(floor_id: int, is_admin: bool = False) -> dict:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None or (not is_admin and (not floor.is_active or not floor.building.is_active)):
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")
    data = _serialize_floor(floor, include_inactive_rooms=is_admin)
    data["building"] = floor.building.to_dict()
    rooms_q = floor.rooms
    if not is_admin:
        rooms_q = rooms_q.filter(CampusRoom.is_active.is_(True))
    data["rooms"] = [r.to_dict() for r in rooms_q.all()]
    return data


def upload_floor_plan_svg(
    floor_id: int,
    file_storage: FileStorage | None,
    actor_user_id: int,
) -> CampusFloor:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None:
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")
    if file_storage is None or not file_storage.filename:
        raise APIError(
            "An SVG floor plan file is required.",
            status_code=400,
            code="FILE_REQUIRED",
        )

    old_filename = floor.svg_filename
    new_filename = save_sanitized_svg(file_storage, FLOOR_PLAN_SUBFOLDER)
    try:
        floor.svg_filename = new_filename
        record_audit_log(
            action="FLOOR_PLAN_UPLOADED",
            actor_user_id=actor_user_id,
            entity_type="campus_floor",
            entity_id=floor.id,
            details={"svg_filename": new_filename},
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        delete_uploaded_file(FLOOR_PLAN_SUBFOLDER, new_filename)
        raise

    if old_filename and old_filename != new_filename:
        delete_uploaded_file(FLOOR_PLAN_SUBFOLDER, old_filename)
    return floor


def get_floor_svg_file(floor_id: int, is_admin: bool = False) -> tuple[str, str]:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None or (not is_admin and (not floor.is_active or not floor.building.is_active)):
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")
    if not floor.svg_filename:
        raise APIError(
            "No floor plan SVG uploaded for this floor.", status_code=404, code="NOT_FOUND"
        )
    safe_name = os.path.basename(floor.svg_filename)
    file_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], FLOOR_PLAN_SUBFOLDER)
    if not os.path.isfile(os.path.join(file_dir, safe_name)):
        raise APIError("Floor plan SVG file is missing.", status_code=404, code="NOT_FOUND")
    return file_dir, safe_name


def get_floor_svg_elements(floor_id: int) -> list[dict]:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None:
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")
    svg_path = _floor_svg_path(floor)
    if svg_path is None:
        raise APIError(
            "No floor plan SVG uploaded for this floor.", status_code=404, code="NOT_FOUND"
        )

    elements = extract_svg_element_ids(svg_path)
    mapped = {
        r.svg_element_id: {"room_id": r.id, "room_number": r.room_number, "name": r.name}
        for r in floor.rooms.filter(CampusRoom.svg_element_id.isnot(None)).all()
    }
    return [{**elem, "mapped_room": mapped.get(elem["id"])} for elem in elements]


def create_room(floor_id: int, data: dict, actor_user_id: int) -> CampusRoom:
    floor = db.session.get(CampusFloor, floor_id)
    if floor is None:
        raise APIError("Floor not found.", status_code=404, code="NOT_FOUND")

    room_number = (data.get("room_number") or "").strip()
    name = (data.get("name") or "").strip()
    if not room_number or not name:
        raise APIError(
            "room_number and name are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(room_number) > 40 or len(name) > 150:
        raise APIError(
            "room_number (max 40) or name (max 150) exceeds allowed length.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    room_type = _parse_room_type(data.get("room_type", ""))
    dept_id = _validate_department(data.get("department_id"))
    capacity = _parse_optional_int(data.get("capacity"), "capacity", min_val=0)
    svg_element_id = (data.get("svg_element_id") or "").strip()[:80] or None
    description = (data.get("description") or "").strip() or None

    if CampusRoom.query.filter(
        CampusRoom.floor_id == floor.id,
        func.lower(CampusRoom.room_number) == room_number.lower(),
    ).first():
        raise APIError(
            f"Room number '{room_number}' already exists on this floor.",
            status_code=409,
            code="DUPLICATE_ROOM",
        )
    if svg_element_id and CampusRoom.query.filter_by(
        floor_id=floor.id, svg_element_id=svg_element_id
    ).first():
        raise APIError(
            f"SVG element '{svg_element_id}' is already mapped to another room on this floor.",
            status_code=409,
            code="DUPLICATE_SVG_MAPPING",
        )

    room = CampusRoom(
        floor_id=floor.id,
        department_id=dept_id,
        room_number=room_number,
        name=name,
        room_type=room_type,
        svg_element_id=svg_element_id,
        capacity=capacity,
        description=description,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(room)
    db.session.flush()
    record_audit_log(
        action="ROOM_CREATED",
        actor_user_id=actor_user_id,
        entity_type="campus_room",
        entity_id=room.id,
        details={
            "floor_id": floor.id,
            "room_number": room_number,
            "svg_element_id": svg_element_id,
        },
    )
    db.session.commit()
    return room


def update_room(room_id: int, data: dict, actor_user_id: int) -> CampusRoom:
    room = db.session.get(CampusRoom, room_id)
    if room is None:
        raise APIError("Room not found.", status_code=404, code="NOT_FOUND")

    if "room_number" in data:
        new_num = (data.get("room_number") or "").strip()
        if not new_num or len(new_num) > 40:
            raise APIError(
                "room_number must be between 1 and 40 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        dup = CampusRoom.query.filter(
            CampusRoom.floor_id == room.floor_id,
            func.lower(CampusRoom.room_number) == new_num.lower(),
            CampusRoom.id != room.id,
        ).first()
        if dup is not None:
            raise APIError(
                f"Room number '{new_num}' already exists on this floor.",
                status_code=409,
                code="DUPLICATE_ROOM",
            )
        room.room_number = new_num

    if "name" in data:
        new_name = (data.get("name") or "").strip()
        if not new_name or len(new_name) > 150:
            raise APIError(
                "name must be between 1 and 150 characters.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        room.name = new_name

    if "room_type" in data:
        room.room_type = _parse_room_type(data.get("room_type", ""))
    if "department_id" in data:
        room.department_id = _validate_department(data.get("department_id"))
    if "capacity" in data:
        room.capacity = _parse_optional_int(data.get("capacity"), "capacity", min_val=0)
    if "description" in data:
        room.description = (data.get("description") or "").strip() or None
    if "is_active" in data:
        room.is_active = bool(data.get("is_active"))
    if "svg_element_id" in data:
        new_svg_id = (data.get("svg_element_id") or "").strip()[:80] or None
        if new_svg_id:
            dup = CampusRoom.query.filter(
                CampusRoom.floor_id == room.floor_id,
                CampusRoom.svg_element_id == new_svg_id,
                CampusRoom.id != room.id,
            ).first()
            if dup is not None:
                raise APIError(
                    f"SVG element '{new_svg_id}' is already mapped to another room on this floor.",
                    status_code=409,
                    code="DUPLICATE_SVG_MAPPING",
                )
        room.svg_element_id = new_svg_id

    record_audit_log(
        action="ROOM_UPDATED",
        actor_user_id=actor_user_id,
        entity_type="campus_room",
        entity_id=room.id,
        details={"updated_keys": sorted(data.keys())},
    )
    db.session.commit()
    return room


def delete_room(room_id: int, actor_user_id: int) -> dict:
    room = db.session.get(CampusRoom, room_id)
    if room is None:
        raise APIError("Room not found.", status_code=404, code="NOT_FOUND")
    snapshot = room.to_dict()
    db.session.delete(room)
    record_audit_log(
        action="ROOM_DELETED",
        actor_user_id=actor_user_id,
        entity_type="campus_room",
        entity_id=snapshot["id"],
        details={"floor_id": snapshot["floor_id"], "room_number": snapshot["room_number"]},
    )
    db.session.commit()
    return snapshot


def search_rooms(
    q: str = "",
    building_id: str = "",
    floor_id: str = "",
    room_type: str = "",
    department_id: str = "",
    is_admin: bool = False,
) -> list[dict]:
    query = (
        CampusRoom.query.join(CampusFloor, CampusRoom.floor_id == CampusFloor.id)
        .join(CampusBuilding, CampusFloor.building_id == CampusBuilding.id)
    )
    if not is_admin:
        query = query.filter(
            CampusRoom.is_active.is_(True),
            CampusFloor.is_active.is_(True),
            CampusBuilding.is_active.is_(True),
        )

    if building_id:
        query = query.filter(
            CampusFloor.building_id == _parse_optional_int(building_id, "building_id", min_val=1)
        )
    if floor_id:
        query = query.filter(
            CampusRoom.floor_id == _parse_optional_int(floor_id, "floor_id", min_val=1)
        )
    if room_type:
        query = query.filter(CampusRoom.room_type == _parse_room_type(room_type))
    if department_id:
        query = query.filter(
            CampusRoom.department_id
            == _parse_optional_int(department_id, "department_id", min_val=1)
        )
    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(CampusRoom.room_number).like(pattern),
                func.lower(CampusRoom.name).like(pattern),
                func.lower(func.coalesce(CampusRoom.description, "")).like(pattern),
                func.lower(CampusBuilding.name).like(pattern),
                func.lower(CampusBuilding.code).like(pattern),
            )
        )

    rooms = query.order_by(
        CampusBuilding.name.asc(),
        CampusFloor.floor_number.asc(),
        CampusRoom.room_number.asc(),
    ).all()
    return [_serialize_room_with_context(r) for r in rooms]


def get_room_detail(room_id: int, is_admin: bool = False) -> dict:
    room = db.session.get(CampusRoom, room_id)
    if room is None:
        raise APIError("Room not found.", status_code=404, code="NOT_FOUND")
    if not is_admin and (
        not room.is_active or not room.floor.is_active or not room.floor.building.is_active
    ):
        raise APIError("Room not found.", status_code=404, code="NOT_FOUND")
    return _serialize_room_with_context(room)
