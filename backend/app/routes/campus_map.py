"""COET Campus Map REST API routes."""

from flask import Blueprint, g, jsonify, request, send_from_directory

from app.middleware.auth import require_auth, require_roles
from app.models.user import SystemRole
from app.services.campus_map_service import (
    create_building,
    create_floor,
    create_room,
    delete_room,
    get_floor_detail,
    get_floor_svg_elements,
    get_floor_svg_file,
    get_overview_summary,
    get_overview_svg_file,
    get_room_detail,
    list_buildings,
    list_floors_for_building,
    search_rooms,
    update_building,
    update_floor,
    update_room,
    upload_floor_plan_svg,
    upload_overview_svg,
)

campus_map_bp = Blueprint("campus_map", __name__)


def _is_admin() -> bool:
    return g.current_user.role == SystemRole.ADMINISTRATOR


def _attach_svg_security_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline';"
    return response


@campus_map_bp.get("/overview")
@require_auth()
def get_overview():
    """Return campus overview SVG status and building summaries."""
    include_inactive = request.args.get("include_inactive", "").lower() == "true" and _is_admin()
    return jsonify({"success": True, "data": get_overview_summary(include_inactive)}), 200


@campus_map_bp.get("/overview/svg")
@require_auth()
def serve_overview_svg():
    """Serve the sanitized 2D campus overview SVG with strict security headers."""
    file_dir, safe_name = get_overview_svg_file()
    response = send_from_directory(
        file_dir,
        safe_name,
        mimetype="image/svg+xml",
        as_attachment=False,
    )
    return _attach_svg_security_headers(response)


@campus_map_bp.post("/overview/svg")
@require_roles(SystemRole.ADMINISTRATOR)
def upload_campus_overview_svg():
    """Upload or replace the sanitized 2D campus overview SVG (ADMINISTRATOR only)."""
    file_obj = request.files.get("overview_svg") or request.files.get("file")
    return (
        jsonify({"success": True, "data": upload_overview_svg(file_obj, g.current_user.id)}),
        200,
    )


@campus_map_bp.get("/buildings")
@require_auth()
def get_buildings():
    """List campus buildings (active only unless Administrator requests include_inactive)."""
    include_inactive = request.args.get("include_inactive", "").lower() == "true" and _is_admin()
    return (
        jsonify({"success": True, "data": {"buildings": list_buildings(include_inactive)}}),
        200,
    )


@campus_map_bp.post("/buildings")
@require_roles(SystemRole.ADMINISTRATOR)
def add_building():
    building = create_building(request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"building": building.to_dict()}}), 201


@campus_map_bp.patch("/buildings/<int:building_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def edit_building(building_id: int):
    building = update_building(building_id, request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"building": building.to_dict()}}), 200


@campus_map_bp.get("/buildings/<int:building_id>/floors")
@require_auth()
def get_building_floors(building_id: int):
    include_inactive = request.args.get("include_inactive", "").lower() == "true" and _is_admin()
    floors = list_floors_for_building(building_id, include_inactive=include_inactive)
    return jsonify({"success": True, "data": {"floors": floors}}), 200


@campus_map_bp.post("/buildings/<int:building_id>/floors")
@require_roles(SystemRole.ADMINISTRATOR)
def add_floor(building_id: int):
    floor = create_floor(building_id, request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"floor": floor.to_dict()}}), 201


@campus_map_bp.get("/floors/<int:floor_id>")
@require_auth()
def floor_detail(floor_id: int):
    return (
        jsonify({"success": True, "data": {"floor": get_floor_detail(floor_id, _is_admin())}}),
        200,
    )


@campus_map_bp.patch("/floors/<int:floor_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def edit_floor(floor_id: int):
    floor = update_floor(floor_id, request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"floor": floor.to_dict()}}), 200


@campus_map_bp.post("/floors/<int:floor_id>/svg")
@require_roles(SystemRole.ADMINISTRATOR)
def upload_floor_svg(floor_id: int):
    file_obj = request.files.get("floor_plan") or request.files.get("file")
    floor = upload_floor_plan_svg(floor_id, file_obj, g.current_user.id)
    data = floor.to_dict()
    data["svg_url"] = f"/api/v1/campus-map/floors/{floor.id}/svg"
    return jsonify({"success": True, "data": {"floor": data}}), 200


@campus_map_bp.get("/floors/<int:floor_id>/svg")
@require_auth()
def serve_floor_svg(floor_id: int):
    file_dir, safe_name = get_floor_svg_file(floor_id, is_admin=_is_admin())
    response = send_from_directory(
        file_dir,
        safe_name,
        mimetype="image/svg+xml",
        as_attachment=False,
    )
    return _attach_svg_security_headers(response)


@campus_map_bp.get("/floors/<int:floor_id>/svg-elements")
@require_roles(SystemRole.ADMINISTRATOR)
def floor_svg_elements(floor_id: int):
    return (
        jsonify({"success": True, "data": {"elements": get_floor_svg_elements(floor_id)}}),
        200,
    )


@campus_map_bp.post("/floors/<int:floor_id>/rooms")
@require_roles(SystemRole.ADMINISTRATOR)
def add_room(floor_id: int):
    room = create_room(floor_id, request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"room": room.to_dict()}}), 201


@campus_map_bp.get("/rooms/search")
@require_auth()
def find_rooms():
    rooms = search_rooms(
        q=request.args.get("q", ""),
        building_id=request.args.get("building_id", ""),
        floor_id=request.args.get("floor_id", ""),
        room_type=request.args.get("room_type", ""),
        department_id=request.args.get("department_id", ""),
        is_admin=_is_admin(),
    )
    return jsonify({"success": True, "data": {"rooms": rooms}}), 200


@campus_map_bp.get("/rooms/<int:room_id>")
@require_auth()
def room_detail(room_id: int):
    return (
        jsonify({"success": True, "data": {"room": get_room_detail(room_id, _is_admin())}}),
        200,
    )


@campus_map_bp.patch("/rooms/<int:room_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def edit_room(room_id: int):
    room = update_room(room_id, request.get_json(silent=True) or {}, g.current_user.id)
    return jsonify({"success": True, "data": {"room": room.to_dict()}}), 200


@campus_map_bp.delete("/rooms/<int:room_id>")
@require_roles(SystemRole.ADMINISTRATOR)
def remove_room(room_id: int):
    deleted = delete_room(room_id, g.current_user.id)
    return jsonify({"success": True, "data": {"deleted_room": deleted}}), 200
