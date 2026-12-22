"""Phase 14 Step 4 REST API integration, validation, privacy, and RBAC tests."""

from datetime import date, timedelta
from io import BytesIO

from app.data.reputation_seed import seed_reputation_defaults
from app.extensions import db
from app.models import (
    ContributionEvent,
    Department,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.utils.security import hash_password


def _login(client, identifier: str, password: str = "Campus@1234") -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _add_second_student(app, dept_id: int, email: str = "student2@campus.edu", sid: str = "CS2024003") -> tuple[int, str]:
    with app.app_context():
        user = User(
            email=email,
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            must_change_password=False,
            is_active=True,
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserProfile(user_id=user.id, full_name="Maya Student"))
        db.session.add(
            StudentProfile(
                user_id=user.id,
                student_id=sid,
                department_id=dept_id,
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()
        return user.id, user.email


def test_reputation_unauthenticated_and_rules_endpoint(app, client, seed_users):
    with app.app_context():
        seed_reputation_defaults(commit=True)

    # All endpoints require authentication (401)
    for method, path in [
        ("GET", "/api/v1/reputation/rules"),
        ("GET", "/api/v1/reputation/me/summary"),
        ("GET", "/api/v1/reputation/me/contributions"),
        ("GET", "/api/v1/reputation/me/badges"),
        ("GET", "/api/v1/reputation/me/badges/history"),
        ("GET", "/api/v1/reputation/admin/contributions"),
        ("POST", "/api/v1/reputation/admin/awards"),
        ("POST", "/api/v1/reputation/admin/contributions/1/revoke"),
        ("POST", "/api/v1/reputation/admin/contributions/1/reinstate"),
        ("POST", "/api/v1/resources/requests/1/complete"),
        ("POST", "/api/v1/academic-resources/1/verify"),
    ]:
        resp = client.open(path, method=method)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"

    # No leaderboard endpoint exists
    student_token = _login(client, seed_users["student_email"])
    assert client.get("/api/v1/reputation/leaderboard", headers=_auth(student_token)).status_code == 404

    # Rules endpoint exposes 7 rules, 9 badges, and 30-day cooldown policy without admin metadata
    rules_resp = client.get("/api/v1/reputation/rules", headers=_auth(student_token))
    assert rules_resp.status_code == 200
    data = rules_resp.get_json()["data"]
    assert len(data["rules"]) == 7
    assert len(data["badges"]) == 9
    assert data["policy"]["resource_exchange_cooldown_days"] == 30
    assert data["policy"]["eligible_role"] == "STUDENT"
    assert data["policy"]["manual_award_counts_toward_all_rounder"] is False
    for rule in data["rules"]:
        assert "updated_by_id" not in rule
        assert "is_active" not in rule


def test_student_and_non_student_me_endpoints_and_privacy(app, client, seed_users):
    with app.app_context():
        seed_reputation_defaults(commit=True)

    student_token = _login(client, seed_users["student_email"])
    hod_token = _login(client, seed_users["hod_email"])
    lecturer_token = _login(client, seed_users["lecturer_email"])
    admin_token = _login(client, seed_users["admin_email"])

    # Non-students receive 200 with eligible: false and empty/zero data
    for tok in (hod_token, lecturer_token, admin_token):
        s_resp = client.get("/api/v1/reputation/me/summary", headers=_auth(tok))
        assert s_resp.status_code == 200
        s_data = s_resp.get_json()["data"]
        assert s_data["eligible"] is False
        assert s_data["total_points"] == 0
        assert s_data["active_badge_count"] == 0
        assert s_data["qualifying_modules"] == []

        c_resp = client.get("/api/v1/reputation/me/contributions", headers=_auth(tok))
        assert c_resp.status_code == 200
        assert c_resp.get_json()["data"]["eligible"] is False
        assert c_resp.get_json()["data"]["contributions"] == []

        b_resp = client.get("/api/v1/reputation/me/badges", headers=_auth(tok))
        assert b_resp.status_code == 200
        assert b_resp.get_json()["data"]["eligible"] is False
        assert b_resp.get_json()["data"]["badges"] == []

        h_resp = client.get("/api/v1/reputation/me/badges/history", headers=_auth(tok))
        assert h_resp.status_code == 200
        assert h_resp.get_json()["data"]["eligible"] is False
        assert h_resp.get_json()["data"]["history"] == []

    # Admin RBAC strictly blocks STUDENT, LECTURER, and HOD
    for tok in (student_token, lecturer_token, hod_token):
        assert client.get("/api/v1/reputation/admin/contributions", headers=_auth(tok)).status_code == 403
        assert client.post("/api/v1/reputation/admin/awards", headers=_auth(tok), json={}).status_code == 403
        assert client.post("/api/v1/reputation/admin/contributions/1/revoke", headers=_auth(tok), json={"reason": "x"}).status_code == 403
        assert client.post("/api/v1/reputation/admin/contributions/1/reinstate", headers=_auth(tok), json={"reason": "x"}).status_code == 403
        assert client.post("/api/v1/academic-resources/1/verify", headers=_auth(tok), json={}).status_code == 403

    # Admin grants manual award (30 pts -> earns Getting Started at 25)
    with app.app_context():
        stu_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        hod_id = User.query.filter_by(email=seed_users["hod_email"]).first().id

    # Validation checks on manual awards
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": stu_id, "points": 4, "summary": "Low", "reason": "Too low"}).status_code == 422
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": stu_id, "points": 51, "summary": "High", "reason": "Too high"}).status_code == 422
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": stu_id, "points": True, "summary": "Bool", "reason": "Bad type"}).status_code == 400
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": stu_id, "points": 10, "summary": "Missing reason", "reason": "  "}).status_code == 400
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": hod_id, "points": 10, "summary": "HOD", "reason": "Ineligible"}).status_code == 400
    assert client.post("/api/v1/reputation/admin/awards", headers=_auth(admin_token), json={"user_id": 99999, "points": 10, "summary": "Ghost", "reason": "Missing"}).status_code == 404

    ok_award = client.post(
        "/api/v1/reputation/admin/awards",
        headers=_auth(admin_token),
        json={"user_id": stu_id, "points": 30, "summary": "Lab volunteering", "reason": "Confirmed by dept"},
    )
    assert ok_award.status_code == 201
    event_id = ok_award.get_json()["data"]["contribution"]["id"]
    assert ok_award.get_json()["data"]["contribution"]["created_by_id"] is not None

    # Student summary reflects 30 pts and 1 badge; no rank/leaderboard keys
    summary = client.get("/api/v1/reputation/me/summary", headers=_auth(student_token)).get_json()["data"]
    assert summary["eligible"] is True
    assert summary["total_points"] == 30
    assert summary["active_badge_count"] == 1
    assert summary["next_milestone"]["code"] == "ACTIVE_CONTRIBUTOR"
    assert summary["next_milestone"]["remaining_points"] == 45
    assert "rank" not in summary
    assert "leaderboard" not in summary

    # Student contributions ignore client ?user_id= and omit admin metadata
    s_contribs = client.get(
        f"/api/v1/reputation/me/contributions?user_id={hod_id}&module=ADMIN&status=AWARDED&page=1&per_page=10",
        headers=_auth(student_token),
    )
    assert s_contribs.status_code == 200
    rows = s_contribs.get_json()["data"]["contributions"]
    assert len(rows) == 1
    assert "pair_key" not in rows[0]
    assert "counterparty_user_id" not in rows[0]
    assert "created_by_id" not in rows[0]
    assert "revoked_by_id" not in rows[0]

    # Student badge history strips actor_user_id
    b_hist = client.get("/api/v1/reputation/me/badges/history?action=EARNED", headers=_auth(student_token))
    assert b_hist.status_code == 200
    hist_rows = b_hist.get_json()["data"]["history"]
    assert len(hist_rows) == 1
    assert hist_rows[0]["action"] == "EARNED"
    assert "actor_user_id" not in hist_rows[0]

    # Invalid filter returns 422
    assert client.get("/api/v1/reputation/me/contributions?module=INVALID", headers=_auth(student_token)).status_code == 422
    assert client.get("/api/v1/reputation/me/badges/history?action=INVALID", headers=_auth(student_token)).status_code == 422

    # Admin ledger filters & pagination
    today_iso = date.today().isoformat()
    tomorrow_iso = (date.today() + timedelta(days=1)).isoformat()
    adm_list = client.get(
        f"/api/v1/reputation/admin/contributions?user_id={stu_id}&module=ADMIN&status=AWARDED"
        f"&source_entity_type=admin_manual&date_from={today_iso}&date_to={today_iso}&q=volunteering&per_page=200",
        headers=_auth(admin_token),
    )
    assert adm_list.status_code == 200
    adm_data = adm_list.get_json()["data"]
    assert adm_data["pagination"]["per_page"] == 100
    assert adm_data["pagination"]["total"] == 1
    assert "created_by_id" in adm_data["contributions"][0]

    # Bad admin filters return 422
    assert client.get(f"/api/v1/reputation/admin/contributions?date_from={tomorrow_iso}&date_to={today_iso}", headers=_auth(admin_token)).status_code == 422
    assert client.get("/api/v1/reputation/admin/contributions?source_entity_type=ADMIN_MANUAL", headers=_auth(admin_token)).status_code == 422
    assert client.get("/api/v1/reputation/admin/contributions?user_id=abc", headers=_auth(admin_token)).status_code == 422

    # Revoke & reinstate endpoints require reason, reject invalid state transitions
    assert client.post(f"/api/v1/reputation/admin/contributions/{event_id}/revoke", headers=_auth(admin_token), json={"reason": ""}).status_code == 400
    rev = client.post(f"/api/v1/reputation/admin/contributions/{event_id}/revoke", headers=_auth(admin_token), json={"reason": "Entered twice"})
    assert rev.status_code == 200
    assert rev.get_json()["data"]["contribution"]["status"] == "REVOKED"
    assert client.post(f"/api/v1/reputation/admin/contributions/{event_id}/revoke", headers=_auth(admin_token), json={"reason": "Again"}).status_code == 400

    # Student badge dropped immediately
    assert client.get("/api/v1/reputation/me/summary", headers=_auth(student_token)).get_json()["data"]["active_badge_count"] == 0

    assert client.post(f"/api/v1/reputation/admin/contributions/{event_id}/reinstate", headers=_auth(admin_token), json={"reason": "  "}).status_code == 400
    rei = client.post(f"/api/v1/reputation/admin/contributions/{event_id}/reinstate", headers=_auth(admin_token), json={"reason": "Confirmed valid"})
    assert rei.status_code == 200
    assert rei.get_json()["data"]["contribution"]["status"] == "AWARDED"
    assert client.post(f"/api/v1/reputation/admin/contributions/{event_id}/reinstate", headers=_auth(admin_token), json={"reason": "Again"}).status_code == 400
    assert client.get("/api/v1/reputation/me/summary", headers=_auth(student_token)).get_json()["data"]["active_badge_count"] == 1


def test_resource_exchange_complete_and_return_api(app, client, seed_users):
    with app.app_context():
        seed_reputation_defaults(commit=True)
    _, s2_email = _add_second_student(app, seed_users["department_id"])

    s1_tok = _login(client, seed_users["student_email"])
    s2_tok = _login(client, s2_email)
    outsider_tok = _login(client, seed_users["hod_email"])

    # LEND return includes additive `reputation` field (ignores client-supplied points/user_id)
    l_id = client.post(
        "/api/v1/resources/",
        headers=_auth(s1_tok),
        json={"title": "Oscilloscope", "description": "Lab loan", "category": "LAB_EQUIPMENT", "condition": "GOOD", "preference": "LEND"},
    ).get_json()["data"]["listing"]["id"]
    req_id = client.post(
        f"/api/v1/resources/{l_id}/requests",
        headers=_auth(s2_tok),
        json={"message": "Need for project"},
    ).get_json()["data"]["request"]["id"]
    assert client.post(f"/api/v1/resources/requests/{req_id}/decide", headers=_auth(s1_tok), json={"action": "APPROVE"}).status_code == 200

    # Wrong endpoint on LEND rejected
    assert client.post(f"/api/v1/resources/requests/{req_id}/complete", headers=_auth(s1_tok)).status_code == 400

    ret_resp = client.post(
        f"/api/v1/resources/requests/{req_id}/return",
        headers=_auth(s1_tok),
        json={"points": 9999, "user_id": 1},
    )
    assert ret_resp.status_code == 200
    ret_data = ret_resp.get_json()["data"]
    assert ret_data["request"]["status"] == "RETURNED"
    assert ret_data["reputation"]["awarded"] is True
    assert len(ret_data["reputation"]["points_events"]) == 2

    # EXCHANGE within 30 days: dual confirmation completes, cooldown skips points cleanly
    ex_id = client.post(
        "/api/v1/resources/",
        headers=_auth(s2_tok),
        json={"title": "DBMS Book", "description": "Trade", "category": "BOOKS", "condition": "GOOD", "preference": "EXCHANGE"},
    ).get_json()["data"]["listing"]["id"]
    ex_req = client.post(
        f"/api/v1/resources/{ex_id}/requests",
        headers=_auth(s1_tok),
        json={"message": "Swap for CN book"},
    ).get_json()["data"]["request"]["id"]
    client.post(f"/api/v1/resources/requests/{ex_req}/decide", headers=_auth(s2_tok), json={"action": "APPROVE"})

    assert client.post(f"/api/v1/resources/requests/{ex_req}/return", headers=_auth(s2_tok)).status_code == 400
    assert client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(outsider_tok)).status_code == 403

    c1 = client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(s2_tok))
    assert c1.status_code == 200
    assert c1.get_json()["data"]["completed"] is False
    assert client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(s2_tok)).status_code == 409

    c2 = client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(s1_tok))
    assert c2.status_code == 200
    c2_data = c2.get_json()["data"]
    assert c2_data["completed"] is True
    assert c2_data["request"]["status"] == "COMPLETED"
    assert c2_data["reputation"]["awarded"] is False
    assert c2_data["reputation"]["skipped_reason"] == "PAIR_COOLDOWN"

    # GIVE_AWAY: owner blocked (403), recipient confirms
    ga_id = client.post(
        "/api/v1/resources/",
        headers=_auth(s1_tok),
        json={"title": "Spare Notebook", "description": "Free", "category": "STATIONERY", "condition": "NEW", "preference": "GIVE_AWAY"},
    ).get_json()["data"]["listing"]["id"]
    ga_req = client.post(
        f"/api/v1/resources/{ga_id}/requests",
        headers=_auth(s2_tok),
        json={"message": "Would love this"},
    ).get_json()["data"]["request"]["id"]
    client.post(f"/api/v1/resources/requests/{ga_req}/decide", headers=_auth(s1_tok), json={"action": "APPROVE"})
    assert client.post(f"/api/v1/resources/requests/{ga_req}/complete", headers=_auth(s1_tok)).status_code == 403
    ga_ok = client.post(f"/api/v1/resources/requests/{ga_req}/complete", headers=_auth(s2_tok))
    assert ga_ok.status_code == 200
    assert ga_ok.get_json()["data"]["completed"] is True


