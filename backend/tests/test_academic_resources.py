"""Phase 11 tests for Academic Resources upload validation, browsing, downloads, and moderation."""

from io import BytesIO
import zipfile

from app.extensions import db
from app.models import Department

VALID_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
    b"2 0 obj<< /Type /Pages /Kids [] /Count 0 >>endobj\n"
    b"%%EOF\n"
)
VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
VALID_TXT = b"Unit 1: Introduction to Operating Systems\nProcesses and threads.\n"


def _make_ooxml(required_entry: str, extra_entries: dict[str, bytes] | None = None) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", b"<Types></Types>")
        zf.writestr(required_entry, b"<doc></doc>")
        if extra_entries:
            for name, payload in extra_entries.items():
                zf.writestr(name, payload)
    return buf.getvalue()


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_supported_formats_and_strict_upload_validation(app, client, seed_users):
    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    dept_id = seed_users["department_id"]

    # Unauthenticated access is blocked everywhere
    assert client.get("/api/v1/academic-resources/").status_code == 401

    valid_files = [
        ("notes.pdf", VALID_PDF, "NOTES"),
        ("diagram.jpg", VALID_JPG, "STUDY_MATERIAL"),
        ("diagram.jpeg", VALID_JPG, "STUDY_MATERIAL"),
        ("whiteboard.png", VALID_PNG, "NOTES"),
        ("assignment.docx", _make_ooxml("word/document.xml"), "ASSIGNMENT"),
        ("slides.pptx", _make_ooxml("ppt/presentation.xml"), "PRESENTATION"),
        ("summary.txt", VALID_TXT, "LAB_MANUAL"),
    ]
    for filename, payload, rtype in valid_files:
        resp = client.post(
            "/api/v1/academic-resources/",
            headers=_auth(student_token),
            data={
                "title": f"Sample {filename}",
                "description": f"Valid test upload for {filename}",
                "department_id": str(dept_id),
                "semester": "4",
                "subject_code": "CS401",
                "subject_name": "Operating Systems",
                "resource_type": rtype,
                "file": (BytesIO(payload), filename),
            },
            content_type="multipart/form-data",
        )
        assert resp.status_code == 201, f"Failed for {filename}: {resp.get_json()}"

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/v1/academic-resources/",
        headers=_auth(student_token),
        data={
            "title": "Bad Script",
            "description": "Executable disguised as resource.",
            "department_id": str(dept_id),
            "semester": "4",
            "subject_name": "OS",
            "resource_type": "NOTES",
            "file": (BytesIO(b"echo hi"), "script.exe"),
        },
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400
    assert bad_ext.get_json()["error"]["code"] == "INVALID_FILE_TYPE"

    # Spoofed PDF, spoofed DOCX, missing OOXML entry, path-traversal ZIP, binary TXT, oversized (>10 MB)
    invalid_cases = [
        ("fake.pdf", b"not actually a pdf", 400),
        ("fake.png", b"not a png", 400),
        ("fake.docx", b"not a zip archive", 400),
        ("wrong_ooxml.docx", _make_ooxml("ppt/presentation.xml"), 400),
        ("traversal.docx", _make_ooxml("word/document.xml", {"../evil.xml": b"x"}), 400),
        ("bomb.docx", _make_ooxml("word/document.xml", {"word/big.xml": b"A" * (2 * 1024 * 1024)}), 400),
        ("binary.txt", b"hello\x00world", 400),
        ("too_big.pdf", b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024 + 100), 413),
    ]
    for filename, payload, expected_status in invalid_cases:
        resp = client.post(
            "/api/v1/academic-resources/",
            headers=_auth(student_token),
            data={
                "title": f"Bad {filename}",
                "description": "Should be rejected by content validation.",
                "department_id": str(dept_id),
                "semester": "4",
                "subject_name": "OS",
                "resource_type": "NOTES",
                "file": (BytesIO(payload), filename),
            },
            content_type="multipart/form-data",
        )
        assert resp.status_code == expected_status, f"{filename}: got {resp.status_code} {resp.get_json()}"


