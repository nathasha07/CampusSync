"""Phase 16 Step 1 tests for core notification hardening, validation, and pagination."""

from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import (
    Bulletin,
    BulletinStatus,
    BulletinType,
    Department,
    FacultyDesignation,
    FacultyProfile,
    NoticeDetail,
    NoticePriority,
    Notification,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.services.notification_service import (
    create_notifications_for_users,
    notify_bulletin_published,
    validate_notification_link_path,
)
from app.utils.errors import APIError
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


def test_notifications_auth_isolation_mark_read_and_read_all(app, client, seed_users):
    # Unauthenticated access returns 401
    assert client.get("/api/v1/notifications/").status_code == 401
    assert client.post("/api/v1/notifications/1/read").status_code == 401
    assert client.post("/api/v1/notifications/read-all").status_code == 401

    with app.app_context():
        stu = User.query.filter_by(email=seed_users["student_email"]).first()
        hod = User.query.filter_by(email=seed_users["hod_email"]).first()

        n_stu_1 = Notification(
            user_id=stu.id,
            category="COMPLAINT",
            title="Student Complaint Alert",
            message="Status updated",
            link_path="/complaints",
        )
        n_stu_2 = Notification(
            user_id=stu.id,
            category="NOTICE",
            title="Student Notice",
            message="Important notice",
            link_path="/bulletin",
        )
        n_hod = Notification(
            user_id=hod.id,
            category="SERVICE_BOOKING",
            title="HOD Request",
            message="New request awaiting review",
            link_path="/services",
        )
        db.session.add_all([n_stu_1, n_stu_2, n_hod])
        db.session.commit()
        n_stu_1_id = n_stu_1.id
        n_hod_id = n_hod.id

    stu_tok = _login(client, seed_users["student_email"])
    hod_tok = _login(client, seed_users["hod_email"])

    # Users see only their own notifications
    stu_data = client.get("/api/v1/notifications/", headers=_auth(stu_tok)).get_json()["data"]
    assert stu_data["unread_count"] == 2
    assert {n["title"] for n in stu_data["notifications"]} == {
        "Student Complaint Alert",
        "Student Notice",
    }

    # Cross-user mark-as-read returns 404
    assert (
        client.post(f"/api/v1/notifications/{n_hod_id}/read", headers=_auth(stu_tok)).status_code
        == 404
    )

    # Mark one own notification read
    ok_read = client.post(f"/api/v1/notifications/{n_stu_1_id}/read", headers=_auth(stu_tok))
    assert ok_read.status_code == 200
    assert ok_read.get_json()["data"]["notification"]["is_read"] is True

    # Mark-all-read only affects the authenticated user
    read_all = client.post("/api/v1/notifications/read-all", headers=_auth(stu_tok))
    assert read_all.status_code == 200
    assert read_all.get_json()["data"]["marked_count"] == 1

    hod_data = client.get("/api/v1/notifications/", headers=_auth(hod_tok)).get_json()["data"]
    assert hod_data["unread_count"] == 1
    assert hod_data["notifications"][0]["is_read"] is False


def test_notifications_pagination_category_filters_and_validation(app, client, seed_users):
    base_time = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
    with app.app_context():
        stu = User.query.filter_by(email=seed_users["student_email"]).first()
        rows = []
        # Create 25 notifications across 3 categories (newest first when queried)
        for i in range(25):
            cat = "COMPLAINT" if i % 3 == 0 else ("NOTICE" if i % 3 == 1 else "EVENT")
            rows.append(
                Notification(
                    user_id=stu.id,
                    category=cat,
                    title=f"Alert #{i}",
                    message=f"Body #{i}",
                    link_path="/bulletin",
                    is_read=(i % 2 == 0),  # 13 read (even 0..24), 12 unread (odd 1..23)
                    created_at=base_time + timedelta(minutes=i),
                )
            )
        db.session.add_all(rows)
        db.session.commit()

    stu_tok = _login(client, seed_users["student_email"])

    # Defaults: page=1, per_page=20, newest first
    default_resp = client.get("/api/v1/notifications/", headers=_auth(stu_tok))
    assert default_resp.status_code == 200
    d = default_resp.get_json()["data"]
    assert len(d["notifications"]) == 20
    assert d["notifications"][0]["title"] == "Alert #24"
    assert d["unread_count"] == 12
    assert d["pagination"] == {"page": 1, "per_page": 20, "total": 25, "total_pages": 2}
    assert d["categories"] == ["COMPLAINT", "EVENT", "NOTICE"]

    # Custom page & per_page (page 2 returns remaining 5)
    p2 = client.get("/api/v1/notifications/?page=2&per_page=20", headers=_auth(stu_tok)).get_json()["data"]
    assert len(p2["notifications"]) == 5
    assert p2["notifications"][0]["title"] == "Alert #4"
    assert p2["unread_count"] == 12

    # Out-of-range valid page safely returns empty list
    empty_p = client.get("/api/v1/notifications/?page=99&per_page=10", headers=_auth(stu_tok)).get_json()["data"]
    assert empty_p["notifications"] == []
    assert empty_p["pagination"] == {"page": 99, "per_page": 10, "total": 25, "total_pages": 3}
    assert empty_p["unread_count"] == 12

    # Category filter + independent global unread_count
    cat_resp = client.get("/api/v1/notifications/?category=notice", headers=_auth(stu_tok)).get_json()["data"]
    assert all(n["category"] == "NOTICE" for n in cat_resp["notifications"])
    assert cat_resp["pagination"]["total"] == 8  # indices 1,4,7,10,13,16,19,22
    assert cat_resp["unread_count"] == 12  # global unread unaffected by category filter

    # Combined category + unread_only filter
    combo = client.get(
        "/api/v1/notifications/?category=NOTICE&unread_only=true&per_page=2&page=1",
        headers=_auth(stu_tok),
    ).get_json()["data"]
    assert len(combo["notifications"]) == 2
    assert all(n["category"] == "NOTICE" and n["is_read"] is False for n in combo["notifications"])
    assert combo["pagination"]["total"] == 4  # odd indices: 1,7,13,19
    assert combo["pagination"]["total_pages"] == 2
    assert combo["unread_count"] == 12

    # Invalid pagination values -> 422
    for bad_qs in (
        "?page=0",
        "?page=-1",
        "?page=abc",
        "?page=1.5",
        "?per_page=0",
        "?per_page=-5",
        "?per_page=51",
        "?per_page=xyz",
    ):
        resp = client.get(f"/api/v1/notifications/{bad_qs}", headers=_auth(stu_tok))
        assert resp.status_code == 422, f"{bad_qs} returned {resp.status_code}"


def test_create_notifications_recipients_dedup_inactive_and_rollback(app, seed_users):
    with app.app_context():
        active_stu = User.query.filter_by(email=seed_users["student_email"]).first()
        inactive_stu = User(
            email="inactive.notif@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=False,
            must_change_password=False,
        )
        db.session.add(inactive_stu)
        db.session.commit()

        # Duplicate active ID, inactive ID, and nonexistent IDs
        staged = create_notifications_for_users(
            [active_stu.id, active_stu.id, inactive_stu.id, 999999, -5, 0],
            category="TEST",
            title="Recipient Guard Test",
            message="Checking dedup and active filtering",
            link_path="/profile",
        )
        assert staged == 1
        db.session.commit()

        matches = Notification.query.filter_by(category="TEST").all()
        assert len(matches) == 1
        assert matches[0].user_id == active_stu.id

        # Rollback behavior preserved (helper does not commit)
        staged_rb = create_notifications_for_users(
            [active_stu.id],
            category="ROLLBACK_TEST",
            title="Should Roll Back",
            message="Never persisted",
            link_path=None,
        )
        assert staged_rb == 1
        db.session.rollback()
        assert Notification.query.filter_by(category="ROLLBACK_TEST").count() == 0


def test_link_path_validation_accepts_safe_and_rejects_unsafe(app, seed_users):
    # Safe paths and None accepted
    assert validate_notification_link_path(None) is None
    assert validate_notification_link_path("") is None
    assert validate_notification_link_path("/bulletin") == "/bulletin"
    assert validate_notification_link_path("/services?tab=mine") == "/services?tab=mine"

    # Unsafe paths strictly rejected with 422
    for unsafe in (
        "//evil.com/path",
        "https://evil.com/phish",
        "http://evil.com",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "relative/no-leading-slash",
        "/bad\\backslash",
        "/ctrl\nnewline",
        "/" + ("a" * 205),
    ):
        with pytest.raises(APIError) as exc_info:
            validate_notification_link_path(unsafe)
        assert exc_info.value.status_code == 422, f"Expected 422 for {unsafe!r}"

    # Rejects unsafe link when staging notifications
    with app.app_context():
        stu = User.query.filter_by(email=seed_users["student_email"]).first()
        with pytest.raises(APIError) as exc_info:
            create_notifications_for_users(
                [stu.id],
                category="TEST",
                title="Bad link",
                message="Should fail",
                link_path="https://evil.example",
            )
        assert exc_info.value.status_code == 422


def test_department_bulletin_notifications_exclude_inactive_members(app, seed_users):
    with app.app_context():
        dept_id = seed_users["department_id"]
        other_dept = Department(code="ECE", name="Electronics")
        db.session.add(other_dept)
        db.session.flush()

        active_stu = User.query.filter_by(email=seed_users["student_email"]).first()
        active_lecturer = User.query.filter_by(email=seed_users["lecturer_email"]).first()
        author_hod = User.query.filter_by(email=seed_users["hod_email"]).first()

        # Inactive student in SAME department
        inact_stu = User(
            email="inactive.dept.stu@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=False,
            must_change_password=False,
        )
        db.session.add(inact_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=inact_stu.id, full_name="Inactive Dept Stu"))
        db.session.add(
            StudentProfile(
                user_id=inact_stu.id,
                student_id="INACT-DEPT-01",
                department_id=dept_id,
                semester=4,
                admission_year=2024,
            )
        )

        # Inactive faculty in SAME department
        inact_fac = User(
            email="inactive.dept.fac@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.FACULTY,
            is_active=False,
            must_change_password=False,
        )
        db.session.add(inact_fac)
        db.session.flush()
        db.session.add(UserProfile(user_id=inact_fac.id, full_name="Inactive Dept Fac"))
        db.session.add(
            FacultyProfile(
                user_id=inact_fac.id,
                faculty_id="INACT-FAC-01",
                department_id=dept_id,
                designation=FacultyDesignation.LECTURER,
            )
        )

        # Active student in OTHER department (must NOT receive)
        other_stu = User(
            email="ece.stu@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_stu.id, full_name="ECE Student"))
        db.session.add(
            StudentProfile(
                user_id=other_stu.id,
                student_id="ECE-001",
                department_id=other_dept.id,
                semester=4,
                admission_year=2024,
            )
        )

        bulletin = Bulletin(
            content_type=BulletinType.NOTICE,
            title="CSE Lab Schedule",
            description="Updated timetable for CSE department.",
            category="ACADEMIC",
            author_id=author_hod.id,
            department_id=dept_id,
            target_audience="DEPARTMENT",
            published_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            status=BulletinStatus.PUBLISHED,
        )
        db.session.add(bulletin)
        db.session.flush()
        db.session.add(
            NoticeDetail(bulletin_id=bulletin.id, priority=NoticePriority.IMPORTANT, is_pinned=False)
        )
        db.session.flush()

        count = notify_bulletin_published(bulletin)
        db.session.commit()

        recipient_ids = {
            uid
            for (uid,) in db.session.query(Notification.user_id)
            .filter_by(category="NOTICE", title="[IMPORTANT] CSE Lab Schedule")
            .all()
        }
        assert active_stu.id in recipient_ids
        assert active_lecturer.id in recipient_ids
        assert author_hod.id not in recipient_ids
        assert inact_stu.id not in recipient_ids
        assert inact_fac.id not in recipient_ids
        assert other_stu.id not in recipient_ids
        assert count == len(recipient_ids)


def test_resource_exchange_notifications_all_triggers(app, client, seed_users):
    owner_tok = _login(client, seed_users["student_email"])
    req1_tok = _login(client, seed_users["lecturer_email"])
    req2_tok = _login(client, seed_users["hod_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    def _notifs(tok: str, category: str = "RESOURCE_EXCHANGE") -> list[dict]:
        resp = client.get(
            f"/api/v1/notifications/?category={category}&per_page=50", headers=_auth(tok)
        )
        assert resp.status_code == 200
        return resp.get_json()["data"]["notifications"]

    # 1. LEND: request submitted -> approve (+ competing auto-reject) -> return
    l_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Logic Analyzer",
            "description": "8-channel",
            "category": "LAB_EQUIPMENT",
            "condition": "GOOD",
            "preference": "LEND",
        },
    ).get_json()["data"]["listing"]["id"]
    r1_id = client.post(
        f"/api/v1/resources/{l_id}/requests",
        headers=_auth(req1_tok),
        json={"message": "Need for lab"},
    ).get_json()["data"]["request"]["id"]
    assert any("New Resource Request: Logic Analyzer" in n["title"] for n in _notifs(owner_tok))

    r2_id = client.post(
        f"/api/v1/resources/{l_id}/requests",
        headers=_auth(req2_tok),
        json={"message": "Backup request"},
    ).get_json()["data"]["request"]["id"]

    # Approve r1 -> r1 notified approved, r2 notified declined, owner NOT notified of own approval
    assert client.post(
        f"/api/v1/resources/requests/{r1_id}/decide",
        headers=_auth(owner_tok),
        json={"action": "APPROVE"},
    ).status_code == 200
    assert any("Request Approved: Logic Analyzer" in n["title"] for n in _notifs(req1_tok))
    assert any("Request Declined: Logic Analyzer" in n["title"] for n in _notifs(req2_tok))
    assert not any("Request Approved: Logic Analyzer" in n["title"] for n in _notifs(owner_tok))
    assert r2_id != r1_id

    # Mark returned -> borrower notified
    assert client.post(f"/api/v1/resources/requests/{r1_id}/return", headers=_auth(owner_tok)).status_code == 200
    assert any("Return Confirmed: Logic Analyzer" in n["title"] for n in _notifs(req1_tok))

    # 2. EXCHANGE: dual confirmation notifies counterparty on each step
    ex_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Signals Book",
            "description": "Swap",
            "category": "BOOKS",
            "condition": "GOOD",
            "preference": "EXCHANGE",
        },
    ).get_json()["data"]["listing"]["id"]
    ex_req = client.post(
        f"/api/v1/resources/{ex_id}/requests",
        headers=_auth(req1_tok),
        json={"message": "Want to swap"},
    ).get_json()["data"]["request"]["id"]
    client.post(f"/api/v1/resources/requests/{ex_req}/decide", headers=_auth(owner_tok), json={"action": "APPROVE"})
    client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(owner_tok))
    assert any("Confirmation Needed: Signals Book" in n["title"] for n in _notifs(req1_tok))
    client.post(f"/api/v1/resources/requests/{ex_req}/complete", headers=_auth(req1_tok))
    assert any("Completed: Signals Book" in n["title"] for n in _notifs(owner_tok))

    # 3. Cancel + Report + Moderate + Resolve Report
    ga_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Drafting Kit",
            "description": "Free",
            "category": "STATIONERY",
            "condition": "GOOD",
            "preference": "GIVE_AWAY",
        },
    ).get_json()["data"]["listing"]["id"]
    c_req = client.post(
        f"/api/v1/resources/{ga_id}/requests",
        headers=_auth(req2_tok),
        json={"message": "Need kit"},
    ).get_json()["data"]["request"]["id"]
    client.post(f"/api/v1/resources/requests/{c_req}/cancel", headers=_auth(req2_tok))
    assert any("Request Cancelled: Drafting Kit" in n["title"] for n in _notifs(owner_tok))

    rep_id = client.post(
        f"/api/v1/resources/{ga_id}/report",
        headers=_auth(req2_tok),
        json={"reason": "Suspicious text"},
    ).get_json()["data"]["report"]["id"]
    assert any("Resource Reported: Drafting Kit" in n["title"] for n in _notifs(admin_tok))

    client.post(
        f"/api/v1/resources/admin/{ga_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "UNAVAILABLE", "moderation_note": "Under review"},
    )
    assert any("Listing Unavailable: Drafting Kit" in n["title"] for n in _notifs(owner_tok))

    client.post(
        f"/api/v1/resources/admin/reports/{rep_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "RESOLVED", "resolution_note": "Handled", "remove_listing": True},
    )
    assert any("Report Resolved: Drafting Kit" in n["title"] for n in _notifs(req2_tok))
    assert any("Listing Removed: Drafting Kit" in n["title"] for n in _notifs(owner_tok))


