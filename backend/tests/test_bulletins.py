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
