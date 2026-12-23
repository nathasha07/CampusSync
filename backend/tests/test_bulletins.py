"""Phase 8 tests for unified Campus Bulletin (Notices & Events), Google Forms, expiry, and notifications."""

from datetime import datetime, timedelta, timezone
from io import BytesIO

from app.extensions import db
from app.models import Bulletin, BulletinStatus, BulletinType, NoticeDetail, NoticePriority

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_bulletin_permissions_faculty_direct_publish_and_notifications(client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    future_exp = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    event_start = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    event_end = (datetime.now(timezone.utc) + timedelta(days=2, hours=3)).isoformat()

    # Students cannot publish notices or events
    assert (
        client.post(
            "/api/v1/bulletins/",
            headers=_auth(student_token),
            json={
                "content_type": "NOTICE",
                "title": "Unauthorized Notice",
                "description": "Students cannot post",
                "category": "GENERAL",
                "expires_at": future_exp,
            },
        ).status_code
        == 403
    )

    # Lecturer cannot pin notices (Admin only)
    assert (
        client.post(
            "/api/v1/bulletins/",
            headers=_auth(lecturer_token),
            json={
                "content_type": "NOTICE",
                "title": "Try Pin",
                "description": "Pinning attempt",
                "category": "ACADEMIC",
                "priority": "IMPORTANT",
                "is_pinned": True,
                "expires_at": future_exp,
            },
        ).status_code
        == 403
    )

    # Lecturer publishes an IMPORTANT notice with PDF attachment directly (no admin approval)
    notice_resp = client.post(
        "/api/v1/bulletins/",
        headers=_auth(lecturer_token),
        data={
            "content_type": "NOTICE",
            "title": "Mid-Semester Exam Timetable",
            "description": "Schedule attached for all CSE students.",
            "category": "EXAMINATION",
            "priority": "IMPORTANT",
            "target_audience": "ALL",
            "expires_at": future_exp,
            "file": (BytesIO(VALID_PDF_BYTES), "timetable.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert notice_resp.status_code == 201
    notice = notice_resp.get_json()["data"]["bulletin"]
    assert notice["notice"]["attachment_url"] is not None

    # Invalid non-Google-Forms URL rejected
    bad_event = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_token),
        json={
            "content_type": "EVENT",
            "title": "AI Workshop",
            "description": "Hands-on ML session",
            "category": "WORKSHOP",
            "organizer": "CSE Department",
            "venue": "Seminar Hall A",
            "start_at": event_start,
            "end_at": event_end,
            "expires_at": future_exp,
            "registration_url": "https://evil.example.com/register",
        },
    )
    assert bad_event.status_code == 422
    assert bad_event.get_json()["error"]["code"] == "INVALID_REGISTRATION_URL"

    # HOD publishes college-wide EVENT with Google Forms link and PNG poster directly
    event_resp = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_token),
        data={
            "content_type": "EVENT",
            "title": "Campus Hackathon 2026",
            "description": "24-hour coding hackathon open to all departments.",
            "category": "HACKATHON",
            "organizer": "Tech Club & CSE",
            "venue": "Main Auditorium",
            "start_at": event_start,
            "end_at": event_end,
            "expires_at": future_exp,
            "registration_url": "https://forms.gle/abc123CampusHack",
            "file": (BytesIO(VALID_PNG_BYTES), "poster.png"),
        },
        content_type="multipart/form-data",
    )
    assert event_resp.status_code == 201
    event_data = event_resp.get_json()["data"]["bulletin"]
    assert event_data["target_audience"] == "ALL"
    assert event_data["event"]["registration_url"] == "https://forms.gle/abc123CampusHack"

    # Student sees both Notice & Event in unified feed, initially unread, then marks read
    feed = client.get("/api/v1/bulletins/", headers=_auth(student_token)).get_json()["data"][
        "bulletins"
    ]
    assert len(feed) == 2
    assert all(item["is_read"] is False for item in feed)

    client.post(f"/api/v1/bulletins/{notice['id']}/read", headers=_auth(student_token))
    feed_after = client.get(
        "/api/v1/bulletins/?content_type=NOTICE", headers=_auth(student_token)
    ).get_json()["data"]["bulletins"]
    assert len(feed_after) == 1
    assert feed_after[0]["is_read"] is True

    # Student received in-app notifications for both IMPORTANT notice and published event
    notifs = client.get("/api/v1/notifications/", headers=_auth(student_token)).get_json()[
        "data"
    ]
    assert notifs["unread_count"] == 2

    # Admin pins notice & HOD cannot access admin archive
    assert (
        client.get("/api/v1/bulletins/archive", headers=_auth(hod_token)).status_code == 403
    )
    pin_resp = client.patch(
        f"/api/v1/bulletins/{notice['id']}",
        headers=_auth(admin_token),
        json={"is_pinned": True},
    )
    assert pin_resp.status_code == 200
    assert pin_resp.get_json()["data"]["bulletin"]["notice"]["is_pinned"] is True


