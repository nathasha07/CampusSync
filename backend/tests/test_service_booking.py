"""Phase 10 tests for Campus Service Booking catalogue, HOD routing, RBAC, and PDF letters."""

from io import BytesIO
import json

import openpyxl

from app.extensions import db
from app.models import (
    CampusService,
    Department,
    FacultyDesignation,
    FacultyProfile,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.services.service_booking_service import seed_default_services
from app.utils.security import hash_password

VALID_PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
    b"2 0 obj<< /Type /Pages /Kids [] /Count 0 >>endobj\n"
    b"%%EOF\n"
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


def _seed_extra_actors(app, cse_dept_id: int) -> dict:
    """Create another CSE student, an ECE dept with HOD, and a dept without an HOD."""
    with app.app_context():
        ece = Department(code="ECE", name="Electronics and Communication")
        no_hod_dept = Department(code="MECH", name="Mechanical Engineering")
        db.session.add_all([ece, no_hod_dept])
        db.session.flush()

        def make_user(email: str, name: str, role: SystemRole) -> User:
            u = User(
                email=email,
                password_hash=hash_password("Campus@1234"),
                role=role,
                is_active=True,
                must_change_password=False,
            )
            db.session.add(u)
            db.session.flush()
            db.session.add(UserProfile(user_id=u.id, full_name=name))
            return u

        other_student = make_user("student2@campus.edu", "Other CSE Student", SystemRole.STUDENT)
        db.session.add(
            StudentProfile(
                user_id=other_student.id,
                student_id="CS2024010",
                department_id=cse_dept_id,
                semester=4,
                admission_year=2024,
            )
        )

        ece_hod = make_user("ecehod@campus.edu", "Dr. Anita ECE HOD", SystemRole.FACULTY)
        db.session.add(
            FacultyProfile(
                user_id=ece_hod.id,
                faculty_id="FACEC900",
                department_id=ece.id,
                designation=FacultyDesignation.HOD,
            )
        )

        mech_student = make_user("mechstu@campus.edu", "Mech Student", SystemRole.STUDENT)
        db.session.add(
            StudentProfile(
                user_id=mech_student.id,
                student_id="ME2024001",
                department_id=no_hod_dept.id,
                semester=4,
                admission_year=2024,
            )
        )

        db.session.commit()
        return {
            "other_student_email": other_student.email,
            "ece_dept_id": ece.id,
            "ece_hod_email": ece_hod.email,
            "mech_dept_id": no_hod_dept.id,
            "mech_student_email": mech_student.email,
        }


def test_seed_default_services_and_admin_catalogue_management(app, client, seed_users):
    expected_names = {
        "Seminar Hall",
        "Auditorium",
        "Computer Lab",
        "Projector",
        "Microphone",
        "Sound System",
        "EC Seminar Hall",
        "CS Seminar Hall",
        "ASAP Room",
        "EEE Seminar Hall",
        "Mini Auditorium",
        "Mechanical Seminar Hall",
        "Civil Seminar Hall",
    }

    with app.app_context():
        assert seed_default_services() == 13
        assert seed_default_services() == 0  # idempotent
        names = {s.name for s in CampusService.query.all()}
        assert names == expected_names

    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Students can read active catalogue, but cannot modify it
    cat_resp = client.get("/api/v1/services/catalogue", headers=_auth(student_token))
    assert cat_resp.status_code == 200
    assert len(cat_resp.get_json()["data"]["services"]) == 13
    assert (
        client.post(
            "/api/v1/services/catalogue",
            headers=_auth(student_token),
            json={"name": "Drone Lab", "category": "FACILITY"},
        ).status_code
        == 403
    )

    # Admin creates, duplicates rejected, updates, deactivates
    create_resp = client.post(
        "/api/v1/services/catalogue",
        headers=_auth(admin_token),
        json={
            "name": "IoT Lab",
            "category": "FACILITY",
            "description": "Embedded systems and IoT workshop lab.",
        },
    )
    assert create_resp.status_code == 201
    svc_id = create_resp.get_json()["data"]["service"]["id"]

    dup_resp = client.post(
        "/api/v1/services/catalogue",
        headers=_auth(admin_token),
        json={"name": "iot lab", "category": "FACILITY"},
    )
    assert dup_resp.status_code == 409

    patch_resp = client.patch(
        f"/api/v1/services/catalogue/{svc_id}",
        headers=_auth(admin_token),
        json={"is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["data"]["service"]["is_active"] is False

    # Inactive service hidden from students, visible to admins with include_inactive=true
    stu_list = client.get("/api/v1/services/catalogue", headers=_auth(student_token)).get_json()[
        "data"
    ]["services"]
    assert all(s["name"] != "IoT Lab" for s in stu_list)

    adm_list = client.get(
        "/api/v1/services/catalogue?include_inactive=true", headers=_auth(admin_token)
    ).get_json()["data"]["services"]
    assert any(s["name"] == "IoT Lab" and not s["is_active"] for s in adm_list)


def test_single_active_hod_per_department_enforcement(app, client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    with app.app_context():
        lecturer_id = User.query.filter_by(email=seed_users["lecturer_email"]).first().id

    # Cannot create a second active HOD in CSE
    create_second = client.post(
        "/api/v1/admin/users/",
        headers=_auth(admin_token),
        json={
            "email": "secondhod@campus.edu",
            "full_name": "Second HOD",
            "role": "FACULTY",
            "faculty_id": "FAC9999",
            "department_id": seed_users["department_id"],
            "designation": "HOD",
        },
    )
    assert create_second.status_code == 409
    assert create_second.get_json()["error"]["code"] == "HOD_ALREADY_EXISTS"

    # Cannot promote CSE lecturer to HOD while CSE already has an active HOD
    promote = client.patch(
        f"/api/v1/admin/users/{lecturer_id}",
        headers=_auth(admin_token),
        json={"designation": "HOD"},
    )
    assert promote.status_code == 409
    assert promote.get_json()["error"]["code"] == "HOD_ALREADY_EXISTS"

    # Excel import preview rejects a second active HOD in CSE and duplicate HOD in same file
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Faculty"
    ws.append(["Faculty ID", "Full Name", "Institutional Email", "Department", "Designation"])
    ws.append(["FACIMP1", "Extra CSE HOD", "extrahod@campus.edu", "CSE", "HOD"])
    buf = BytesIO()
    wb.save(buf)

    preview = client.post(
        "/api/v1/admin/imports/preview",
        headers=_auth(admin_token),
        data={
            "import_type": "FACULTY",
            "sheet_name": "Faculty",
            "mapping": json.dumps(
                {
                    "faculty_id": "Faculty ID",
                    "full_name": "Full Name",
                    "email": "Institutional Email",
                    "department": "Department",
                    "designation": "Designation",
                }
            ),
            "file": (BytesIO(buf.getvalue()), "hod_conflict.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert preview.status_code == 200
    invalid = preview.get_json()["data"]["invalid_rows"]
    assert len(invalid) == 1
    assert any("already has an active HOD" in e for e in invalid[0]["errors"])


def test_full_service_booking_workflow_rbac_and_pdf_security(app, client, seed_users):
    extra = _seed_extra_actors(app, seed_users["department_id"])
    with app.app_context():
        seed_default_services()
        seminar_id = CampusService.query.filter_by(name="CS Seminar Hall").first().id
        proj_id = CampusService.query.filter_by(name="Projector").first().id
        ece_hod_id = User.query.filter_by(email=extra["ece_hod_email"]).first().id

    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    other_student_token = _login(client, extra["other_student_email"], "Campus@1234")
    mech_student_token = _login(client, extra["mech_student_email"], "Campus@1234")
    lecturer_token = _login(client, seed_users["lecturer_email"], "Campus@1234")
    cse_hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    ece_hod_token = _login(client, extra["ece_hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    base_form = {
        "title": "AI Workshop 2027",
        "organizing_team": "CSE Coding Club",
        "purpose": "Hands-on LLM fundamentals session",
        "event_description": "Full-day technical workshop for S4 and S6 students.",
        "event_date": "2027-02-15",
        "start_time": "09:30",
        "end_time": "16:00",
        "venue": "CS Seminar Hall",
        "additional_requirements": "Need extension cords near podium.",
        "service_ids": json.dumps([seminar_id, proj_id]),
        # Spoofed client fields must be ignored by backend routing
        "department_id": str(extra["ece_dept_id"]),
        "assigned_hod_user_id": str(ece_hod_id),
    }

    # Non-student cannot submit
    assert (
        client.post(
            "/api/v1/services/requests",
            headers=_auth(lecturer_token),
            data={**base_form, "request_letter": (BytesIO(VALID_PDF_BYTES), "letter.pdf")},
            content_type="multipart/form-data",
        ).status_code
        == 403
    )

    # Rejects missing letter, non-PDF extension, spoofed PDF magic bytes, and bad time range
    assert (
        client.post(
            "/api/v1/services/requests",
            headers=_auth(student_token),
            data=base_form,
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/services/requests",
            headers=_auth(student_token),
            data={**base_form, "request_letter": (BytesIO(b"fake"), "letter.png")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/services/requests",
            headers=_auth(student_token),
            data={**base_form, "request_letter": (BytesIO(b"not a pdf"), "letter.pdf")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/services/requests",
            headers=_auth(student_token),
            data={
                **base_form,
                "start_time": "16:00",
                "end_time": "10:00",
                "request_letter": (BytesIO(VALID_PDF_BYTES), "letter.pdf"),
            },
            content_type="multipart/form-data",
        ).status_code
        == 422
    )

    # Student in a department without an active HOD gets clear 422 NO_ACTIVE_HOD
    no_hod_resp = client.post(
        "/api/v1/services/requests",
        headers=_auth(mech_student_token),
        data={**base_form, "request_letter": (BytesIO(VALID_PDF_BYTES), "letter.pdf")},
        content_type="multipart/form-data",
    )
    assert no_hod_resp.status_code == 422
    assert no_hod_resp.get_json()["error"]["code"] == "NO_ACTIVE_HOD"

    # Valid submission ignores spoofed ECE values and routes strictly to CSE HOD
    create_resp = client.post(
        "/api/v1/services/requests",
        headers=_auth(student_token),
        data={**base_form, "request_letter": (BytesIO(VALID_PDF_BYTES), "hod-letter.pdf")},
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 201
    req = create_resp.get_json()["data"]["request"]
    req_id = req["id"]
    assert req["status"] == "PENDING"
    assert req["department"]["code"] == "CSE"
    assert req["assigned_hod_name"] == "Dr. Rajesh HOD"
    assert len(req["services"]) == 2
    assert len(req["history"]) == 1

    # Notifications sent to student and CSE HOD (not ECE HOD)
    assert (
        client.get("/api/v1/notifications/", headers=_auth(student_token)).get_json()["data"][
            "unread_count"
        ]
        >= 1
    )
    assert (
        client.get("/api/v1/notifications/", headers=_auth(cse_hod_token)).get_json()["data"][
            "unread_count"
        ]
        >= 1
    )
    assert (
        client.get("/api/v1/notifications/", headers=_auth(ece_hod_token)).get_json()["data"][
            "unread_count"
        ]
        == 0
    )

    # Strict RBAC & document privacy checks
    for blocked_token in (other_student_token, lecturer_token, ece_hod_token):
        assert (
            client.get(f"/api/v1/services/requests/{req_id}", headers=_auth(blocked_token)).status_code
            == 403
        )
        assert (
            client.get(req["letter_url"], headers=_auth(blocked_token)).status_code == 403
        )
        assert (
            client.post(
                f"/api/v1/services/requests/{req_id}/approve", headers=_auth(blocked_token)
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/services/requests/{req_id}/reject",
                headers=_auth(blocked_token),
                json={"reason": "Not authorized"},
            ).status_code
            == 403
        )

    # Student cannot approve own request
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/approve", headers=_auth(student_token)
        ).status_code
        == 403
    )

    # Admin has read-only access to view/list/preview/download PDF, CANNOT approve/reject
    assert (
        client.get("/api/v1/services/requests?scope=all", headers=_auth(admin_token)).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/services/requests/{req_id}", headers=_auth(admin_token)).status_code
        == 200
    )
    admin_pdf = client.get(req["letter_url"], headers=_auth(admin_token))
    assert admin_pdf.status_code == 200
    assert admin_pdf.mimetype == "application/pdf"
    assert "no-store" in admin_pdf.headers.get("Cache-Control", "")
    assert admin_pdf.headers.get("X-Content-Type-Options") == "nosniff"
    admin_dl = client.get(f"{req['letter_url']}?download=1", headers=_auth(admin_token))
    assert admin_dl.status_code == 200
    assert "attachment" in admin_dl.headers.get("Content-Disposition", "")
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/approve", headers=_auth(admin_token)
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/reject",
            headers=_auth(admin_token),
            json={"reason": "Admin cannot reject"},
        ).status_code
        == 403
    )

    # Live dashboard counts reflect PENDING request
    assert (
        client.get("/api/v1/dashboard/summary", headers=_auth(admin_token)).get_json()["data"][
            "summary"
        ]["module_queues"]["pending_service_requests"]
        == 1
    )
    assert (
        client.get("/api/v1/dashboard/summary", headers=_auth(cse_hod_token)).get_json()["data"][
            "summary"
        ]["hod_service_requests"]["pending"]
        == 1
    )
    assert (
        client.get("/api/v1/dashboard/summary", headers=_auth(student_token)).get_json()["data"][
            "summary"
        ]["activity"]["pending_service_requests"]
        == 1
    )

    # CSE HOD rejects: empty reason blocked (400); non-empty reason succeeds
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/reject",
            headers=_auth(cse_hod_token),
            json={"reason": "   "},
        ).status_code
        == 400
    )
    reject_resp = client.post(
        f"/api/v1/services/requests/{req_id}/reject",
        headers=_auth(cse_hod_token),
        json={"reason": "Hall is reserved for university exam."},
    )
    assert reject_resp.status_code == 200
    rejected = reject_resp.get_json()["data"]["request"]
    assert rejected["status"] == "REJECTED"
    assert rejected["rejection_reason"] == "Hall is reserved for university exam."
    assert rejected["decided_at"] is not None
    assert rejected["decided_by_name"] == "Dr. Rajesh HOD"

    # Cannot approve/reject/cancel an already decided request
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/approve", headers=_auth(cse_hod_token)
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/services/requests/{req_id}/cancel", headers=_auth(student_token)
        ).status_code
        == 400
    )

    # Second request: CSE HOD approves
    req2 = client.post(
        "/api/v1/services/requests",
        headers=_auth(student_token),
        data={
            **base_form,
            "title": "CodeSprint Briefing",
            "request_letter": (BytesIO(VALID_PDF_BYTES), "briefing.pdf"),
        },
        content_type="multipart/form-data",
    ).get_json()["data"]["request"]
    approve_resp = client.post(
        f"/api/v1/services/requests/{req2['id']}/approve",
        headers=_auth(cse_hod_token),
        json={"note": "Approved for afternoon slot."},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.get_json()["data"]["request"]
    assert approved["status"] == "APPROVED"
    assert approved["decided_at"] is not None

    # Third request: student cancels while PENDING
    req3 = client.post(
        "/api/v1/services/requests",
        headers=_auth(student_token),
        data={
            **base_form,
            "title": "Cancelled Meetup",
            "request_letter": (BytesIO(VALID_PDF_BYTES), "cancel.pdf"),
        },
        content_type="multipart/form-data",
    ).get_json()["data"]["request"]
    cancel_resp = client.post(
        f"/api/v1/services/requests/{req3['id']}/cancel",
        headers=_auth(student_token),
        json={"note": "Event postponed."},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.get_json()["data"]["request"]["status"] == "CANCELLED"

    # HOD dashboard summary reflects 0 pending, 1 approved, 1 rejected
    hod_counts = client.get("/api/v1/dashboard/summary", headers=_auth(cse_hod_token)).get_json()[
        "data"
    ]["summary"]["hod_service_requests"]
    assert hod_counts == {"pending": 0, "approved": 1, "rejected": 1}
