"""Phase 12 Step 3 tests for COET Campus Map APIs, overview SVG, SVG security, and RBAC."""

from io import BytesIO
import os

from app.extensions import db
from app.models import AuditLog

OVERVIEW_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 780">
  <g id="building-admin">
    <rect x="400" y="300" width="160" height="120" fill="#e0e7ff" stroke="#4f46e5" />
    <text x="480" y="365" text-anchor="middle">Administrative Block</text>
  </g>
</svg>"""

FLOOR_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500">
  <g id="central-library">
    <rect x="260" y="30" width="220" height="120" fill="#e0e7ff" stroke="#4f46e5" />
    <text x="370" y="95" text-anchor="middle">Central Library / COET Library</text>
  </g>
  <rect id="girls-common" x="40" y="200" width="160" height="90" fill="#fce7f3" stroke="#db2777" />
</svg>"""


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_campus_map_overview_crud_inactive_handling_and_rbac(app, client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Unauthenticated blocked everywhere
    assert client.get("/api/v1/campus-map/overview").status_code == 401
    assert client.get("/api/v1/campus-map/overview/svg").status_code == 401
    assert client.get("/api/v1/campus-map/buildings").status_code == 401
    assert client.get("/api/v1/campus-map/rooms/search?q=lib").status_code == 401

    # Before upload, overview reports has_overview_svg=False and /overview/svg returns 404
    ov0 = client.get("/api/v1/campus-map/overview", headers=_auth(student_token))
    assert ov0.status_code == 200
    assert ov0.get_json()["data"]["has_overview_svg"] is False
    assert client.get("/api/v1/campus-map/overview/svg", headers=_auth(student_token)).status_code == 404

    # Non-admins (including HOD) blocked from all management endpoints
    for tok in (student_token, lecturer_token, hod_token):
        assert (
            client.post(
                "/api/v1/campus-map/overview/svg",
                headers=_auth(tok),
                data={"overview_svg": (BytesIO(OVERVIEW_SVG), "overview.svg")},
                content_type="multipart/form-data",
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/campus-map/buildings",
                headers=_auth(tok),
                json={"code": "ADMIN", "name": "Administrative Block"},
            ).status_code
            == 403
        )

    # Admin uploads sanitized overview SVG
    up_ov = client.post(
        "/api/v1/campus-map/overview/svg",
        headers=_auth(admin_token),
        data={"overview_svg": (BytesIO(OVERVIEW_SVG), "coet-overview.svg")},
        content_type="multipart/form-data",
    )
    assert up_ov.status_code == 200
    assert up_ov.get_json()["data"]["has_overview_svg"] is True

    served_ov = client.get("/api/v1/campus-map/overview/svg", headers=_auth(student_token))
    assert served_ov.status_code == 200
    assert served_ov.mimetype == "image/svg+xml"
    assert served_ov.headers.get("X-Content-Type-Options") == "nosniff"
    assert "no-store" in served_ov.headers.get("Cache-Control", "")
    assert "default-src 'none'" in served_ov.headers.get("Content-Security-Policy", "")
    assert b"building-admin" in served_ov.data

    # Invalid accent_color rejected (422)
    assert (
        client.post(
            "/api/v1/campus-map/buildings",
            headers=_auth(admin_token),
            json={"code": "BAD", "name": "Bad Color", "accent_color": "blue"},
        ).status_code
        == 422
    )

    # Admin creates building with campus_svg_element_id and accent_color
    b_resp = client.post(
        "/api/v1/campus-map/buildings",
        headers=_auth(admin_token),
        json={
            "code": "ADMIN",
            "name": "Administrative Block",
            "campus_svg_element_id": "building-admin",
            "accent_color": "#4F46E5",
        },
    )
    assert b_resp.status_code == 201
    b_id = b_resp.get_json()["data"]["building"]["id"]
    assert b_resp.get_json()["data"]["building"]["accent_color"] == "#4f46e5"

    # Duplicate campus_svg_element_id rejected (409)
    assert (
        client.post(
            "/api/v1/campus-map/buildings",
            headers=_auth(admin_token),
            json={
                "code": "OTHER",
                "name": "Other Block",
                "campus_svg_element_id": "building-admin",
            },
        ).status_code
        == 409
    )

    # Supports negative basement floors and positive floors
    b2 = client.post(
        f"/api/v1/campus-map/buildings/{b_id}/floors",
        headers=_auth(admin_token),
        json={"floor_number": -2, "label": "Basement 2"},
    )
    assert b2.status_code == 201

    f1 = client.post(
        f"/api/v1/campus-map/buildings/{b_id}/floors",
        headers=_auth(admin_token),
        json={"floor_number": 1, "label": "First Floor"},
    )
    assert f1.status_code == 201
    f1_id = f1.get_json()["data"]["floor"]["id"]

    # Upload floor SVG & extract element IDs
    assert (
        client.post(
            f"/api/v1/campus-map/floors/{f1_id}/svg",
            headers=_auth(admin_token),
            data={"floor_plan": (BytesIO(FLOOR_SVG), "admin-1f.svg")},
            content_type="multipart/form-data",
        ).status_code
        == 200
    )
    elems = client.get(
        f"/api/v1/campus-map/floors/{f1_id}/svg-elements",
        headers=_auth(admin_token),
    ).get_json()["data"]["elements"]
    assert {e["id"] for e in elems} == {"central-library", "girls-common"}

    # Create LIBRARY and COMMON_ROOM records
    lib = client.post(
        f"/api/v1/campus-map/floors/{f1_id}/rooms",
        headers=_auth(admin_token),
        json={
            "room_number": "ADMIN-1F-LIB",
            "name": "Central Library / COET Library",
            "room_type": "LIBRARY",
            "svg_element_id": "central-library",
        },
    )
    assert lib.status_code == 201
    lib_id = lib.get_json()["data"]["room"]["id"]

    cm = client.post(
        f"/api/v1/campus-map/floors/{f1_id}/rooms",
        headers=_auth(admin_token),
        json={
            "room_number": "ADMIN-1F-CR",
            "name": "Common Room",
            "room_type": "COMMON_ROOM",
            "svg_element_id": "girls-common",
        },
    )
    assert cm.status_code == 201

    # Search works for both "Central Library" and "COET Library"
    hits = client.get(
        "/api/v1/campus-map/rooms/search?q=COET+Library",
        headers=_auth(student_token),
    ).get_json()["data"]["rooms"]
    assert len(hits) == 1
    assert hits[0]["building"]["campus_svg_element_id"] == "building-admin"
    assert hits[0]["floor"]["floor_number"] == 1

    # Inactive room hidden from non-admins (search & detail), visible to Admin
    assert (
        client.patch(
            f"/api/v1/campus-map/rooms/{lib_id}",
            headers=_auth(admin_token),
            json={"is_active": False},
        ).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/campus-map/rooms/{lib_id}", headers=_auth(student_token)).status_code
        == 404
    )
    assert (
        client.get("/api/v1/campus-map/rooms/search?q=Library", headers=_auth(student_token)).get_json()["data"]["rooms"]
        == []
    )
    assert (
        client.get(f"/api/v1/campus-map/rooms/{lib_id}", headers=_auth(admin_token)).status_code
        == 200
    )

    # Inactive building hides floors, SVG, and rooms from non-admins
    assert (
        client.patch(
            f"/api/v1/campus-map/buildings/{b_id}",
            headers=_auth(admin_token),
            json={"is_active": False},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/campus-map/buildings", headers=_auth(student_token)).get_json()["data"]["buildings"] == []
    assert len(client.get("/api/v1/campus-map/buildings?include_inactive=true", headers=_auth(admin_token)).get_json()["data"]["buildings"]) == 1
    assert client.get(f"/api/v1/campus-map/floors/{f1_id}", headers=_auth(student_token)).status_code == 404
    assert client.get(f"/api/v1/campus-map/floors/{f1_id}/svg", headers=_auth(student_token)).status_code == 404
    assert client.get(f"/api/v1/campus-map/floors/{f1_id}/svg", headers=_auth(admin_token)).status_code == 200

    with app.app_context():
        assert AuditLog.query.filter_by(action="OVERVIEW_SVG_UPLOADED").first() is not None
        assert AuditLog.query.filter_by(action="BUILDING_CREATED").first() is not None
        assert AuditLog.query.filter_by(action="FLOOR_PLAN_UPLOADED").first() is not None
        assert AuditLog.query.filter_by(action="ROOM_CREATED").first() is not None


def test_svg_security_rejects_xss_xxe_external_refs_and_oversized(client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    malicious_svgs = [
        ("script.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 400),
        ("foreign.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><body xmlns="http://www.w3.org/1999/xhtml"/></foreignObject></svg>', 400),
        ("onload.svg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect id="r1" width="10" height="10"/></svg>', 400),
        ("onclick.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="r1" onclick="alert(1)" width="10" height="10"/></svg>', 400),
        ("doctype.svg", b'<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"><text>&xxe;</text></svg>', 400),
        ("entity.svg", b'<!ENTITY a "b"><svg xmlns="http://www.w3.org/2000/svg"></svg>', 400),
        ("stylesheet.svg", b'<?xml-stylesheet type="text/xsl" href="evil.xsl"?><svg xmlns="http://www.w3.org/2000/svg"></svg>', 400),
        ("image_ext.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/a.png"/></svg>', 400),
        ("use_ext.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><use href="https://evil.example/a.svg#x"/></svg>', 400),
        ("style_url.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:url(https://evil.example/x)" width="10" height="10"/></svg>', 400),
        ("js_attr.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="javascript:alert(1)" width="10" height="10"/></svg>', 400),
        ("dup_id.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="r1" width="10" height="10"/><rect id="r1" width="10" height="10"/></svg>', 400),
        ("not_svg.svg", b'<html><body>Not SVG</body></html>', 400),
        ("wrong_ext.png", OVERVIEW_SVG, 400),
        ("oversized.svg", b'<svg xmlns="http://www.w3.org/2000/svg">' + b" " * (2 * 1024 * 1024 + 50) + b"</svg>", 413),
        # CSS obfuscation regressions
        ("css_hex_escape.svg", br'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:\75rl(https://evil.example/a)" width="10" height="10"/></svg>', 400),
        ("css_comment_split.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:u/*x*/rl(https://evil.example/a)" width="10" height="10"/></svg>', 400),
        ("css_disallowed_prop.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="background-image:none" width="10" height="10"/></svg>', 400),
        ("css_disallowed_func.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:image-set(a)" width="10" height="10"/></svg>', 400),
        # Protocol whitespace / control-character obfuscation regressions
        ("proto_newline.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="java\nscript:alert(1)" width="10" height="10"/></svg>', 400),
        ("proto_entity_nl.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="java&#x0a;script:alert(1)" width="10" height="10"/></svg>', 400),
        ("proto_space.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="java script:alert(1)" width="10" height="10"/></svg>', 400),
        ("proto_tab.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="java\tscript:alert(1)" width="10" height="10"/></svg>', 400),
        # Namespace regressions
        ("xhtml_ns.svg", b'<svg xmlns="http://www.w3.org/1999/xhtml"><rect width="10" height="10"/></svg>', 400),
        ("child_evil_ns.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><g xmlns="http://www.w3.org/1999/xhtml"><rect width="10" height="10"/></g></svg>', 400),
        ("namespaced_attr.svg", b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="http://evil.example"><rect x:href="https://evil.example/a" width="10" height="10"/></svg>', 400),
        ("xml_base_attr.svg", b'<svg xmlns="http://www.w3.org/2000/svg" xml:base="https://evil.example/"><rect width="10" height="10"/></svg>', 400),
    ]

    for filename, payload, expected_status in malicious_svgs:
        resp = client.post(
            "/api/v1/campus-map/overview/svg",
            headers=_auth(admin_token),
            data={"overview_svg": (BytesIO(payload), filename)},
            content_type="multipart/form-data",
        )
        assert resp.status_code == expected_status, f"{filename}: got {resp.status_code} {resp.get_json()}"


def test_valid_svg_namespace_and_visual_styles_accepted(client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    valid_styled_svg = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">
      <rect id="road-main" x="10" y="10" width="380" height="180" style="fill: #f8fafc; stroke: rgb(79, 70, 229); stroke-width: 2; stroke-dasharray: 6 3; opacity: 0.95" />
      <text x="200" y="100" style="font-family: Inter, sans-serif; font-size: 14px; font-weight: 600; text-anchor: middle; fill: rgba(15, 23, 42, 0.9)">COET Campus</text>
    </svg>"""
    resp = client.post(
        "/api/v1/campus-map/overview/svg",
        headers=_auth(admin_token),
        data={"overview_svg": (BytesIO(valid_styled_svg), "styled.svg")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200, resp.get_json()
    served = client.get("/api/v1/campus-map/overview/svg", headers=_auth(admin_token))
    assert served.status_code == 200
    assert b"road-main" in served.data


def test_overview_svg_atomic_replacement_on_db_commit_and_os_replace_failure(
    app, client, seed_users, monkeypatch
):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Initial valid upload
    first = client.post(
        "/api/v1/campus-map/overview/svg",
        headers=_auth(admin_token),
        data={"overview_svg": (BytesIO(OVERVIEW_SVG), "initial.svg")},
        content_type="multipart/form-data",
    )
    assert first.status_code == 200
    overview_dir = os.path.join(app.config["UPLOAD_FOLDER"], "campus_map")
    overview_path = os.path.join(overview_dir, "campus_overview.svg")
    with open(overview_path, "rb") as f:
        original_bytes = f.read()

    replacement_svg = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 780">
      <rect id="replacement-marker" x="0" y="0" width="100" height="100" fill="#0d9488" />
    </svg>"""

    # 1. Simulated DB commit failure preserves previous SVG and cleans up temp files
    real_commit = db.session.commit

    def failing_commit():
        raise RuntimeError("Simulated DB commit failure")

    with app.app_context():
        initial_audit_count = AuditLog.query.filter_by(action="OVERVIEW_SVG_UPLOADED").count()

    monkeypatch.setattr(db.session, "commit", failing_commit)
    fail_db_resp = client.post(
        "/api/v1/campus-map/overview/svg",
        headers=_auth(admin_token),
        data={"overview_svg": (BytesIO(replacement_svg), "replace-fail-db.svg")},
        content_type="multipart/form-data",
    )
    assert fail_db_resp.status_code == 500
    monkeypatch.setattr(db.session, "commit", real_commit)

    with open(overview_path, "rb") as f:
        assert f.read() == original_bytes
    assert [n for n in os.listdir(overview_dir) if n.startswith(".tmp_")] == []
    with app.app_context():
        assert AuditLog.query.filter_by(action="OVERVIEW_SVG_UPLOADED").count() == initial_audit_count

    # 2. Simulated os.replace failure cleans up temp file, preserves previous SVG, and compensates audit log
    import app.services.campus_map_service as cms_mod

    def failing_replace(src, dst):
        raise OSError("Simulated filesystem replace failure")

    monkeypatch.setattr(cms_mod.os, "replace", failing_replace)
    fail_os_resp = client.post(
        "/api/v1/campus-map/overview/svg",
        headers=_auth(admin_token),
        data={"overview_svg": (BytesIO(replacement_svg), "replace-fail-os.svg")},
        content_type="multipart/form-data",
    )
    assert fail_os_resp.status_code == 500
    assert fail_os_resp.get_json()["error"]["code"] == "SVG_REPLACE_FAILED"

    with open(overview_path, "rb") as f:
        assert f.read() == original_bytes
    assert [n for n in os.listdir(overview_dir) if n.startswith(".tmp_")] == []
    with app.app_context():
        assert AuditLog.query.filter_by(action="OVERVIEW_SVG_UPLOADED").count() == initial_audit_count


def test_seed_coet_campus_map_idempotent_searchable_and_atomic(
    app, client, seed_users, monkeypatch
):
    from app.data.coet_campus_map_seed import seed_coet_campus_map
    from app.models.campus_map import CampusBuilding, CampusFloor, CampusRoom
    from app.utils.uploads import extract_svg_element_ids

    # 1. Rollback safety: simulated commit failure leaves zero DB rows and zero stray SVGs
    real_commit = db.session.commit

    def boom():
        raise RuntimeError("Simulated seed commit failure")

    with app.app_context():
        monkeypatch.setattr(db.session, "commit", boom)
        try:
            seed_coet_campus_map(commit=True)
            assert False, "Expected RuntimeError"
        except RuntimeError:
            pass
        monkeypatch.setattr(db.session, "commit", real_commit)

        assert CampusBuilding.query.count() == 0
        assert CampusFloor.query.count() == 0
        assert CampusRoom.query.count() == 0
        for sub in ("campus_map", "floor_plans"):
            d = os.path.join(app.config["UPLOAD_FOLDER"], sub)
            assert not os.path.isdir(d) or os.listdir(d) == []

        # 2. First seed populates exactly 6 buildings, 19 floors, 165 rooms, 20 SVGs
        stats1 = seed_coet_campus_map(commit=True)
        assert stats1 == {
            "buildings_created": 6,
            "buildings_skipped": 0,
            "floors_created": 19,
            "floors_skipped": 0,
            "rooms_created": 165,
            "rooms_skipped": 0,
            "overview_svg_uploaded": 1,
            "floor_svgs_uploaded": 19,
        }
        assert CampusBuilding.query.count() == 6
        assert CampusFloor.query.count() == 19
        assert CampusRoom.query.count() == 165
        assert CampusBuilding.query.filter_by(campus_svg_element_id="building-library").first() is None

        # Verify negative basement floor ordering
        eee = CampusBuilding.query.filter_by(code="EEE").one()
        mech = CampusBuilding.query.filter_by(code="MECH").one()
        assert [f.floor_number for f in eee.floors.all()] == [-2, -1, 0]
        assert [f.floor_number for f in mech.floors.all()] == [-1, 0, 1, 2]

        # Verify every room's svg_element_id exists in its uploaded sanitized floor SVG
        floor_dir = os.path.join(app.config["UPLOAD_FOLDER"], "floor_plans")
        for floor in CampusFloor.query.all():
            assert floor.svg_filename
            svg_path = os.path.join(floor_dir, floor.svg_filename)
            assert os.path.isfile(svg_path)
            ids_in_svg = {e["id"] for e in extract_svg_element_ids(svg_path)}
            for room in floor.rooms.all():
                assert room.svg_element_id in ids_in_svg

        # Simulate admin editing one room before re-running seed
        lib = CampusRoom.query.filter_by(room_number="ADMIN-1F-LIB").one()
        lib.capacity = 120
        lib.description = "Admin updated capacity note"
        db.session.commit()

        # 3. Idempotent re-run creates 0 rows and preserves admin changes
        stats2 = seed_coet_campus_map(commit=True)
        assert stats2["buildings_created"] == 0
        assert stats2["floors_created"] == 0
        assert stats2["rooms_created"] == 0
        assert stats2["overview_svg_uploaded"] == 0
        assert stats2["floor_svgs_uploaded"] == 0
        assert CampusBuilding.query.count() == 6
        assert CampusFloor.query.count() == 19
        assert CampusRoom.query.count() == 165

        lib_after = CampusRoom.query.filter_by(room_number="ADMIN-1F-LIB").one()
        assert lib_after.capacity == 120
        assert lib_after.description == "Admin updated capacity note"

    # 4. API & search verification with authenticated student
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    ov_svg = client.get("/api/v1/campus-map/overview/svg", headers=_auth(student_token))
    assert ov_svg.status_code == 200
    assert b"landmark-faculty-parking" in ov_svg.data
    assert b"landmark-canteen-parking" not in ov_svg.data
    assert b"building-library" not in ov_svg.data

    # Central Library / COET Library on Admin Block 1F
    lib_hits = client.get(
        "/api/v1/campus-map/rooms/search?q=COET+Library", headers=_auth(student_token)
    ).get_json()["data"]["rooms"]
    assert len(lib_hits) == 1
    assert lib_hits[0]["building"]["code"] == "ADMIN"
    assert lib_hits[0]["floor"]["floor_number"] == 1

    # EEE B1 combined lab searchable by either name
    de_hits = client.get(
        "/api/v1/campus-map/rooms/search?q=Digital+Electronics+Lab", headers=_auth(student_token)
    ).get_json()["data"]["rooms"]
    assert any(r["room_number"] == "EEE-B1-DE-MPMC" for r in de_hits)
    mp_hits = client.get(
        "/api/v1/campus-map/rooms/search?q=Microprocessors", headers=_auth(student_token)
    ).get_json()["data"]["rooms"]
    assert len(mp_hits) == 1 and mp_hits[0]["room_number"] == "EEE-B1-DE-MPMC"

    # ECE GF both Faculty Rooms display exactly "Faculty Room"
    ece_fac = client.get(
        "/api/v1/campus-map/rooms/search?q=Faculty+Room", headers=_auth(student_token)
    ).get_json()["data"]["rooms"]
    ece_gf_fac = [r for r in ece_fac if r["room_number"] in ("ECE-0F-FAC-W", "ECE-0F-FAC-E")]
    assert len(ece_gf_fac) == 2
    assert all(r["name"] == "Faculty Room" for r in ece_gf_fac)

    # Mechanical 1F has 3 separate Seminar Hall records all named "Seminar Hall"
    mech_sh = [
        r
        for r in client.get(
            "/api/v1/campus-map/rooms/search?q=Seminar+Hall", headers=_auth(student_token)
        ).get_json()["data"]["rooms"]
        if r["room_number"].startswith("MECH-1F-SH")
    ]
    assert len(mech_sh) == 3
    assert all(r["name"] == "Seminar Hall" for r in mech_sh)