def test_lost_found_notifications_and_message_privacy(app, client, seed_users):
    from datetime import date

    reporter_tok = _login(client, seed_users["student_email"])
    claimant_tok = _login(client, seed_users["lecturer_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    def _notifs(tok: str) -> list[dict]:
        return client.get(
            "/api/v1/notifications/?category=LOST_FOUND&per_page=50", headers=_auth(tok)
        ).get_json()["data"]["notifications"]

    item_id = client.post(
        "/api/v1/lost-found/",
        headers=_auth(reporter_tok),
        json={
            "report_type": "FOUND",
            "item_name": "Graphing Calculator",
            "description": "Found in room 204",
            "category": "ELECTRONICS",
            "incident_date": date.today().isoformat(),
            "location_hint": "Room 204",
            "verification_prompt": "What sticker is on the back?",
        },
    ).get_json()["data"]["item"]["id"]

    # Submit claim -> reporter notified, verification answer NEVER leaked
    claim_id = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(claimant_tok),
        json={"verification_answer": "SECRET_STICKER_CODE_987"},
    ).get_json()["data"]["claim"]["id"]
    rep_notifs = _notifs(reporter_tok)
    assert any("New Claim: Graphing Calculator" in n["title"] for n in rep_notifs)
    assert all("SECRET_STICKER_CODE_987" not in n["message"] for n in rep_notifs)

    # Participant message -> other participant notified, message body NEVER leaked
    client.post(
        f"/api/v1/lost-found/claims/{claim_id}/messages",
        headers=_auth(claimant_tok),
        json={"body": "PRIVATE_MEETUP_PHONE_5550199"},
    )
    rep_notifs_after = _notifs(reporter_tok)
    assert any("New Message: Graphing Calculator" in n["title"] for n in rep_notifs_after)
    assert all("PRIVATE_MEETUP_PHONE_5550199" not in n["message"] for n in rep_notifs_after)
    assert all("New Message: Graphing Calculator" not in n["title"] for n in _notifs(claimant_tok))

    # Decide claim VERIFY -> claimant notified
    client.post(
        f"/api/v1/lost-found/claims/{claim_id}/decide",
        headers=_auth(reporter_tok),
        json={"action": "VERIFY", "decision_note": "Looks right"},
    )
    assert any("Claim Approved: Graphing Calculator" in n["title"] for n in _notifs(claimant_tok))

    # Flag suspicious -> admins notified
    client.post(
        f"/api/v1/lost-found/claims/{claim_id}/flag",
        headers=_auth(reporter_tok),
        json={"reason": "Mismatched serial"},
    )
    assert any("Suspicious Claim Flagged: Graphing Calculator" in n["title"] for n in _notifs(admin_tok))

    # Resolve dispute -> both participants notified
    resp_disp = client.post(
        f"/api/v1/lost-found/admin/disputes/{claim_id}/resolve",
        headers=_auth(admin_tok),
        json={"action": "RESTORE_OPEN", "note": "Verified by security"},
    )
    assert resp_disp.status_code == 200
    assert any("Dispute Resolved: Graphing Calculator" in n["title"] for n in _notifs(reporter_tok))
    assert any("Dispute Resolved: Graphing Calculator" in n["title"] for n in _notifs(claimant_tok))

    # Resolve claim -> claimant notified (re-verify first since RESTORE_OPEN resets to PENDING)
    client.post(
        f"/api/v1/lost-found/claims/{claim_id}/decide",
        headers=_auth(reporter_tok),
        json={"action": "VERIFY"},
    )
    res_ok = client.post(f"/api/v1/lost-found/claims/{claim_id}/resolve", headers=_auth(reporter_tok))
    assert res_ok.status_code == 200
    assert any("Item Resolved: Graphing Calculator" in n["title"] for n in _notifs(claimant_tok))


def test_ride_sharing_and_bulletin_update_notifications(app, client, seed_users):
    from datetime import date

    owner_tok = _login(client, seed_users["hod_email"])
    pass_tok = _login(client, seed_users["student_email"])
    fac_tok = _login(client, seed_users["lecturer_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    def _notifs(tok: str, cat: str) -> list[dict]:
        return client.get(
            f"/api/v1/notifications/?category={cat}&per_page=50", headers=_auth(tok)
        ).get_json()["data"]["notifications"]

    # Ride Sharing: seed Ride directly to avoid external OSM HTTP dependency
    from app.models.ride import Ride, RideStatus
    from datetime import time as dt_time

    with app.app_context():
        owner = User.query.filter_by(email=seed_users["hod_email"]).first()
        ride = Ride(
            owner_id=owner.id,
            pickup_name="Campus Gate",
            pickup_lat=11.0,
            pickup_lng=75.0,
            destination_name="Railway Station",
            destination_lat=11.2,
            destination_lng=75.2,
            departure_date=date.today() + timedelta(days=2),
            departure_time=dt_time(17, 30),
            vehicle_details="Sedan",
            total_seats=3,
            available_seats=3,
            status=RideStatus.ACTIVE,
        )
        db.session.add(ride)
        db.session.commit()
        ride_id = ride.id

    # Request seat -> owner notified
    req1 = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(pass_tok),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    assert any("New Seat Request: Railway Station" in n["title"] for n in _notifs(owner_tok, "RIDE_SHARING"))

    # Approve -> passenger notified
    client.post(
        f"/api/v1/rides/requests/{req1}/decide",
        headers=_auth(owner_tok),
        json={"action": "APPROVE"},
    )
    assert any("Seat Request Approved: Railway Station" in n["title"] for n in _notifs(pass_tok, "RIDE_SHARING"))

    # Second passenger requests & cancels -> owner notified
    req2 = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(fac_tok),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    client.post(f"/api/v1/rides/requests/{req2}/cancel", headers=_auth(fac_tok))
    assert any("Seat Request Cancelled: Railway Station" in n["title"] for n in _notifs(owner_tok, "RIDE_SHARING"))

    # Ride completed -> approved passenger notified
    assert client.post(
        f"/api/v1/rides/{ride_id}/status",
        headers=_auth(owner_tok),
        json={"status": "COMPLETED"},
    ).status_code == 200
    assert any("Ride Completed: Railway Station" in n["title"] for n in _notifs(pass_tok, "RIDE_SHARING"))

    # Separate ride cancelled -> affected passenger notified; removed by admin -> owner notified
    with app.app_context():
        owner = User.query.filter_by(email=seed_users["hod_email"]).first()
        ride2 = Ride(
            owner_id=owner.id,
            pickup_name="Main Gate",
            pickup_lat=11.0,
            pickup_lng=75.0,
            destination_name="Airport",
            destination_lat=11.3,
            destination_lng=75.3,
            departure_date=date.today() + timedelta(days=3),
            departure_time=dt_time(8, 0),
            vehicle_details="SUV",
            total_seats=3,
            available_seats=3,
            status=RideStatus.ACTIVE,
        )
        db.session.add(ride2)
        db.session.commit()
        ride2_id = ride2.id

    client.post(
        f"/api/v1/rides/{ride2_id}/requests",
        headers=_auth(pass_tok),
        json={"seats_requested": 1},
    )
    assert client.post(
        f"/api/v1/rides/admin/{ride2_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "REMOVED", "moderation_note": "Policy review"},
    ).status_code == 200
    assert any("Ride Removed: Airport" in n["title"] for n in _notifs(pass_tok, "RIDE_SHARING"))
    assert any("Ride Removed: Airport" in n["title"] for n in _notifs(owner_tok, "RIDE_SHARING"))

    # Bulletin: NORMAL notice emits 0 notifications; escalating NORMAL -> URGENT notifies audience ONCE
    bl_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(owner_tok),
        json={
            "content_type": "NOTICE",
            "title": "Exam Hall Notice",
            "description": "Seating details",
            "category": "ACADEMIC",
            "target_audience": "STUDENTS",
            "priority": "NORMAL",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    assert not any("Exam Hall Notice" in n["title"] for n in _notifs(pass_tok, "NOTICE"))
    assert not any("Exam Hall Notice" in n["title"] for n in _notifs(fac_tok, "NOTICE"))

    # Escalate to URGENT -> students notified, faculty excluded, author excluded
    client.patch(
        f"/api/v1/bulletins/{bl_id}",
        headers=_auth(owner_tok),
        json={"priority": "URGENT"},
    )
    assert sum(1 for n in _notifs(pass_tok, "NOTICE") if "[URGENT] Exam Hall Notice" in n["title"]) == 1
    assert not any("Exam Hall Notice" in n["title"] for n in _notifs(fac_tok, "NOTICE"))
    assert not any("Exam Hall Notice" in n["title"] for n in _notifs(owner_tok, "NOTICE"))

    # Saving URGENT again does NOT duplicate notification
    client.patch(
        f"/api/v1/bulletins/{bl_id}",
        headers=_auth(owner_tok),
        json={"priority": "URGENT", "title": "Exam Hall Notice"},
    )
    assert sum(1 for n in _notifs(pass_tok, "NOTICE") if "[URGENT] Exam Hall Notice" in n["title"]) == 1

    # Cancel published notice -> students notified of cancellation
    client.patch(
        f"/api/v1/bulletins/{bl_id}",
        headers=_auth(admin_tok),
        json={"status": "CANCELLED", "moderation_note": "Rescheduled"},
    )
    assert any("Notice Cancelled: Exam Hall Notice" in n["title"] for n in _notifs(pass_tok, "NOTICE"))
    assert not any("Notice Cancelled: Exam Hall Notice" in n["title"] for n in _notifs(fac_tok, "NOTICE"))


def test_notification_failure_rolls_back_workflow_atomically(app, client, seed_users, monkeypatch):
    from app.services import resource_service

    owner_tok = _login(client, seed_users["student_email"])
    req_tok = _login(client, seed_users["lecturer_email"])

    listing_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Atomic Test Book",
            "description": "Should roll back cleanly",
            "category": "BOOKS",
            "condition": "GOOD",
            "preference": "LEND",
        },
    ).get_json()["data"]["listing"]["id"]

    def _boom(*args, **kwargs):
        raise APIError("Simulated notification failure", status_code=422, code="VALIDATION_ERROR")

    monkeypatch.setattr(resource_service, "create_notifications_for_users", _boom)

    resp = client.post(
        f"/api/v1/resources/{listing_id}/requests",
        headers=_auth(req_tok),
        json={"message": "Should not persist"},
    )
    assert resp.status_code == 422

    # Underlying resource request must NOT be persisted
    from app.models.resource import ResourceRequest

    with app.app_context():
        assert ResourceRequest.query.filter_by(listing_id=listing_id).count() == 0



def test_bulletin_actor_exclusion_department_transitions_and_guards(app, client, seed_users):
    from app.services.notification_service import _resolve_bulletin_recipient_ids

    hod_tok = _login(client, seed_users["hod_email"])
    stu_tok = _login(client, seed_users["student_email"])
    fac_tok = _login(client, seed_users["lecturer_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    def _rows(tok: str, category: str) -> list[dict]:
        resp = client.get(
            f"/api/v1/notifications/?category={category}&per_page=50", headers=_auth(tok)
        )
        assert resp.status_code == 200
        return resp.get_json()["data"]["notifications"]

    with app.app_context():
        dept_id = seed_users["department_id"]
        other_dept = Department(code="MECH", name="Mechanical")
        db.session.add(other_dept)
        db.session.flush()

        # Inactive user in target dept
        inact = User(
            email="inactive.cse.b2@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=False,
            must_change_password=False,
        )
        db.session.add(inact)
        db.session.flush()
        db.session.add(UserProfile(user_id=inact.id, full_name="Inactive CSE"))
        db.session.add(
            StudentProfile(
                user_id=inact.id,
                student_id="INACT-B2-01",
                department_id=dept_id,
                semester=4,
                admission_year=2024,
            )
        )

        # Active user in OTHER dept
        other_stu = User(
            email="mech.stu@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_stu.id, full_name="Mech Student"))
        db.session.add(
            StudentProfile(
                user_id=other_stu.id,
                student_id="MECH-001",
                department_id=other_dept.id,
                semester=4,
                admission_year=2024,
            )
        )

        # Malformed DEPARTMENT notice with department_id=None must return [] (never campus-wide)
        orphan_notice = Bulletin(
            content_type=BulletinType.NOTICE,
            title="Orphan Dept Notice",
            description="Missing dept id",
            category="ACADEMIC",
            author_id=User.query.filter_by(email=seed_users["hod_email"]).first().id,
            department_id=None,
            target_audience="DEPARTMENT",
            status=BulletinStatus.PUBLISHED,
            expires_at=datetime.now(timezone.utc) + timedelta(days=2),
        )
        assert _resolve_bulletin_recipient_ids(orphan_notice) == []
        db.session.commit()
        inact_id = inact.id
        other_stu_id = other_stu.id
        admin_id = User.query.filter_by(email=seed_users["admin_email"]).first().id
        hod_id = User.query.filter_by(email=seed_users["hod_email"]).first().id
        stu_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        temp_stu_id = User.query.filter_by(email="tempstudent@campus.edu").first().id
        fac_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id

    # 1. Admin publishes HOD's IMPORTANT DRAFT -> Admin excluded; active audience incl. HOD notified
    draft_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "NOTICE",
            "title": "Admin Published Draft",
            "description": "Draft ready for review",
            "category": "GENERAL",
            "target_audience": "ALL",
            "priority": "IMPORTANT",
            "status": "DRAFT",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    with app.app_context():
        assert Notification.query.filter_by(title="[IMPORTANT] Admin Published Draft").count() == 0

    pub_resp = client.patch(
        f"/api/v1/bulletins/{draft_id}",
        headers=_auth(admin_tok),
        json={"status": "PUBLISHED"},
    )
    assert pub_resp.status_code == 200
    with app.app_context():
        pub_notifs = Notification.query.filter_by(title="[IMPORTANT] Admin Published Draft").all()
        recipient_ids = {n.user_id for n in pub_notifs}
        assert len(pub_notifs) == len(recipient_ids)
        assert admin_id not in recipient_ids
        assert inact_id not in recipient_ids
        assert {hod_id, stu_id, fac_id, other_stu_id}.issubset(recipient_ids)
        assert all(n.category == "NOTICE" and n.link_path == "/bulletin" for n in pub_notifs)
        assert all(n.message == "Draft ready for review" for n in pub_notifs)

    # 2. DRAFT -> URGENT (stays DRAFT) and DRAFT -> CANCELLED emit 0 notifications
    d2_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "NOTICE",
            "title": "Never Published Draft",
            "description": "Internal draft",
            "category": "GENERAL",
            "target_audience": "ALL",
            "priority": "NORMAL",
            "status": "DRAFT",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    assert client.patch(
        f"/api/v1/bulletins/{d2_id}", headers=_auth(hod_tok), json={"priority": "URGENT"}
    ).status_code == 200
    assert client.patch(
        f"/api/v1/bulletins/{d2_id}", headers=_auth(hod_tok), json={"status": "CANCELLED"}
    ).status_code == 200
    with app.app_context():
        assert (
            Notification.query.filter(Notification.title.contains("Never Published Draft")).count()
            == 0
        )

    # 3. ARCHIVED -> CANCELLED emits 0 notifications even when published_at is set
    arch_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "NOTICE",
            "title": "Archived Notice Test",
            "description": "Old notice",
            "category": "GENERAL",
            "target_audience": "ALL",
            "priority": "NORMAL",
            "status": "PUBLISHED",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    assert client.patch(
        f"/api/v1/bulletins/{arch_id}", headers=_auth(admin_tok), json={"status": "ARCHIVED"}
    ).status_code == 200
    assert client.patch(
        f"/api/v1/bulletins/{arch_id}",
        headers=_auth(admin_tok),
        json={"status": "CANCELLED", "moderation_note": "Cleanup"},
    ).status_code == 200
    with app.app_context():
        assert (
            Notification.query.filter(Notification.title.contains("Archived Notice Test")).count()
            == 0
        )

    # 4. DEPARTMENT notice escalation & cancellation exclude inactive, other-dept, and actor
    dept_notice_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "NOTICE",
            "title": "CSE Viva Schedule",
            "description": "Room 301 at 10am",
            "category": "ACADEMIC",
            "target_audience": "DEPARTMENT",
            "department_id": seed_users["department_id"],
            "priority": "NORMAL",
            "status": "PUBLISHED",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    assert client.patch(
        f"/api/v1/bulletins/{dept_notice_id}", headers=_auth(hod_tok), json={"priority": "IMPORTANT"}
    ).status_code == 200
    with app.app_context():
        esc = Notification.query.filter_by(title="[IMPORTANT] CSE Viva Schedule").all()
        assert {n.user_id for n in esc} == {stu_id, temp_stu_id, fac_id}
        assert len(esc) == 3
        assert inact_id not in {n.user_id for n in esc}
        assert other_stu_id not in {n.user_id for n in esc}
        assert hod_id not in {n.user_id for n in esc}
        assert all(n.category == "NOTICE" and n.link_path == "/bulletin" for n in esc)
        assert all(n.message == "Room 301 at 10am" for n in esc)

    assert client.patch(
        f"/api/v1/bulletins/{dept_notice_id}",
        headers=_auth(admin_tok),
        json={"status": "CANCELLED", "moderation_note": "Postponed to Friday"},
    ).status_code == 200
    with app.app_context():
        can = Notification.query.filter_by(title="Notice Cancelled: CSE Viva Schedule").all()
        assert {n.user_id for n in can} == {stu_id, temp_stu_id, fac_id, hod_id}
        assert len(can) == 4
        assert admin_id not in {n.user_id for n in can}
        assert inact_id not in {n.user_id for n in can}
        assert other_stu_id not in {n.user_id for n in can}
        assert all(n.category == "NOTICE" and n.link_path == "/bulletin" for n in can)
        assert all(n.message == "Postponed to Friday" for n in can)

    # 5. Published EVENT -> CANCELLED notifies active campus-wide audience excluding actor
    now_utc = datetime.now(timezone.utc)
    ev_id = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "EVENT",
            "title": "Robotics Demo Day",
            "description": "Showcase in main hall",
            "category": "TECH",
            "organizer": "Robotics Club",
            "venue": "Main Hall",
            "start_at": (now_utc + timedelta(days=2)).isoformat(),
            "end_at": (now_utc + timedelta(days=2, hours=2)).isoformat(),
            "expires_at": (now_utc + timedelta(days=3)).isoformat(),
        },
    ).get_json()["data"]["bulletin"]["id"]
    assert client.patch(
        f"/api/v1/bulletins/{ev_id}",
        headers=_auth(admin_tok),
        json={"status": "CANCELLED", "moderation_note": "Hall unavailable"},
    ).status_code == 200
    with app.app_context():
        ev_can = Notification.query.filter_by(title="Event Cancelled: Robotics Demo Day").all()
        ev_uids = {n.user_id for n in ev_can}
        assert len(ev_can) == len(ev_uids)
        assert admin_id not in ev_uids
        assert inact_id not in ev_uids
        assert {hod_id, stu_id, fac_id, other_stu_id}.issubset(ev_uids)
        assert all(n.category == "EVENT" and n.link_path == "/bulletin" for n in ev_can)
        assert all(n.message == "Hall unavailable" for n in ev_can)

    # Sanity check API response reflects exact counts for student & lecturer
    assert any(n["title"] == "Event Cancelled: Robotics Demo Day" for n in _rows(stu_tok, "EVENT"))
    assert any(n["title"] == "Notice Cancelled: CSE Viva Schedule" for n in _rows(fac_tok, "NOTICE"))


def test_resource_exchange_duplicate_guards_and_exact_assertions(app, client, seed_users):
    from app.models.resource import ReportStatus, ResourceReport
    from app.services.resource_service import resolve_report

    owner_tok = _login(client, seed_users["student_email"])
    req_tok = _login(client, seed_users["lecturer_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    with app.app_context():
        owner_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        req_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id
        admin_id = User.query.filter_by(email=seed_users["admin_email"]).first().id
        admin2 = User(
            email="admin2.res@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.ADMINISTRATOR,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(admin2)
        db.session.commit()
        admin2_id = admin2.id

    # 1. REJECT decision with custom note
    l_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Oscilloscope Probe",
            "description": "10x probe",
            "category": "LAB_EQUIPMENT",
            "condition": "GOOD",
            "preference": "LEND",
        },
    ).get_json()["data"]["listing"]["id"]
    rr_id = client.post(
        f"/api/v1/resources/{l_id}/requests",
        headers=_auth(req_tok),
        json={"message": "Need tomorrow"},
    ).get_json()["data"]["request"]["id"]
    assert client.post(
        f"/api/v1/resources/requests/{rr_id}/decide",
        headers=_auth(owner_tok),
        json={"action": "REJECT", "response_note": "Using it myself this week"},
    ).status_code == 200
    with app.app_context():
        rej = Notification.query.filter_by(title="Request Rejected: Oscilloscope Probe").all()
        assert len(rej) == 1
        assert rej[0].user_id == req_id
        assert rej[0].category == "RESOURCE_EXCHANGE"
        assert rej[0].link_path == "/resources"
        assert rej[0].message == "Using it myself this week"

    # 2. GIVE_AWAY completion notifies owner once with exact message/link
    ga_id = client.post(
        "/api/v1/resources/",
        headers=_auth(owner_tok),
        json={
            "title": "Spare Ruler Set",
            "description": "Free pickup",
            "category": "STATIONERY",
            "condition": "GOOD",
            "preference": "GIVE_AWAY",
        },
    ).get_json()["data"]["listing"]["id"]
    ga_req = client.post(
        f"/api/v1/resources/{ga_id}/requests",
        headers=_auth(req_tok),
        json={"message": "I can collect it"},
    ).get_json()["data"]["request"]["id"]
    assert client.post(
        f"/api/v1/resources/requests/{ga_req}/decide",
        headers=_auth(owner_tok),
        json={"action": "APPROVE"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/resources/requests/{ga_req}/complete",
        headers=_auth(req_tok),
    ).status_code == 200
    with app.app_context():
        done = Notification.query.filter_by(title="Completed: Spare Ruler Set").all()
        assert len(done) == 1
        assert done[0].user_id == owner_id
        assert done[0].category == "RESOURCE_EXCHANGE"
        assert done[0].link_path == "/resources"
        assert done[0].message == "The recipient confirmed receipt of your giveaway item."

    # 3. Admin reports listing -> reporting Admin excluded, second active Admin notified
    rep_id = client.post(
        f"/api/v1/resources/{l_id}/report",
        headers=_auth(admin_tok),
        json={"reason": "Needs spec check"},
    ).get_json()["data"]["report"]["id"]
    with app.app_context():
        rep_alerts = Notification.query.filter_by(title="Resource Reported: Oscilloscope Probe").all()
        assert {n.user_id for n in rep_alerts} == {admin2_id}
        assert len(rep_alerts) == 1
        assert admin_id not in {n.user_id for n in rep_alerts}

    # 4. Repeated moderate_listing() with same status emits NO duplicate
    assert client.post(
        f"/api/v1/resources/admin/{l_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "UNAVAILABLE", "moderation_note": "Holding"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/resources/admin/{l_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "UNAVAILABLE", "moderation_note": "Still holding"},
    ).status_code == 200
    with app.app_context():
        mods = Notification.query.filter_by(title="Listing Unavailable: Oscilloscope Probe").all()
        assert len(mods) == 1
        assert mods[0].user_id == owner_id
        assert mods[0].message == "Holding"

    # 5. Overlapping moderate(REMOVED) + resolve_report(remove_listing=True) does NOT double-notify owner
    assert client.post(
        f"/api/v1/resources/admin/{l_id}/moderate",
        headers=_auth(admin_tok),
        json={"status": "REMOVED", "moderation_note": "Removed first"},
    ).status_code == 200
    req_rep_id = client.post(
        f"/api/v1/resources/{ga_id}/report",
        headers=_auth(req_tok),
        json={"reason": "Policy review"},
    ).get_json()["data"]["report"]["id"]
    assert client.post(
        f"/api/v1/resources/admin/reports/{rep_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "RESOLVED", "resolution_note": "Closed", "remove_listing": True},
    ).status_code == 200
    with app.app_context():
        rem = Notification.query.filter_by(title="Listing Removed: Oscilloscope Probe").all()
        assert len(rem) == 1
        assert rem[0].user_id == owner_id

    # 6. Repeated resolve_report() emits NO duplicate reporter or owner notification
    assert client.post(
        f"/api/v1/resources/admin/reports/{req_rep_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "RESOLVED", "resolution_note": "Confirmed", "remove_listing": True},
    ).status_code == 200
    assert client.post(
        f"/api/v1/resources/admin/reports/{req_rep_id}/resolve",
        headers=_auth(admin_tok),
        json={"status": "RESOLVED", "resolution_note": "Re-saved", "remove_listing": True},
    ).status_code == 200
    with app.app_context():
        r_notes = Notification.query.filter_by(title="Report Resolved: Spare Ruler Set").all()
        o_notes = Notification.query.filter_by(title="Listing Removed: Spare Ruler Set").all()
        assert len(r_notes) == 1
        assert r_notes[0].user_id == req_id
        assert r_notes[0].message == "Confirmed"
        assert len(o_notes) == 1
        assert o_notes[0].user_id == owner_id

        # 7. Legacy same-user owner==reporter case sends at most 1 notification
        admin_user = db.session.get(User, admin_id)
        legacy_rep = ResourceReport(
            listing_id=ga_id,
            reporter_id=owner_id,
            reason="Legacy row",
            status=ReportStatus.OPEN,
        )
        db.session.add(legacy_rep)
        db.session.flush()
        ga_listing = legacy_rep.listing
        ga_listing.status = __import__("app.models.resource", fromlist=["ResourceStatus"]).ResourceStatus.AVAILABLE
        db.session.commit()
        before_cnt = Notification.query.filter_by(user_id=owner_id).count()
        resolve_report(legacy_rep.id, admin_user, "DISMISSED", "No issue", remove_listing=True)
        after_cnt = Notification.query.filter_by(user_id=owner_id).count()
        assert after_cnt - before_cnt == 1


def test_lost_found_duplicate_guards_messages_and_competing_claims(app, client, seed_users):
    from datetime import date

    rep_tok = _login(client, seed_users["student_email"])
    c1_tok = _login(client, seed_users["lecturer_email"])
    c2_tok = _login(client, seed_users["hod_email"])
    admin_tok = _login(client, seed_users["admin_email"])

    with app.app_context():
        rep_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        c1_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id
        c2_id = User.query.filter_by(email=seed_users["hod_email"]).first().id
        admin_id = User.query.filter_by(email=seed_users["admin_email"]).first().id

    item_id = client.post(
        "/api/v1/lost-found/",
        headers=_auth(rep_tok),
        json={
            "report_type": "FOUND",
            "item_name": "Blue Lab Coat",
            "description": "Found near lab",
            "category": "OTHER",
            "incident_date": date.today().isoformat(),
            "location_hint": "Block B",
            "verification_prompt": "Name tag initials?",
        },
    ).get_json()["data"]["item"]["id"]

    c1_cid = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(c1_tok),
        json={"verification_answer": "SECRET_C1"},
    ).get_json()["data"]["claim"]["id"]
    c2_cid = client.post(
        f"/api/v1/lost-found/{item_id}/claims",
        headers=_auth(c2_tok),
        json={"verification_answer": "SECRET_C2"},
    ).get_json()["data"]["claim"]["id"]

    # Reporter sends message -> claimant notified only, no body leaked
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/messages",
        headers=_auth(rep_tok),
        json={"body": "REPORTER_PRIVATE_999"},
    ).status_code == 201
    # Admin sends message -> both reporter & claimant notified, admin excluded, no body leaked
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/messages",
        headers=_auth(admin_tok),
        json={"body": "ADMIN_PRIVATE_888"},
    ).status_code == 201
    with app.app_context():
        msgs = Notification.query.filter_by(title="New Message: Blue Lab Coat").all()
        assert len(msgs) == 3  # 1 from reporter -> c1; 2 from admin -> rep + c1
        assert sum(1 for n in msgs if n.user_id == c1_id) == 2
        assert sum(1 for n in msgs if n.user_id == rep_id) == 1
        assert sum(1 for n in msgs if n.user_id == admin_id) == 0
        assert all("REPORTER_PRIVATE_999" not in n.message for n in msgs)
        assert all("ADMIN_PRIVATE_888" not in n.message for n in msgs)
        assert all(n.category == "LOST_FOUND" and n.link_path == "/lost-found" for n in msgs)

    # Repeated flag_suspicious_claim() notifies admins ONCE
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/flag",
        headers=_auth(rep_tok),
        json={"reason": "First flag"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/flag",
        headers=_auth(rep_tok),
        json={"reason": "Second flag"},
    ).status_code == 200
    with app.app_context():
        flags = Notification.query.filter_by(title="Suspicious Claim Flagged: Blue Lab Coat").all()
        assert len(flags) == 1
        assert flags[0].user_id == admin_id
        assert flags[0].category == "LOST_FOUND"
        assert flags[0].link_path == "/lost-found"

    # Repeated admin_resolve_dispute() notifies participants ONCE
    assert client.post(
        f"/api/v1/lost-found/admin/disputes/{c1_cid}/resolve",
        headers=_auth(admin_tok),
        json={"action": "RESTORE_OPEN", "note": "Cleared"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/lost-found/admin/disputes/{c1_cid}/resolve",
        headers=_auth(admin_tok),
        json={"action": "RESTORE_OPEN", "note": "Repeat"},
    ).status_code == 200
    with app.app_context():
        disps = Notification.query.filter_by(title="Dispute Resolved: Blue Lab Coat").all()
        assert {n.user_id for n in disps} == {rep_id, c1_id}
        assert len(disps) == 2
        assert all(n.message == "Cleared" for n in disps)

    # Re-verify c1 and resolve -> c1 gets Item Resolved (1), competing c2 gets Claim Closed (1)
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/decide",
        headers=_auth(rep_tok),
        json={"action": "VERIFY"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/lost-found/claims/{c1_cid}/resolve",
        headers=_auth(rep_tok),
    ).status_code == 200
    with app.app_context():
        res_n = Notification.query.filter_by(title="Item Resolved: Blue Lab Coat").all()
        closed_n = Notification.query.filter_by(title="Claim Closed: Blue Lab Coat").all()
        assert len(res_n) == 1 and res_n[0].user_id == c1_id
        assert len(closed_n) == 1 and closed_n[0].user_id == c2_id
        assert closed_n[0].link_path == "/lost-found"
        assert closed_n[0].message == "This item was resolved with another verified participant."

    # Separate item REJECT decision check
    item2_id = client.post(
        "/api/v1/lost-found/",
        headers=_auth(rep_tok),
        json={
            "report_type": "FOUND",
            "item_name": "Black Umbrella",
            "description": "Near canteen",
            "category": "ACCESSORIES",
            "incident_date": date.today().isoformat(),
            "location_hint": "Canteen",
        },
    ).get_json()["data"]["item"]["id"]
    rej_cid = client.post(
        f"/api/v1/lost-found/{item2_id}/claims",
        headers=_auth(c1_tok),
        json={"verification_answer": "Wrong color"},
    ).get_json()["data"]["claim"]["id"]
    assert client.post(
        f"/api/v1/lost-found/claims/{rej_cid}/decide",
        headers=_auth(rep_tok),
        json={"action": "REJECT", "decision_note": "Does not match"},
    ).status_code == 200
    with app.app_context():
        rej = Notification.query.filter_by(title="Claim Rejected: Black Umbrella").all()
        assert len(rej) == 1
        assert rej[0].user_id == c1_id
        assert rej[0].category == "LOST_FOUND"
        assert rej[0].link_path == "/lost-found"
        assert rej[0].message == "Does not match"


def test_ride_sharing_reject_cancel_and_duplicate_guards(app, client, seed_users):
    from datetime import date
    from datetime import time as dt_time

    from app.models.ride import Ride, RideStatus

    owner_tok = _login(client, seed_users["hod_email"])
    p1_tok = _login(client, seed_users["student_email"])
    p2_tok = _login(client, seed_users["lecturer_email"])

    with app.app_context():
        owner = User.query.filter_by(email=seed_users["hod_email"]).first()
        p1_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        p2_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id
        owner_id = owner.id
        dep_date = date.today() + timedelta(days=4)
        ride = Ride(
            owner_id=owner.id,
            pickup_name="Main Gate",
            pickup_lat=11.0,
            pickup_lng=75.0,
            destination_name="Town Bus Stand",
            destination_lat=11.1,
            destination_lng=75.1,
            departure_date=dep_date,
            departure_time=dt_time(9, 0),
            vehicle_details="Hatchback",
            total_seats=3,
            available_seats=3,
            status=RideStatus.ACTIVE,
        )
        db.session.add(ride)
        db.session.commit()
        ride_id = ride.id

    r1 = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(p1_tok),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]
    r2 = client.post(
        f"/api/v1/rides/{ride_id}/requests",
        headers=_auth(p2_tok),
        json={"seats_requested": 1},
    ).get_json()["data"]["request"]["id"]

    # Reject r1 with exact note
    assert client.post(
        f"/api/v1/rides/requests/{r1}/decide",
        headers=_auth(owner_tok),
        json={"action": "REJECT", "decision_note": "Taking different route"},
    ).status_code == 200
    with app.app_context():
        rej = Notification.query.filter_by(title="Seat Request Rejected: Town Bus Stand").all()
        assert len(rej) == 1
        assert rej[0].user_id == p1_id
        assert rej[0].category == "RIDE_SHARING"
        assert rej[0].link_path == "/rides"
        assert rej[0].message == "Taking different route"

    # Owner cancels ride -> remaining open passenger p2 notified ONCE; repeat CANCELLED rejected
    assert client.post(
        f"/api/v1/rides/{ride_id}/status",
        headers=_auth(owner_tok),
        json={"status": "CANCELLED"},
    ).status_code == 200
    repeat_cancel = client.post(
        f"/api/v1/rides/{ride_id}/status",
        headers=_auth(owner_tok),
        json={"status": "CANCELLED"},
    )
    assert repeat_cancel.status_code == 409
    assert repeat_cancel.get_json()["error"]["code"] == "INVALID_STATE"
    with app.app_context():
        canc = Notification.query.filter_by(title="Ride Cancelled: Town Bus Stand").all()
        assert len(canc) == 1
        assert canc[0].user_id == p2_id
        assert owner_id not in {n.user_id for n in canc}
        assert canc[0].category == "RIDE_SHARING"
        assert canc[0].link_path == "/rides"
        assert canc[0].message == f"The ride scheduled for {dep_date.isoformat()} was cancelled."
