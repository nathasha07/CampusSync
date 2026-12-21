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
        ["FACCS002", "Jamil", "jamil@example.com", "CSE", "HOD", 9800000003]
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
    assert "no-store" in dl_once.headers.get("Cache-Control", "")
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