def test_academic_resource_verify_api_and_strict_note_length(app, client, seed_users):
    with app.app_context():
        seed_reputation_defaults(commit=True)

    stu_tok = _login(client, seed_users["student_email"])
    hod_tok = _login(client, seed_users["hod_email"])
    adm_tok = _login(client, seed_users["admin_email"])

    upload = client.post(
        "/api/v1/academic-resources/",
        headers=_auth(stu_tok),
        data={
            "title": "DBMS Unit 1 Notes",
            "description": "Handwritten clean scan",
            "department_id": str(seed_users["department_id"]),
            "semester": "4",
            "subject_code": "CS402",
            "subject_name": "Database Systems",
            "resource_type": "NOTES",
            "file": (BytesIO(b"hello notes"), "dbms.txt"),
        },
        content_type="multipart/form-data",
    )
    assert upload.status_code == 201
    res_id = upload.get_json()["data"]["resource"]["id"]
    assert upload.get_json()["data"]["resource"]["is_verified"] is False

    # HOD blocked (403)
    assert client.post(f"/api/v1/academic-resources/{res_id}/verify", headers=_auth(hod_tok), json={"note": "ok"}).status_code == 403

    # Verification note > 500 chars MUST be rejected with 422 (no silent truncation)
    too_long = client.post(
        f"/api/v1/academic-resources/{res_id}/verify",
        headers=_auth(adm_tok),
        json={"note": "x" * 501},
    )
    assert too_long.status_code == 422

    # Valid Admin verify awards +20
    ok_verify = client.post(
        f"/api/v1/academic-resources/{res_id}/verify",
        headers=_auth(adm_tok),
        json={"note": "x" * 500},
    )
    assert ok_verify.status_code == 200
    assert ok_verify.get_json()["data"]["reputation_awarded"] is True
    assert ok_verify.get_json()["data"]["resource"]["is_verified"] is True
    assert len(ok_verify.get_json()["data"]["resource"]["verification_note"]) == 500

    # Double verify while already verified -> 409
    assert client.post(f"/api/v1/academic-resources/{res_id}/verify", headers=_auth(adm_tok), json={}).status_code == 409

    # Edit resets verification without revoking; re-verify returns reputation_awarded: false
    edit_resp = client.patch(
        f"/api/v1/academic-resources/{res_id}",
        headers=_auth(stu_tok),
        json={"title": "DBMS Unit 1 Notes v2"},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.get_json()["data"]["resource"]["is_verified"] is False

    reverify = client.post(f"/api/v1/academic-resources/{res_id}/verify", headers=_auth(adm_tok), json={})
    assert reverify.status_code == 200
    assert reverify.get_json()["data"]["reputation_awarded"] is False

    with app.app_context():
        assert ContributionEvent.query.filter_by(source_entity_type="academic_resource", source_entity_id=res_id).count() == 1


def test_reputation_hardening_json_validation_and_date_boundary(app, client, seed_users):
    from datetime import datetime, timezone

    with app.app_context():
        seed_reputation_defaults(commit=True)
        stu_id = User.query.filter_by(email=seed_users["student_email"]).first().id

    stu_tok = _login(client, seed_users["student_email"])
    adm_tok = _login(client, seed_users["admin_email"])

    # Create a real manual award and an academic resource for revoke/reinstate/verify checks
    ok_award = client.post(
        "/api/v1/reputation/admin/awards",
        headers=_auth(adm_tok),
        json={
            "user_id": stu_id,
            "points": 10,
            "summary": "S" * 255,
            "reason": "Exact 255-char summary allowed",
        },
    )
    assert ok_award.status_code == 201
    event_id = ok_award.get_json()["data"]["contribution"]["id"]

    upload = client.post(
        "/api/v1/academic-resources/",
        headers=_auth(stu_tok),
        data={
            "title": "Hardening Notes",
            "description": "Validation check",
            "department_id": str(seed_users["department_id"]),
            "semester": "4",
            "subject_name": "Networks",
            "resource_type": "NOTES",
            "file": (BytesIO(b"notes body"), "net.txt"),
        },
        content_type="multipart/form-data",
    )
    assert upload.status_code == 201
    res_id = upload.get_json()["data"]["resource"]["id"]

    # Array JSON payloads rejected with 422
    for path in (
        "/api/v1/reputation/admin/awards",
        f"/api/v1/reputation/admin/contributions/{event_id}/revoke",
        f"/api/v1/reputation/admin/contributions/{event_id}/reinstate",
        f"/api/v1/academic-resources/{res_id}/verify",
    ):
        resp = client.post(path, headers=_auth(adm_tok), json=["not", "an", "object"])
        assert resp.status_code == 422, f"{path} returned {resp.status_code}"

    # Non-string summary and reason rejected with 422
    for bad_val in (123, ["x"], {"k": "v"}):
        assert client.post(
            "/api/v1/reputation/admin/awards",
            headers=_auth(adm_tok),
            json={"user_id": stu_id, "points": 10, "summary": bad_val, "reason": "ok"},
        ).status_code == 422
        assert client.post(
            "/api/v1/reputation/admin/awards",
            headers=_auth(adm_tok),
            json={"user_id": stu_id, "points": 10, "summary": "ok", "reason": bad_val},
        ).status_code == 422
        assert client.post(
            f"/api/v1/reputation/admin/contributions/{event_id}/revoke",
            headers=_auth(adm_tok),
            json={"reason": bad_val},
        ).status_code == 422
        assert client.post(
            f"/api/v1/reputation/admin/contributions/{event_id}/reinstate",
            headers=_auth(adm_tok),
            json={"reason": bad_val},
        ).status_code == 422

    # Non-string verification note rejected with 422
    for bad_note in (123, ["x"], {"k": "v"}):
        assert client.post(
            f"/api/v1/academic-resources/{res_id}/verify",
            headers=_auth(adm_tok),
            json={"note": bad_note},
        ).status_code == 422

    # Manual summary > 255 characters rejected with 422 (no silent truncation)
    assert client.post(
        "/api/v1/reputation/admin/awards",
        headers=_auth(adm_tok),
        json={"user_id": stu_id, "points": 10, "summary": "S" * 256, "reason": "Too long"},
    ).status_code == 422

    # Half-open date_to boundary excludes exact midnight (00:00:00) of the next day
    target_day = date(2026, 12, 10)
    next_day = target_day + timedelta(days=1)
    with app.app_context():
        e_in = ContributionEvent(
            user_id=stu_id,
            rule_code="ADMIN_MANUAL_AWARD",
            module="ADMIN",
            points_awarded=5,
            source_entity_type="admin_manual",
            source_entity_id=None,
            summary="Included end of day",
            created_at=datetime(2026, 12, 10, 23, 59, 59, tzinfo=timezone.utc),
        )
        e_out = ContributionEvent(
            user_id=stu_id,
            rule_code="ADMIN_MANUAL_AWARD",
            module="ADMIN",
            points_awarded=5,
            source_entity_type="admin_manual",
            source_entity_id=None,
            summary="Excluded next midnight",
            created_at=datetime(2026, 12, 11, 0, 0, 0, tzinfo=timezone.utc),
        )
        db.session.add_all([e_in, e_out])
        db.session.commit()

    filtered = client.get(
        f"/api/v1/reputation/admin/contributions?date_from={target_day.isoformat()}&date_to={target_day.isoformat()}",
        headers=_auth(adm_tok),
    )
    assert filtered.status_code == 200
    summaries = [r["summary"] for r in filtered.get_json()["data"]["contributions"]]
    assert summaries == ["Included end of day"]

    next_only = client.get(
        f"/api/v1/reputation/admin/contributions?date_from={next_day.isoformat()}&date_to={next_day.isoformat()}",
        headers=_auth(adm_tok),
    )
    assert next_only.status_code == 200
    assert [r["summary"] for r in next_only.get_json()["data"]["contributions"]] == [
        "Excluded next midnight"
    ]
