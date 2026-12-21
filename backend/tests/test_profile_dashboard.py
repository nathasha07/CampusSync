"""Phase 4 tests for profile management and role-specific dashboard summaries."""


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_profile_read_and_permitted_edit_only(client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")

    get_resp = client.get("/api/v1/profile/", headers=_auth(student_token))
    assert get_resp.status_code == 200
    profile = get_resp.get_json()["data"]["profile"]
    assert profile["email"] == seed_users["student_email"]
    assert profile["student_id"] == "CS2024001"

    # Permitted fields succeed
    patch_ok = client.patch(
        "/api/v1/profile/",
        headers=_auth(student_token),
        json={"phone": "9876543210", "bio": "B.Tech CSE Student"},
    )
    assert patch_ok.status_code == 200
    updated = patch_ok.get_json()["data"]["profile"]
    assert updated["phone"] == "9876543210"
    assert updated["bio"] == "B.Tech CSE Student"

    # Forbidden privilege-escalation fields are blocked with 403
    for forbidden_payload in [
        {"role": "ADMINISTRATOR"},
        {"department_id": 99},
        {"student_id": "FAKE999"},
    ]:
        patch_bad = client.patch(
            "/api/v1/profile/",
            headers=_auth(student_token),
            json=forbidden_payload,
        )
        assert patch_bad.status_code == 403
        assert patch_bad.get_json()["error"]["code"] == "FORBIDDEN_PROFILE_FIELDS"


def test_role_specific_dashboard_summaries(client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    stu_dash = client.get("/api/v1/dashboard/summary", headers=_auth(student_token)).get_json()[
        "data"
    ]
    assert stu_dash["role"] == "STUDENT"
    assert "activity" in stu_dash["summary"]

    lec_dash = client.get("/api/v1/dashboard/summary", headers=_auth(lecturer_token)).get_json()[
        "data"
    ]
    assert lec_dash["role"] == "FACULTY"
    assert lec_dash["summary"]["is_hod"] is False
    assert "hod_service_requests" not in lec_dash["summary"]

    hod_dash = client.get("/api/v1/dashboard/summary", headers=_auth(hod_token)).get_json()[
        "data"
    ]
    assert hod_dash["role"] == "FACULTY"
    assert hod_dash["designation"] == "HOD"
    assert hod_dash["summary"]["is_hod"] is True
    assert "hod_service_requests" in hod_dash["summary"]

    admin_dash = client.get("/api/v1/dashboard/summary", headers=_auth(admin_token)).get_json()[
        "data"
    ]
    assert admin_dash["role"] == "ADMINISTRATOR"
    # Active seeded users: 1 student + 1 temp_student = 2; 1 lecturer + 1 hod = 2; 1 admin
    assert admin_dash["summary"]["counts"]["total_students"] == 2
    assert admin_dash["summary"]["counts"]["total_faculty"] == 2
    assert admin_dash["summary"]["counts"]["total_hods"] == 1
    assert admin_dash["summary"]["counts"]["total_departments"] == 1
