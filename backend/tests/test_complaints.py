"""Phase 9 tests for Complaint Management submission, assignment, privacy, resolution, and history."""

from io import BytesIO

from app.models import SystemRole, User

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_complaint_lifecycle_privacy_assignment_and_reopen(app, client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    with app.app_context():
        lecturer_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id

    # 1. Student submits complaint with PNG attachment
    create_resp = client.post(
        "/api/v1/complaints/",
        headers=_auth(student_token),
        data={
            "title": "Projector not working in Room 204",
            "description": "HDMI port sparks and displays no signal.",
            "category": "ELECTRICAL",
            "location_hint": "CSE Block Room 204",
            "attachment": (BytesIO(VALID_PNG_BYTES), "projector.png"),
        },
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 201
    complaint = create_resp.get_json()["data"]["complaint"]
    complaint_id = complaint["id"]
    assert complaint["status"] == "SUBMITTED"
    assert complaint["attachment_url"] is not None
    assert len(complaint["history"]) == 1

    # Admin received complaint notification
    admin_notifs = client.get("/api/v1/notifications/", headers=_auth(admin_token)).get_json()[
        "data"
    ]
    assert admin_notifs["unread_count"] >= 1

    # 2. Privacy check: unassigned HOD and Lecturer cannot view complaint or attachment
    assert (
        client.get(f"/api/v1/complaints/{complaint_id}", headers=_auth(hod_token)).status_code
        == 403
    )
    assert (
        client.get(complaint["attachment_url"], headers=_auth(hod_token)).status_code == 403
    )
    assert (
        client.get("/api/v1/complaints/?scope=all", headers=_auth(hod_token)).status_code == 403
    )

    # 3. Admin assigns complaint to CSE department and lecturer
    assign_resp = client.post(
        f"/api/v1/complaints/{complaint_id}/assign",
        headers=_auth(admin_token),
        json={
            "assigned_department_id": seed_users["department_id"],
            "assigned_to_user_id": lecturer_id,
            "note": "Please inspect Room 204 projector",
        },
    )
    assert assign_resp.status_code == 200
    assert assign_resp.get_json()["data"]["complaint"]["status"] == "ASSIGNED"

    # Assigned lecturer can now view it & attachment, while unassigned HOD still cannot
    assert (
        client.get(
            f"/api/v1/complaints/{complaint_id}", headers=_auth(lecturer_token)
        ).status_code
        == 200
    )
    assigned_dl = client.get(complaint["attachment_url"], headers=_auth(lecturer_token))
    assert assigned_dl.status_code == 200
    assert assigned_dl.headers.get("X-Content-Type-Options") == "nosniff"
    assert assigned_dl.headers.get("Cache-Control") == "no-store"
    assert (
        client.get(f"/api/v1/complaints/{complaint_id}", headers=_auth(hod_token)).status_code
        == 403
    )

    # 4. Rejecting without remarks fails (400); assigned lecturer resolves with remarks
    bad_reject = client.post(
        f"/api/v1/complaints/{complaint_id}/status",
        headers=_auth(lecturer_token),
        json={"status": "REJECTED"},
    )
    assert bad_reject.status_code == 400

    resolve_resp = client.post(
        f"/api/v1/complaints/{complaint_id}/status",
        headers=_auth(lecturer_token),
        json={
            "status": "RESOLVED",
            "staff_response": "Replaced faulty HDMI cable.",
            "resolution_remarks": "Tested and verified working.",
        },
    )
    assert resolve_resp.status_code == 200
    resolved = resolve_resp.get_json()["data"]["complaint"]
    assert resolved["status"] == "RESOLVED"
    assert resolved["resolved_at"] is not None
    assert len(resolved["history"]) == 3

    # Student received status change notifications
    stu_notifs = client.get("/api/v1/notifications/", headers=_auth(student_token)).get_json()[
        "data"
    ]
    assert stu_notifs["unread_count"] >= 2

    # 5. Student can reopen if issue recurs
    reopen_resp = client.post(
        f"/api/v1/complaints/{complaint_id}/reopen",
        headers=_auth(student_token),
        json={"reason": "Flickering returned after 10 minutes"},
    )
    assert reopen_resp.status_code == 200
    assert reopen_resp.get_json()["data"]["complaint"]["status"] == "REOPENED"
