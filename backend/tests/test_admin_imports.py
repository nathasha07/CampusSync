"""Phase 3 tests for department management, admin user CRUD, and configurable Excel imports."""

from io import BytesIO
import json

import openpyxl

from app.models import FacultyDesignation, SystemRole, User


def _login(client, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200
    return resp.get_json()["data"]["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _build_sample_workbook_bytes() -> bytes:
    """Create a multi-sheet .xlsx matching the user's sample format with edge cases."""
    wb = openpyxl.Workbook()

    ws_students = wb.active
    ws_students.title = "Students"
    ws_students.append(
        [
            "Register No.",
            "Name",
            "Department",
            "Year",
            "Admission Year",
            "Phone no.",
            "Email",
            "Gender",
        ]
    )
    ws_students.append(
        ["TLY23CS001", "Aravind", "CSE", 4, 2023, 8908767890, "abc@gmail.com", "M"]
    )
    ws_students.append(
        ["TLY24EC008", "Aishwarya R", "ECE", 3, 2024, 6543298765, "aish@gmail.com", "F"]
    )
    ws_students.append(
        ["TLY25CS005", "Fathima", "CSE", 2, 2025, 8000000023, "fathi@gmail.com", "F"]
    )
    ws_students.append(
        ["TLY26EE067", "Vinod", "EEE", 1, 2026, 8900000005, "vinod123@example.com", "M"]
    )

    ws_faculty = wb.create_sheet("Faculty")
    ws_faculty.append(
        ["Fcaulty ID", "Name", "Email", "Department", "Designation", "Phone"]
    )
    ws_faculty.append(
        ["FACCS001", "Priya", "priya1@gmail.com", "CSE", "Lecturer", 9000000001]
    )
    ws_faculty.append(
        ["FACEC002", "Manisha", "Mani@example.com", "ECE", "Lecturer", 9100000003]
    )
    ws_faculty.append(
        ["FACCE004", "Benoy", "benoy@example.com", "CE", "HOD", 9100000004]
    )
    ws_faculty.append(
        ["FACCE002", "Thomas", "thomas@example.com", "CE", "Lecturer", 9100000005]
    )
    ws_faculty.append(
        ["FACCS002", "Jamil", "jamil@example.com", "IT", "HOD", 9800000003]
    )

    ws_depts = wb.create_sheet("Departments")
    ws_depts.append(["Department Code", "Department Names"])
    ws_depts.append(["CSE", "Computer Science and Engineering"])
    ws_depts.append(["ECE", "Electronics and Communications Engineering"])
    ws_depts.append(["EEE", "Electrical and Electronics Engineering"])
    ws_depts.append(["IT", "Information Technology and Engineering"])
    ws_depts.append(["MECH", "Mechanical Engineering"])
    ws_depts.append(["CIVIL", "Civil Engineering"])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_non_admins_blocked_from_admin_endpoints(client, seed_users):
    for key in ("student_email", "lecturer_email", "hod_email"):
        token = _login(client, seed_users[key], "Campus@1234")
        assert (
            client.post(
                "/api/v1/departments/",
                headers=_auth(token),
                json={"code": "AI", "name": "Artificial Intelligence"},
            ).status_code
            == 403
        )
        assert (
            client.get("/api/v1/admin/users/", headers=_auth(token)).status_code == 403
        )
        assert (
            client.get("/api/v1/admin/imports/batches", headers=_auth(token)).status_code
            == 403
        )


def test_department_crud_flow(client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    create_resp = client.post(
        "/api/v1/departments/",
        headers=_auth(admin_token),
        json={"code": "ece", "name": "Electronics & Communication"},
    )
    assert create_resp.status_code == 201
    dept_id = create_resp.get_json()["data"]["department"]["id"]
    assert create_resp.get_json()["data"]["department"]["code"] == "ECE"

    dup_resp = client.post(
        "/api/v1/departments/",
        headers=_auth(admin_token),
        json={"code": "ECE", "name": "Duplicate"},
    )
    assert dup_resp.status_code == 409

    patch_resp = client.patch(
        f"/api/v1/departments/{dept_id}",
        headers=_auth(admin_token),
        json={"is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["data"]["department"]["is_active"] is False

    # Active-only listing excludes inactive department
    list_active = client.get("/api/v1/departments/", headers=_auth(admin_token))
    codes_active = [d["code"] for d in list_active.get_json()["data"]["departments"]]
    assert "ECE" not in codes_active


def test_multi_sheet_excel_import_with_mapping_and_one_time_report(app, client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    workbook_bytes = _build_sample_workbook_bytes()

    # 1. Inspect and confirm Departments sheet (CSE already exists -> 1 skipped, 5 created)
    dept_inspect = client.post(
        "/api/v1/admin/imports/inspect",
        headers=_auth(admin_token),
        data={
            "import_type": "DEPARTMENT",
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert dept_inspect.status_code == 200
    dept_info = dept_inspect.get_json()["data"]
    assert dept_info["selected_sheet"] == "Departments"
    assert dept_info["suggested_mapping"] == {
        "code": "Department Code",
        "name": "Department Names",
    }

    dept_confirm = client.post(
        "/api/v1/admin/imports/confirm",
        headers=_auth(admin_token),
        data={
            "import_type": "DEPARTMENT",
            "sheet_name": "Departments",
            "mapping": json.dumps(dept_info["suggested_mapping"]),
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert dept_confirm.status_code == 201
    assert dept_confirm.get_json()["data"]["batch"]["created_count"] == 5
    assert dept_confirm.get_json()["data"]["batch"]["skipped_count"] == 1

    # 2. Inspect Students sheet (handles Register No., Year, Phone no., Gender)
    stu_inspect = client.post(
        "/api/v1/admin/imports/inspect",
        headers=_auth(admin_token),
        data={
            "import_type": "STUDENT",
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert stu_inspect.status_code == 200
    stu_mapping = stu_inspect.get_json()["data"]["suggested_mapping"]
    assert stu_mapping["student_id"] == "Register No."
    assert stu_mapping["academic_year"] == "Year"
    assert stu_mapping["phone"] == "Phone no."
    assert stu_mapping["gender"] == "Gender"

    stu_confirm = client.post(
        "/api/v1/admin/imports/confirm",
        headers=_auth(admin_token),
        data={
            "import_type": "STUDENT",
            "sheet_name": "Students",
            "mapping": json.dumps(stu_mapping),
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert stu_confirm.status_code == 201
    stu_data = stu_confirm.get_json()["data"]
    assert stu_data["batch"]["created_count"] == 4
    report_token = stu_data["credential_report_token"]
    assert report_token

    # Download credential report ONCE
    dl_once = client.get(
        f"/api/v1/admin/imports/credential-reports/{report_token}",
        headers=_auth(admin_token),
    )
    assert dl_once.status_code == 200
    assert dl_once.headers.get("X-Content-Type-Options") == "nosniff"
    assert (
        dl_once.headers.get("Cache-Control")
        == "no-store, no-cache, must-revalidate, max-age=0"
    )
    assert dl_once.headers.get("Pragma") == "no-cache"
    wb_creds = openpyxl.load_workbook(BytesIO(dl_once.data))
    rows = list(wb_creds.active.iter_rows(values_only=True))
    assert len(rows) == 5  # header + 4 students
    aravind_temp_pw = rows[1][6]
    assert len(aravind_temp_pw) >= 10

    # Second download attempt must fail with 410 GONE
    dl_twice = client.get(
        f"/api/v1/admin/imports/credential-reports/{report_token}",
        headers=_auth(admin_token),
    )
    assert dl_twice.status_code == 410

    # Imported student can log in with temp password and is forced to change it
    stu_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "TLY23CS001", "password": aravind_temp_pw},
    )
    assert stu_login.status_code == 200
    assert stu_login.get_json()["data"]["must_change_password"] is True

    # 3. Inspect & preview Faculty sheet (catches typo header 'Fcaulty ID' and flags unknown 'CE' dept)
    fac_inspect = client.post(
        "/api/v1/admin/imports/inspect",
        headers=_auth(admin_token),
        data={
            "import_type": "FACULTY",
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert fac_inspect.status_code == 200
    fac_mapping = fac_inspect.get_json()["data"]["suggested_mapping"]
    assert fac_mapping["faculty_id"] == "Fcaulty ID"

    fac_preview = client.post(
        "/api/v1/admin/imports/preview",
        headers=_auth(admin_token),
        data={
            "import_type": "FACULTY",
            "sheet_name": "Faculty",
            "mapping": json.dumps(fac_mapping),
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert fac_preview.status_code == 200
    preview_data = fac_preview.get_json()["data"]
    assert preview_data["summary"]["valid_count"] == 3
    assert preview_data["summary"]["invalid_count"] == 2
    assert "Unknown department 'CE'" in preview_data["invalid_rows"][0]["errors"][0]

    fac_confirm = client.post(
        "/api/v1/admin/imports/confirm",
        headers=_auth(admin_token),
        data={
            "import_type": "FACULTY",
            "sheet_name": "Faculty",
            "mapping": json.dumps(fac_mapping),
            "file": (BytesIO(workbook_bytes), "sample_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert fac_confirm.status_code == 201
    fac_batch = fac_confirm.get_json()["data"]["batch"]
    assert fac_batch["created_count"] == 3
    assert fac_batch["skipped_count"] == 2

    # Downloadable error report contains the 2 invalid CE rows
    err_dl = client.get(
        f"/api/v1/admin/imports/batches/{fac_batch['id']}/errors",
        headers=_auth(admin_token),
    )
    assert err_dl.status_code == 200
    assert err_dl.headers.get("X-Content-Type-Options") == "nosniff"
    assert err_dl.headers.get("Cache-Control") == "no-store"
    wb_errs = openpyxl.load_workbook(BytesIO(err_dl.data))
    assert len(list(wb_errs.active.iter_rows(values_only=True))) == 3

    # Verify Jamil was created as FACULTY + HOD (never ADMINISTRATOR)
    with app.app_context():
        jamil = User.query.filter_by(email="jamil@example.com").first()
        assert jamil is not None
        assert jamil.role == SystemRole.FACULTY
        assert jamil.faculty_profile.designation == FacultyDesignation.HOD


def test_duplicate_detection_in_file_and_admin_user_management(client, seed_users):
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Test single-user creation, search, deactivation, and password reset
    create_resp = client.post(
        "/api/v1/admin/users/",
        headers=_auth(admin_token),
        json={
            "email": "newstudent@campus.edu",
            "full_name": "New Student",
            "role": "STUDENT",
            "student_id": "CS2026999",
            "department_id": seed_users["department_id"],
            "semester": 1,
            "admission_year": 2026,
        },
    )
    assert create_resp.status_code == 201
    user_payload = create_resp.get_json()["data"]["user"]
    new_user_id = user_payload["id"]
    assert "password_hash" not in user_payload
    assert "temporary_password" not in user_payload

    # Duplicate email and duplicate ID within an uploaded Excel file are both caught
    dup_wb = openpyxl.Workbook()
    ws = dup_wb.active
    ws.title = "Students"
    ws.append(["Student ID", "Full Name", "Institutional Email", "Department", "Semester", "Admission Year"])
    ws.append(["CS2026001", "Alice", "alice@campus.edu", "CSE", 1, 2026])
    ws.append(["CS2026001", "Alice Twin", "alice@campus.edu", "CSE", 1, 2026])
    dup_buf = BytesIO()
    dup_wb.save(dup_buf)

    dup_preview = client.post(
        "/api/v1/admin/imports/preview",
        headers=_auth(admin_token),
        data={
            "import_type": "STUDENT",
            "sheet_name": "Students",
            "mapping": json.dumps(
                {
                    "student_id": "Student ID",
                    "full_name": "Full Name",
                    "email": "Institutional Email",
                    "department": "Department",
                    "semester": "Semester",
                    "admission_year": "Admission Year",
                }
            ),
            "file": (BytesIO(dup_buf.getvalue()), "dups.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert dup_preview.status_code == 200
    dup_data = dup_preview.get_json()["data"]
    assert dup_data["summary"]["valid_count"] == 1
    assert dup_data["summary"]["invalid_count"] == 1
    assert any("Duplicate email" in e for e in dup_data["invalid_rows"][0]["errors"])
    assert any("Duplicate Student ID" in e for e in dup_data["invalid_rows"][0]["errors"])

    search_resp = client.get(
        "/api/v1/admin/users/?q=CS2026999",
        headers=_auth(admin_token),
    )
    assert search_resp.status_code == 200
    assert search_resp.get_json()["data"]["pagination"]["total"] == 1

    reset_resp = client.post(
        f"/api/v1/admin/users/{new_user_id}/reset-password",
        headers=_auth(admin_token),
    )
    assert reset_resp.status_code == 200
    reset_token = reset_resp.get_json()["data"]["credential_report_token"]
    assert reset_token

    # Template download works
    tpl_resp = client.get(
        "/api/v1/admin/imports/templates/STUDENT",
        headers=_auth(admin_token),
    )
    assert tpl_resp.status_code == 200
    assert tpl_resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert tpl_resp.headers.get("Cache-Control") == "no-store"

    # Invalid file extension rejected
    bad_file = client.post(
        "/api/v1/admin/imports/inspect",
        headers=_auth(admin_token),
        data={
            "import_type": "STUDENT",
            "file": (BytesIO(b"not excel"), "bad.csv"),
        },
        content_type="multipart/form-data",
    )
    assert bad_file.status_code == 400
    assert bad_file.get_json()["error"]["code"] == "INVALID_FILE_TYPE"


def test_safe_department_deletion_rules(app, client, seed_users):
    from datetime import date, time, timedelta
    from app.extensions import db
    from app.models.base import utcnow
    from app.models import (
        AcademicResource,
        AcademicResourceStatus,
        AcademicResourceType,
        AuditLog,
        Bulletin,
        BulletinStatus,
        BulletinType,
        CampusBuilding,
        CampusFloor,
        CampusRoom,
        Complaint,
        ComplaintCategory,
        ComplaintStatus,
        Department,
        RoomType,
        ServiceRequest,
        ServiceRequestStatus,
        User,
    )

    student_token = _login(client, seed_users["student_email"], "Campus@1234")
    hod_token = _login(client, seed_users["hod_email"], "Campus@1234")
    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")

    # Create a temporary test department
    temp_resp = client.post(
        "/api/v1/departments/",
        headers=_auth(admin_token),
        json={"code": "TMP", "name": "Temporary Dept"},
    )
    assert temp_resp.status_code == 201
    temp_id = temp_resp.get_json()["data"]["department"]["id"]

    # Non-admins cannot delete
    assert client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(student_token)).status_code == 403
    assert client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(hod_token)).status_code == 403

    # Active department cannot be deleted
    active_del = client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(admin_token))
    assert active_del.status_code == 400
    assert active_del.get_json()["error"]["code"] == "DEPARTMENT_ACTIVE"

    # Deactivate CSE (has student, lecturer, HOD) -> still blocked with 409
    cse_id = seed_users["department_id"]
    assert client.patch(
        f"/api/v1/departments/{cse_id}",
        headers=_auth(admin_token),
        json={"is_active": False},
    ).status_code == 200
    cse_del = client.delete(f"/api/v1/departments/{cse_id}", headers=_auth(admin_token))
    assert cse_del.status_code == 409
    assert cse_del.get_json()["error"]["code"] == "DEPARTMENT_IN_USE"
    assert cse_del.get_json()["error"]["details"]["students"] >= 1
    assert cse_del.get_json()["error"]["details"]["faculty"] >= 1
    assert cse_del.get_json()["error"]["details"]["hods"] >= 1

    # Deactivate TMP and test blocking by academic_resources, service_requests, bulletins, complaints
    assert client.patch(
        f"/api/v1/departments/{temp_id}",
        headers=_auth(admin_token),
        json={"is_active": False},
    ).status_code == 200

    with app.app_context():
        admin_id = User.query.filter_by(email=seed_users["admin_email"]).first().id
        stu_id = User.query.filter_by(email=seed_users["student_email"]).first().id
        ar = AcademicResource(
            uploader_id=admin_id,
            department_id=temp_id,
            semester=1,
            subject_name="Temp",
            title="Temp Note",
            description="Temp",
            resource_type=AcademicResourceType.NOTES,
            file_filename="temp_note_unique_1.pdf",
            original_filename="temp.pdf",
            file_extension=".pdf",
            file_size_bytes=100,
            mime_type="application/pdf",
            status=AcademicResourceStatus.REMOVED,
        )
        sr = ServiceRequest(
            requester_id=stu_id,
            department_id=temp_id,
            title="Temp Request",
            organizing_team="Team",
            purpose="Test",
            event_description="Desc",
            event_date=date(2027, 1, 10),
            start_time=time(9, 0),
            end_time=time(10, 0),
            letter_filename="temp_letter_unique_1.pdf",
            status=ServiceRequestStatus.CANCELLED,
        )
        bl = Bulletin(
            author_id=admin_id,
            content_type=BulletinType.NOTICE,
            title="Temp Notice",
            description="Desc",
            category="ACADEMIC",
            department_id=temp_id,
            target_audience="DEPARTMENT",
            expires_at=utcnow() + timedelta(days=7),
            status=BulletinStatus.PUBLISHED,
        )
        cp = Complaint(
            reporter_id=stu_id,
            title="Temp Complaint",
            description="Desc",
            category=ComplaintCategory.OTHER,
            assigned_department_id=temp_id,
            status=ComplaintStatus.SUBMITTED,
        )
        bld = CampusBuilding(code="TMPB", name="Temp Building", is_active=False)
        db.session.add(bld)
        db.session.flush()
        flr = CampusFloor(building_id=bld.id, floor_number=0, label="Ground", is_active=False)
        db.session.add(flr)
        db.session.flush()
        rm = CampusRoom(
            floor_id=flr.id,
            department_id=temp_id,
            room_number="T-101",
            name="Temp Room",
            room_type=RoomType.CLASSROOM,
        )
        db.session.add_all([ar, sr, bl, cp, rm])
        db.session.commit()
        ar_id, sr_id, bl_id, cp_id, rm_id, flr_id, bld_id = (
            ar.id,
            sr.id,
            bl.id,
            cp.id,
            rm.id,
            flr.id,
            bld.id,
        )

    blocked = client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(admin_token))
    assert blocked.status_code == 409
    details = blocked.get_json()["error"]["details"]
    assert details["academic_resources"] == 1
    assert details["service_requests"] == 1
    assert details["bulletins"] == 1
    assert details["complaints"] == 1
    assert details["rooms"] == 1

    # Clean up temporary linked records so TMP can be permanently deleted
    with app.app_context():
        db.session.delete(db.session.get(AcademicResource, ar_id))
        db.session.delete(db.session.get(ServiceRequest, sr_id))
        db.session.delete(db.session.get(Bulletin, bl_id))
        db.session.delete(db.session.get(Complaint, cp_id))
        db.session.delete(db.session.get(CampusRoom, rm_id))
        db.session.delete(db.session.get(CampusFloor, flr_id))
        db.session.delete(db.session.get(CampusBuilding, bld_id))
        db.session.commit()

    ok_del = client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(admin_token))
    assert ok_del.status_code == 200
    assert ok_del.get_json()["data"]["deleted_department"]["code"] == "TMP"

    # Confirm permanently gone and audited; CSE still intact
    assert client.delete(f"/api/v1/departments/{temp_id}", headers=_auth(admin_token)).status_code == 404
    with app.app_context():
        assert db.session.get(Department, temp_id) is None
        assert db.session.get(Department, cse_id) is not None
        assert AuditLog.query.filter_by(action="DEPARTMENT_DELETED", entity_id=str(temp_id)).first() is not None


def test_admin_users_strict_integer_and_payload_validation(app, client, seed_users):
    from app.extensions import db

    admin_token = _login(client, seed_users["admin_email"], "Campus@1234")
    dept_id = seed_users["department_id"]

    # 1. Invalid Unicode department_id filter on GET must not return 500
    unicode_resp = client.get(
        "/api/v1/admin/users/?department_id=²", headers=_auth(admin_token)
    )
    assert unicode_resp.status_code == 200
    assert isinstance(unicode_resp.get_json()["data"]["users"], list)

    # 2. Non-object JSON payloads on POST return 422
    for bad_body in ([], ["x"], "not-an-object", 42, True):
        resp = client.post(
            "/api/v1/admin/users/",
            headers=_auth(admin_token),
            json=bad_body,
        )
        assert resp.status_code == 422, f"POST body={bad_body!r} -> {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 3. Malformed integer inputs rejected with 422 on STUDENT create (never 500, never bool/float coercion)
    bad_ints = ("abc", "4.5", "²", "-1", "0", 0, -2, 1.5, True, False, [1], {"id": 1})
    for field in ("department_id", "admission_year", "semester", "academic_year"):
        for bad_val in bad_ints:
            payload = {
                "email": f"bad_{field}_{str(type(bad_val).__name__)}_{id(bad_val)}@campus.edu",
                "full_name": "Bad Input Student",
                "role": "STUDENT",
                "student_id": f"BAD-{field[:3]}-{abs(hash((field, repr(bad_val)))) % 100000}",
                "department_id": dept_id,
                "admission_year": 2025,
                "semester": 4,
                "academic_year": 2,
                field: bad_val,
            }
            resp = client.post(
                "/api/v1/admin/users/",
                headers=_auth(admin_token),
                json=payload,
            )
            assert resp.status_code == 422, f"POST {field}={bad_val!r} -> {resp.status_code}"
            assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 4. Malformed department_id rejected with 422 on FACULTY create
    for bad_val in ("abc", "²", 1.2, True, False, [1], {}, 0):
        resp = client.post(
            "/api/v1/admin/users/",
            headers=_auth(admin_token),
            json={
                "email": "badfac@campus.edu",
                "full_name": "Bad Fac",
                "role": "FACULTY",
                "faculty_id": "BFAC-1",
                "department_id": bad_val,
            },
        )
        assert resp.status_code == 422, f"FACULTY department_id={bad_val!r} -> {resp.status_code}"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 5. Valid ASCII numeric strings & blank/None optional fields succeed on create
    ok_stu = client.post(
        "/api/v1/admin/users/",
        headers=_auth(admin_token),
        json={
            "email": "valid.int.stu@campus.edu",
            "full_name": "Valid Int Student",
            "role": "STUDENT",
            "student_id": "VIS-2026-01",
            "department_id": f" {dept_id} ",
            "admission_year": "2026",
            "semester": "",
            "academic_year": None,
        },
    )
    assert ok_stu.status_code == 201
    created = ok_stu.get_json()["data"]["user"]
    stu_uid = created["id"]
    assert created["department"]["id"] == dept_id
    assert created["semester"] is None
    assert created["academic_year"] is None

    # 6. Valid ASCII numeric strings update student cleanly; omitting keeps existing values
    upd_ok = client.patch(
        f"/api/v1/admin/users/{stu_uid}",
        headers=_auth(admin_token),
        json={"semester": " 5 ", "academic_year": "3"},
    )
    assert upd_ok.status_code == 200
    assert upd_ok.get_json()["data"]["user"]["semester"] == 5
    assert upd_ok.get_json()["data"]["user"]["academic_year"] == 3

    keep_ok = client.patch(
        f"/api/v1/admin/users/{stu_uid}",
        headers=_auth(admin_token),
        json={"full_name": "Renamed Student"},
    )
    assert keep_ok.status_code == 200
    assert keep_ok.get_json()["data"]["user"]["semester"] == 5
    assert keep_ok.get_json()["data"]["user"]["academic_year"] == 3

    # 7. Non-object JSON bodies on PATCH return 422
    for bad_body in ([], ["x"], "str", 99, False):
        resp = client.patch(
            f"/api/v1/admin/users/{stu_uid}",
            headers=_auth(admin_token),
            json=bad_body,
        )
        assert resp.status_code == 422
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    # 8. Failed PATCH does NOT partially modify existing user record
    for field in ("department_id", "semester", "academic_year"):
        for bad_val in ("abc", "²", 2.5, True, False, [1], {}, 0):
            resp = client.patch(
                f"/api/v1/admin/users/{stu_uid}",
                headers=_auth(admin_token),
                json={"full_name": "Should Not Persist", field: bad_val},
            )
            assert resp.status_code == 422, f"PATCH {field}={bad_val!r} -> {resp.status_code}"
            assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    with app.app_context():
        persisted = db.session.get(User, stu_uid)
        assert persisted.profile.full_name == "Renamed Student"
        assert persisted.student_profile.semester == 5
        assert persisted.student_profile.academic_year == 3
        assert persisted.student_profile.department_id == dept_id

    # 9. Valid explicit None clears optional semester/academic_year
    clear_ok = client.patch(
        f"/api/v1/admin/users/{stu_uid}",
        headers=_auth(admin_token),
        json={"semester": None, "academic_year": ""},
    )
    assert clear_ok.status_code == 200
    assert clear_ok.get_json()["data"]["user"]["semester"] is None
    assert clear_ok.get_json()["data"]["user"]["academic_year"] is None

    # 10. Faculty PATCH rejects invalid department_id with 422 without partial update
    with app.app_context():
        fac_user = User.query.filter_by(email=seed_users["lecturer_email"]).first()
        fac_uid = fac_user.id
        orig_fac_name = fac_user.profile.full_name
    for bad_val in ("abc", "²", 1.5, True, False, [1], {}):
        resp = client.patch(
            f"/api/v1/admin/users/{fac_uid}",
            headers=_auth(admin_token),
            json={"full_name": "Fac Should Not Change", "department_id": bad_val},
        )
        assert resp.status_code == 422
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"
    with app.app_context():
        assert db.session.get(User, fac_uid).profile.full_name == orig_fac_name