def test_browsing_privacy_downloads_dashboard_and_moderation(app, client, seed_users):
    with app.app_context():
        ece = Department(code="ECE", name="Electronics and Communication")
        db.session.add(ece)
        db.session.commit()
        ece_id = ece.id

    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    cse_id = seed_users["department_id"]

    # Student uploads CSE S4 PDF; Lecturer uploads ECE S6 TXT
    r1 = client.post(
        "/api/v1/academic-resources/",
        headers=_auth(student_token),
        data={
            "title": "DBMS Normalization Notes",
            "description": "BCNF and 3NF worked examples.",
            "department_id": str(cse_id),
            "semester": "4",
            "subject_code": "CS402",
            "subject_name": "Database Management Systems",
            "resource_type": "NOTES",
            "file": (BytesIO(VALID_PDF), "dbms-notes.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r1.status_code == 201
    res1 = r1.get_json()["data"]["resource"]
    res1_id = res1["id"]

    # Privacy: email and phone must not be exposed
    assert "email" not in res1
    assert "uploader_email" not in res1
    assert "uploader_phone" not in res1

    r2 = client.post(
        "/api/v1/academic-resources/",
        headers=_auth(lecturer_token),
        data={
            "title": "Signals Formula Sheet",
            "description": "Quick revision formulas.",
            "department_id": str(ece_id),
            "semester": "6",
            "subject_code": "EC601",
            "subject_name": "Signals and Systems",
            "resource_type": "STUDY_MATERIAL",
            "file": (BytesIO(VALID_TXT), "signals.txt"),
        },
        content_type="multipart/form-data",
    )
    assert r2.status_code == 201
    res2_id = r2.get_json()["data"]["resource"]["id"]

    # Dashboard counts ONLY active resources in the student's department (CSE -> 1, not 2)
    dash = client.get("/api/v1/dashboard/summary", headers=_auth(student_token)).get_json()["data"]
    assert dash["summary"]["activity"]["academic_resources"] == 1

    # Filters & subject listing
    filtered = client.get(
        f"/api/v1/academic-resources/?department_id={cse_id}&semester=4&q=bcnf",
        headers=_auth(hod_token),
    ).get_json()["data"]["resources"]
    assert len(filtered) == 1
    assert filtered[0]["id"] == res1_id

    subjects = client.get(
        f"/api/v1/academic-resources/subjects?department_id={cse_id}",
        headers=_auth(student_token),
    ).get_json()["data"]["subjects"]
    assert len(subjects) == 1
    assert subjects[0]["subject_name"] == "Database Management Systems"

    # Authenticated preview (inline PDF, does not bump download_count) & download (bumps count)
    assert client.get(f"/api/v1/academic-resources/{res1_id}/download").status_code == 401
    preview = client.get(
        f"/api/v1/academic-resources/{res1_id}/download?preview=1",
        headers=_auth(lecturer_token),
    )
    assert preview.status_code == 200
    assert preview.mimetype == "application/pdf"
    assert "inline" in preview.headers.get("Content-Disposition", "") or "attachment" not in preview.headers.get("Content-Disposition", "")
    assert preview.headers.get("X-Content-Type-Options") == "nosniff"
    assert (
        client.get(f"/api/v1/academic-resources/{res1_id}", headers=_auth(lecturer_token)).get_json()["data"]["resource"]["download_count"]
        == 0
    )

    dl = client.get(
        f"/api/v1/academic-resources/{res1_id}/download",
        headers=_auth(lecturer_token),
    )
    assert dl.status_code == 200
    assert "attachment" in dl.headers.get("Content-Disposition", "")
    assert (
        client.get(f"/api/v1/academic-resources/{res1_id}", headers=_auth(lecturer_token)).get_json()["data"]["resource"]["download_count"]
        == 1
    )

    # Non-owner cannot edit/delete; HOD cannot access admin moderation endpoints
    assert (
        client.patch(
            f"/api/v1/academic-resources/{res1_id}",
            headers=_auth(lecturer_token),
            json={"title": "Hijacked"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/academic-resources/{res1_id}", headers=_auth(hod_token)
        ).status_code
        == 403
    )
    assert (
        client.get("/api/v1/academic-resources/admin/reports", headers=_auth(hod_token)).status_code
        == 403
    )

    # Self-report blocked; duplicate open report blocked; valid report notifies Admin
    assert (
        client.post(
            f"/api/v1/academic-resources/{res1_id}/report",
            headers=_auth(student_token),
            json={"reason": "Self report"},
        ).status_code
        == 400
    )
    rep = client.post(
        f"/api/v1/academic-resources/{res1_id}/report",
        headers=_auth(lecturer_token),
        json={"reason": "Contains outdated syllabus copy."},
    )
    assert rep.status_code == 201
    report_id = rep.get_json()["data"]["report"]["id"]

    dup_rep = client.post(
        f"/api/v1/academic-resources/{res1_id}/report",
        headers=_auth(lecturer_token),
        json={"reason": "Second report"},
    )
    assert dup_rep.status_code == 409

    admin_notifs = client.get("/api/v1/notifications/", headers=_auth(admin_token)).get_json()["data"]
    assert admin_notifs["unread_count"] >= 1

    # Admin removes resource via moderation resolution
    resolve = client.post(
        f"/api/v1/academic-resources/admin/reports/{report_id}/resolve",
        headers=_auth(admin_token),
        json={"action": "REMOVE_RESOURCE", "resolution_note": "Confirmed outdated copy."},
    )
    assert resolve.status_code == 200
    assert resolve.get_json()["data"]["report"]["status"] == "RESOLVED"

    # Removed resource hidden & non-downloadable by ordinary users (but visible to Admin)
    assert (
        client.get(f"/api/v1/academic-resources/{res1_id}", headers=_auth(lecturer_token)).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/academic-resources/{res1_id}/download", headers=_auth(lecturer_token)).status_code
        == 403
    )
    assert (
        client.get("/api/v1/dashboard/summary", headers=_auth(student_token)).get_json()["data"]["summary"]["activity"]["academic_resources"]
        == 0
    )
    admin_all = client.get(
        "/api/v1/academic-resources/?include_removed=true", headers=_auth(admin_token)
    ).get_json()["data"]["resources"]
    assert any(r["id"] == res1_id and r["status"] == "REMOVED" for r in admin_all)

    # Admin can restore
    restore = client.post(
        f"/api/v1/academic-resources/{res1_id}/restore",
        headers=_auth(admin_token),
        json={"note": "Updated copy approved."},
    )
    assert restore.status_code == 200
    assert restore.get_json()["data"]["resource"]["status"] == "ACTIVE"

    # Uploader can edit & soft-remove their own resource
    edit = client.patch(
        f"/api/v1/academic-resources/{res2_id}",
        headers=_auth(lecturer_token),
        json={"title": "Signals Formula Sheet v2"},
    )
    assert edit.status_code == 200
    assert edit.get_json()["data"]["resource"]["title"] == "Signals Formula Sheet v2"
    assert (
        client.delete(
            f"/api/v1/academic-resources/{res2_id}", headers=_auth(lecturer_token)
        ).status_code
        == 200
    )