def test_backend_enforced_automatic_expiry_and_admin_archive(app, client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Create a PUBLISHED notice whose expires_at is already in the past
    with app.app_context():
        from app.models import User

        admin = User.query.filter_by(email=seed_users["admin_email"]).first()
        expired_bulletin = Bulletin(
            content_type=BulletinType.NOTICE,
            title="Past Circular",
            description="Should expire automatically on retrieval.",
            category="CIRCULAR",
            author_id=admin.id,
            target_audience="ALL",
            published_at=datetime.now(timezone.utc) - timedelta(days=3),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            status=BulletinStatus.PUBLISHED,
        )
        db.session.add(expired_bulletin)
        db.session.flush()
        db.session.add(NoticeDetail(bulletin_id=expired_bulletin.id, priority=NoticePriority.NORMAL))
        db.session.commit()
        expired_id = expired_bulletin.id

    # Active bulletin feed excludes it and backend transitions its status to EXPIRED
    active = client.get("/api/v1/bulletins/", headers=_auth(student_token)).get_json()["data"][
        "bulletins"
    ]
    assert all(b["id"] != expired_id for b in active)

    archive = client.get("/api/v1/bulletins/archive", headers=_auth(admin_token)).get_json()[
        "data"
    ]["bulletins"]
    archived_item = next(b for b in archive if b["id"] == expired_id)
    assert archived_item["status"] == "EXPIRED"


def test_bulletin_attachment_authorization_and_security_headers(app, client, seed_users):
    from app.models import Department, StudentProfile, SystemRole, User, UserProfile
    from app.utils.security import hash_password

    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    with app.app_context():
        other_dept = Department(code="EEE", name="Electrical Engineering")
        db.session.add(other_dept)
        db.session.flush()
        other_stu = User(
            email="eee.student@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_stu.id, full_name="EEE Student"))
        db.session.add(
            StudentProfile(
                user_id=other_stu.id,
                student_id="EEE2024001",
                department_id=other_dept.id,
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()

    other_stu_token = _login(client, "eee.student@campus.edu", "Campus@1234")
    future_exp = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    event_start = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    event_end = (datetime.now(timezone.utc) + timedelta(days=2, hours=2)).isoformat()

    def _upload_notice(**fields) -> dict:
        data = {
            "content_type": "NOTICE",
            "title": "Attachment Test Notice",
            "description": "Body text",
            "category": "ACADEMIC",
            "priority": "NORMAL",
            "target_audience": "ALL",
            "expires_at": future_exp,
            "file": (BytesIO(VALID_PDF_BYTES), "doc.pdf"),
            **fields,
        }
        token = data.pop("token", hod_token)
        resp = client.post(
            "/api/v1/bulletins/",
            headers=_auth(token),
            data=data,
            content_type="multipart/form-data",
        )
        assert resp.status_code == 201
        return resp.get_json()["data"]["bulletin"]

    # 1. DEPARTMENT-targeted published notice (CSE)
    dept_notice = _upload_notice(
        title="CSE Internal PDF",
        target_audience="DEPARTMENT",
        department_id=str(seed_users["department_id"]),
    )
    dept_url = dept_notice["notice"]["attachment_url"]

    # Unauthenticated -> 401
    assert client.get(dept_url).status_code == 401

    # Same-dept student, author, and admin -> 200 with strict headers
    for tok in (student_token, hod_token, admin_token):
        ok = client.get(dept_url, headers=_auth(tok))
        assert ok.status_code == 200
        assert ok.headers.get("X-Content-Type-Options") == "nosniff"
        assert ok.headers.get("Cache-Control") == "no-store"

    # Other-dept student -> 403
    assert client.get(dept_url, headers=_auth(other_stu_token)).status_code == 403

    # 2. FACULTY-only published notice
    fac_notice = _upload_notice(title="Faculty Only PDF", target_audience="FACULTY")
    fac_url = fac_notice["notice"]["attachment_url"]
    assert client.get(fac_url, headers=_auth(lecturer_token)).status_code == 200
    assert client.get(fac_url, headers=_auth(admin_token)).status_code == 200
    assert client.get(fac_url, headers=_auth(student_token)).status_code == 403

    # 3. DRAFT notice attachment -> author & admin allowed; other faculty & students blocked
    draft_notice = _upload_notice(title="Draft PDF", status="DRAFT", target_audience="ALL")
    draft_url = draft_notice["notice"]["attachment_url"]
    assert client.get(draft_url, headers=_auth(hod_token)).status_code == 200
    assert client.get(draft_url, headers=_auth(admin_token)).status_code == 200
    assert client.get(draft_url, headers=_auth(lecturer_token)).status_code == 403
    assert client.get(draft_url, headers=_auth(student_token)).status_code == 403

    # 4. ARCHIVED notice attachment -> author & admin allowed; other users blocked
    arch_notice = _upload_notice(title="Archived PDF", target_audience="ALL")
    arch_url = arch_notice["notice"]["attachment_url"]
    assert (
        client.patch(
            f"/api/v1/bulletins/{arch_notice['id']}",
            headers=_auth(admin_token),
            json={"status": "ARCHIVED"},
        ).status_code
        == 200
    )
    assert client.get(arch_url, headers=_auth(hod_token)).status_code == 200
    assert client.get(arch_url, headers=_auth(admin_token)).status_code == 200
    assert client.get(arch_url, headers=_auth(student_token)).status_code == 403
    assert client.get(arch_url, headers=_auth(lecturer_token)).status_code == 403

    # 5. Published EVENT poster -> visible campus-wide with security headers
    ev_resp = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_token),
        data={
            "content_type": "EVENT",
            "title": "Public Event Poster",
            "description": "Open to all",
            "category": "WORKSHOP",
            "organizer": "CSE",
            "venue": "Hall",
            "start_at": event_start,
            "end_at": event_end,
            "expires_at": future_exp,
            "file": (BytesIO(VALID_PNG_BYTES), "poster.png"),
        },
        content_type="multipart/form-data",
    )
    assert ev_resp.status_code == 201
    ev_url = ev_resp.get_json()["data"]["bulletin"]["event"]["poster_url"]
    ev_dl = client.get(ev_url, headers=_auth(other_stu_token))
    assert ev_dl.status_code == 200
    assert ev_dl.headers.get("X-Content-Type-Options") == "nosniff"
    assert ev_dl.headers.get("Cache-Control") == "no-store"

    # 6. Unknown / unlinked filename -> 404
    assert (
        client.get("/api/v1/bulletins/files/nonexistent.pdf", headers=_auth(admin_token)).status_code
        == 404
    )


def test_mark_bulletin_read_enforces_status_expiry_and_audience(app, client, seed_users):
    from app.models import (
        BulletinRead,
        Department,
        StudentProfile,
        SystemRole,
        User,
        UserProfile,
    )
    from app.services.bulletin_service import _can_user_view_bulletin
    from app.utils.security import hash_password

    stu_tok = _login(client, seed_users["student_email"], "Campus@1234")
    fac_tok = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_tok = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_tok = _login(client, seed_users["admin_email"], "Campus@1234")

    with app.app_context():
        other_dept = Department(code="CIV", name="Civil Engineering")
        db.session.add(other_dept)
        db.session.flush()
        other_stu = User(
            email="civ.read@campus.edu",
            password_hash=hash_password("Campus@1234"),
            role=SystemRole.STUDENT,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(other_stu)
        db.session.flush()
        db.session.add(UserProfile(user_id=other_stu.id, full_name="Civil Student"))
        db.session.add(
            StudentProfile(
                user_id=other_stu.id,
                student_id="CIV2024001",
                department_id=other_dept.id,
                semester=4,
                admission_year=2024,
            )
        )
        db.session.commit()

    other_stu_tok = _login(client, "civ.read@campus.edu", "Campus@1234")
    future_exp = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    def _create_notice(**fields) -> int:
        payload = {
            "content_type": "NOTICE",
            "title": "Read Guard Notice",
            "description": "Body",
            "category": "GENERAL",
            "priority": "NORMAL",
            "target_audience": "ALL",
            "expires_at": future_exp,
            **fields,
        }
        resp = client.post("/api/v1/bulletins/", headers=_auth(hod_tok), json=payload)
        assert resp.status_code == 201
        return resp.get_json()["data"]["bulletin"]["id"]

    # 1. DRAFT, ARCHIVED, CANCELLED, and EXPIRED (past expires_at) -> 404, zero reads created
    draft_id = _create_notice(title="Draft Read", status="DRAFT")
    arch_id = _create_notice(title="Archived Read")
    assert (
        client.patch(
            f"/api/v1/bulletins/{arch_id}", headers=_auth(admin_tok), json={"status": "ARCHIVED"}
        ).status_code
        == 200
    )
    canc_id = _create_notice(title="Cancelled Read")
    assert (
        client.patch(
            f"/api/v1/bulletins/{canc_id}", headers=_auth(admin_tok), json={"status": "CANCELLED"}
        ).status_code
        == 200
    )
    with app.app_context():
        hod_user = User.query.filter_by(email=seed_users["hod_email"]).first()
        expired = Bulletin(
            content_type=BulletinType.NOTICE,
            title="Past Expiry Read",
            description="Old",
            category="GENERAL",
            author_id=hod_user.id,
            target_audience="ALL",
            published_at=datetime.now(timezone.utc) - timedelta(days=3),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            status=BulletinStatus.PUBLISHED,
        )
        db.session.add(expired)
        db.session.flush()
        db.session.add(NoticeDetail(bulletin_id=expired.id, priority=NoticePriority.NORMAL))
        db.session.commit()
        expired_id = expired.id

    for bid in (draft_id, arch_id, canc_id, expired_id):
        assert client.post(f"/api/v1/bulletins/{bid}/read", headers=_auth(stu_tok)).status_code == 404
        assert client.post(f"/api/v1/bulletins/{bid}/read", headers=_auth(admin_tok)).status_code == 404

    # 2. FACULTY-only read by STUDENT -> 403; cross-department read -> 403
    fac_only_id = _create_notice(title="Faculty Read Only", target_audience="FACULTY")
    dept_id = _create_notice(
        title="CSE Read Only",
        target_audience="DEPARTMENT",
        department_id=seed_users["department_id"],
    )
    assert client.post(f"/api/v1/bulletins/{fac_only_id}/read", headers=_auth(stu_tok)).status_code == 403
    assert client.post(f"/api/v1/bulletins/{dept_id}/read", headers=_auth(other_stu_tok)).status_code == 403

    with app.app_context():
        assert BulletinRead.query.count() == 0

    # 3. Valid authorized reads succeed and repeat reads are idempotent
    assert client.post(f"/api/v1/bulletins/{fac_only_id}/read", headers=_auth(fac_tok)).status_code == 200
    assert client.post(f"/api/v1/bulletins/{dept_id}/read", headers=_auth(stu_tok)).status_code == 200
    assert client.post(f"/api/v1/bulletins/{dept_id}/read", headers=_auth(stu_tok)).status_code == 200

    with app.app_context():
        assert BulletinRead.query.count() == 2

    # 4. Unknown target_audience fails closed (returns False) for non-admin/non-author
    with app.app_context():
        stu_user = User.query.filter_by(email=seed_users["student_email"]).first()
        hod_user = User.query.filter_by(email=seed_users["hod_email"]).first()
        unknown_aud = Bulletin(
            content_type=BulletinType.NOTICE,
            title="Unknown Audience",
            description="Test",
            category="GENERAL",
            author_id=hod_user.id,
            target_audience="UNKNOWN_GROUP",
            status=BulletinStatus.PUBLISHED,
            expires_at=datetime.now(timezone.utc) + timedelta(days=2),
        )
        assert _can_user_view_bulletin(unknown_aud, stu_user) is False


def test_bulletin_priority_and_patch_payload_validation(app, client, seed_users):
    from app.models import Notification

    hod_tok = _login(client, seed_users["hod_email"], "Campus@1234")
    stu_tok = _login(client, seed_users["student_email"], "Campus@1234")
    future_exp = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # 1. Creation rejects invalid strings and non-string values with 422 (never 500)
    for bad_priority in ("HIGH", "CRITICAL", 123, True, False, ["URGENT"], {"level": "URGENT"}):
        resp = client.post(
            "/api/v1/bulletins/",
            headers=_auth(hod_tok),
            json={
                "content_type": "NOTICE",
                "title": "Bad Priority",
                "description": "Body",
                "category": "GENERAL",
                "priority": bad_priority,
                "expires_at": future_exp,
            },
        )
        assert resp.status_code == 422, f"Expected 422 for create priority={bad_priority!r}, got {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 2. Blank / null priority on creation defaults to NORMAL
    for blank_val in (None, "", "   "):
        resp = client.post(
            "/api/v1/bulletins/",
            headers=_auth(hod_tok),
            json={
                "content_type": "NOTICE",
                "title": f"Default Normal {blank_val!r}",
                "description": "Body",
                "category": "GENERAL",
                "priority": blank_val,
                "expires_at": future_exp,
            },
        )
        assert resp.status_code == 201
        assert resp.get_json()["data"]["bulletin"]["notice"]["priority"] == "NORMAL"

    # 3. Valid trimmed/case-insensitive priority works
    ok_resp = client.post(
        "/api/v1/bulletins/",
        headers=_auth(hod_tok),
        json={
            "content_type": "NOTICE",
            "title": "Normal To Escalate",
            "description": "Details",
            "category": "ACADEMIC",
            "priority": "  normal  ",
            "expires_at": future_exp,
        },
    )
    assert ok_resp.status_code == 201
    bid = ok_resp.get_json()["data"]["bulletin"]["id"]
    assert ok_resp.get_json()["data"]["bulletin"]["notice"]["priority"] == "NORMAL"

    # 4. PATCH rejects non-object JSON payloads with 422
    for bad_body in ([], ["a"], "string-body", 42, True):
        resp = client.patch(
            f"/api/v1/bulletins/{bid}",
            headers=_auth(hod_tok),
            json=bad_body,
        )
        assert resp.status_code == 422, f"Expected 422 for PATCH body={bad_body!r}, got {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 5. PATCH rejects invalid strings and non-string priority values with 422 (never 500)
    for bad_priority in ("HIGH", "LOW", 123, True, False, ["URGENT"]):
        resp = client.patch(
            f"/api/v1/bulletins/{bid}",
            headers=_auth(hod_tok),
            json={"priority": bad_priority},
        )
        assert resp.status_code == 422, f"Expected 422 for PATCH priority={bad_priority!r}, got {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 6. PATCH with blank/null priority preserves existing priority; valid escalation notifies audience
    for blank_val in (None, "", "   "):
        keep = client.patch(
            f"/api/v1/bulletins/{bid}",
            headers=_auth(hod_tok),
            json={"priority": blank_val},
        )
        assert keep.status_code == 200
        assert keep.get_json()["data"]["bulletin"]["notice"]["priority"] == "NORMAL"

    esc = client.patch(
        f"/api/v1/bulletins/{bid}",
        headers=_auth(hod_tok),
        json={"priority": "  urgent "},
    )
    assert esc.status_code == 200
    assert esc.get_json()["data"]["bulletin"]["notice"]["priority"] == "URGENT"
    with app.app_context():
        assert (
            Notification.query.filter_by(
                category="NOTICE", title="[URGENT] Normal To Escalate"
            ).count()
            >= 1
        )
    assert stu_tok  # sanity check
