"""Configurable Excel inspection, validation, transactional import, and reports."""

from io import BytesIO
import json
import re
from typing import Any

import openpyxl
import pandas as pd
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.department import Department
from app.models.import_batch import ImportBatch
from app.models.user import (
    FacultyDesignation,
    FacultyProfile,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.services.admin_user_service import create_one_time_credential_report
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.security import generate_temporary_password, hash_password

MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MB
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

TARGET_SCHEMAS: dict[str, list[dict[str, Any]]] = {
    "STUDENT": [
        {
            "key": "student_id",
            "label": "Student / Register ID",
            "required": True,
            "aliases": ["student id", "register no", "reg no", "roll no", "usn", "admission no"],
        },
        {
            "key": "full_name",
            "label": "Full Name",
            "required": True,
            "aliases": ["full name", "name", "student name"],
        },
        {
            "key": "email",
            "label": "Institutional Email",
            "required": True,
            "aliases": ["institutional email", "email", "email id", "mail"],
        },
        {
            "key": "department",
            "label": "Department",
            "required": True,
            "aliases": ["department", "dept", "department code", "branch"],
        },
        {
            "key": "semester",
            "label": "Semester",
            "required": False,
            "aliases": ["semester", "sem"],
        },
        {
            "key": "academic_year",
            "label": "Academic Year",
            "required": False,
            "aliases": ["year", "academic year", "study year"],
        },
        {
            "key": "admission_year",
            "label": "Admission Year",
            "required": True,
            "aliases": ["admission year", "batch", "year of admission", "joining year"],
        },
        {
            "key": "phone",
            "label": "Phone Number",
            "required": False,
            "aliases": ["phone", "phone no", "phone number", "mobile", "contact"],
        },
        {
            "key": "gender",
            "label": "Gender",
            "required": False,
            "aliases": ["gender", "sex"],
        },
    ],
    "FACULTY": [
        {
            "key": "faculty_id",
            "label": "Faculty ID",
            "required": True,
            "aliases": ["faculty id", "fcaulty id", "emp id", "employee id", "staff id"],
        },
        {
            "key": "full_name",
            "label": "Full Name",
            "required": True,
            "aliases": ["full name", "name", "faculty name"],
        },
        {
            "key": "email",
            "label": "Institutional Email",
            "required": True,
            "aliases": ["institutional email", "email", "email id", "mail"],
        },
        {
            "key": "department",
            "label": "Department",
            "required": True,
            "aliases": ["department", "dept", "department code"],
        },
        {
            "key": "designation",
            "label": "Designation (LECTURER / HOD)",
            "required": True,
            "aliases": ["designation", "position", "title", "role"],
        },
        {
            "key": "phone",
            "label": "Phone Number",
            "required": False,
            "aliases": ["phone", "phone no", "phone number", "mobile", "contact"],
        },
    ],
    "DEPARTMENT": [
        {
            "key": "code",
            "label": "Department Code",
            "required": True,
            "aliases": ["department code", "dept code", "code"],
        },
        {
            "key": "name",
            "label": "Department Name",
            "required": True,
            "aliases": ["department name", "department names", "name"],
        },
    ],
}


def _normalize_header(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.strip().lower()).strip()


def _validate_import_type(import_type: str) -> str:
    normalized = (import_type or "").strip().upper()
    if normalized not in TARGET_SCHEMAS:
        raise APIError(
            "import_type must be STUDENT, FACULTY, or DEPARTMENT.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    return normalized


def _validate_excel_bytes(filename: str, file_bytes: bytes) -> pd.ExcelFile:
    if not filename or not filename.lower().endswith(".xlsx"):
        raise APIError(
            "Only .xlsx Excel workbooks are supported.",
            status_code=400,
            code="INVALID_FILE_TYPE",
        )
    if len(file_bytes) == 0:
        raise APIError("Uploaded Excel file is empty.", status_code=400, code="EMPTY_FILE")
    if len(file_bytes) > MAX_IMPORT_BYTES:
        raise APIError(
            "Uploaded file exceeds the 5 MB limit.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )
    try:
        return pd.ExcelFile(BytesIO(file_bytes), engine="openpyxl")
    except Exception as exc:
        raise APIError(
            "Unable to read Excel workbook. Ensure it is a valid .xlsx file.",
            status_code=400,
            code="INVALID_EXCEL_FILE",
        ) from exc


def _pick_default_sheet(sheet_names: list[str], import_type: str) -> str:
    if not sheet_names:
        raise APIError("Excel workbook contains no sheets.", status_code=400, code="EMPTY_FILE")
    preferred = {
        "STUDENT": ("student", "students"),
        "FACULTY": ("faculty", "faculties", "staff"),
        "DEPARTMENT": ("department", "departments"),
    }[import_type]
    for name in sheet_names:
        if name.strip().lower() in preferred:
            return name
    return sheet_names[0]


def _read_sheet_dataframe(
    excel_file: pd.ExcelFile, sheet_name: str
) -> tuple[list[str], list[dict[str, str]]]:
    if sheet_name not in excel_file.sheet_names:
        raise APIError(
            f"Sheet '{sheet_name}' does not exist in this workbook.",
            status_code=400,
            code="INVALID_SHEET",
        )
    df = excel_file.parse(sheet_name=sheet_name, dtype=str, keep_default_na=False)
    # Drop completely empty rows and unnamed blank columns
    headers = [str(col).strip() for col in df.columns if not str(col).startswith("Unnamed:")]
    df = df[headers]
    rows: list[dict[str, str]] = []
    for _, series in df.iterrows():
        row_dict = {h: str(series[h]).strip() for h in headers}
        if any(val != "" for val in row_dict.values()):
            rows.append(row_dict)
    return headers, rows


def suggest_column_mapping(headers: list[str], import_type: str) -> dict[str, str]:
    """Suggest source Excel headers for canonical target fields."""
    schema = TARGET_SCHEMAS[import_type]
    norm_to_header = {_normalize_header(h): h for h in headers}
    mapping: dict[str, str] = {}
    used_headers: set[str] = set()

    for field in schema:
        for alias in field["aliases"]:
            matched = norm_to_header.get(alias)
            if matched and matched not in used_headers:
                mapping[field["key"]] = matched
                used_headers.add(matched)
                break
    return mapping


def inspect_excel_upload(
    filename: str,
    file_bytes: bytes,
    import_type_raw: str,
    requested_sheet: str | None = None,
) -> dict[str, Any]:
    """Inspect an Excel file's sheets, headers, suggested column mapping, and sample rows."""
    import_type = _validate_import_type(import_type_raw)
    excel_file = _validate_excel_bytes(filename, file_bytes)
    sheet_name = requested_sheet or _pick_default_sheet(excel_file.sheet_names, import_type)
    headers, rows = _read_sheet_dataframe(excel_file, sheet_name)

    return {
        "import_type": import_type,
        "sheets": excel_file.sheet_names,
        "selected_sheet": sheet_name,
        "headers": headers,
        "suggested_mapping": suggest_column_mapping(headers, import_type),
        "target_fields": [
            {"key": f["key"], "label": f["label"], "required": f["required"]}
            for f in TARGET_SCHEMAS[import_type]
        ],
        "total_rows": len(rows),
        "sample_rows": rows[:5],
    }


def _parse_optional_int(value: str, field_label: str, min_val: int, max_val: int, errors: list[str]) -> int | None:
    if not value:
        return None
    cleaned = value.rstrip(".0") if re.match(r"^\d+\.0+$", value) else value
    try:
        num = int(cleaned)
    except ValueError:
        errors.append(f"{field_label} '{value}' must be an integer.")
        return None
    if not (min_val <= num <= max_val):
        errors.append(f"{field_label} '{num}' must be between {min_val} and {max_val}.")
        return None
    return num


def _clean_phone(raw: str) -> str | None:
    if not raw:
        return None
    cleaned = raw[:-2] if re.match(r"^\d+\.0+$", raw) else raw
    return cleaned.strip()[:20] or None


def validate_import_rows(
    filename: str,
    file_bytes: bytes,
    import_type_raw: str,
    column_mapping: dict[str, str],
    sheet_name: str | None = None,
) -> dict[str, Any]:
    """Validate every row using the provided column mapping without writing to DB."""
    import_type = _validate_import_type(import_type_raw)
    excel_file = _validate_excel_bytes(filename, file_bytes)
    chosen_sheet = sheet_name or _pick_default_sheet(excel_file.sheet_names, import_type)
    headers, rows = _read_sheet_dataframe(excel_file, chosen_sheet)

    schema = TARGET_SCHEMAS[import_type]
    for field in schema:
        if field["required"] and not column_mapping.get(field["key"]):
            raise APIError(
                f"Required column mapping missing for '{field['label']}'.",
                status_code=400,
                code="MISSING_COLUMN_MAPPING",
            )
        mapped_col = column_mapping.get(field["key"])
        if mapped_col and mapped_col not in headers:
            raise APIError(
                f"Mapped column '{mapped_col}' not found in sheet '{chosen_sheet}'.",
                status_code=400,
                code="INVALID_COLUMN_MAPPING",
            )

    departments = Department.query.filter_by(is_active=True).all()
    dept_lookup: dict[str, Department] = {}
    for d in departments:
        dept_lookup[d.code.strip().lower()] = d
        dept_lookup[d.name.strip().lower()] = d
    available_codes = ", ".join(sorted(d.code for d in departments)) or "None configured"

    existing_emails = {
        row[0].lower() for row in db.session.query(User.email).all() if row[0]
    }
    existing_student_ids = {
        row[0].lower()
        for row in db.session.query(StudentProfile.student_id).all()
        if row[0]
    }
    existing_faculty_ids = {
        row[0].lower()
        for row in db.session.query(FacultyProfile.faculty_id).all()
        if row[0]
    }
    existing_dept_codes = {
        row[0].lower() for row in db.session.query(Department.code).all() if row[0]
    }
    existing_dept_names = {
        row[0].lower() for row in db.session.query(Department.name).all() if row[0]
    }
    existing_hod_dept_ids = {
        row[0]
        for row in db.session.query(FacultyProfile.department_id)
        .join(User, FacultyProfile.user_id == User.id)
        .filter(
            User.is_active.is_(True),
            User.role == SystemRole.FACULTY,
            FacultyProfile.designation == FacultyDesignation.HOD,
        )
        .all()
    }

    seen_emails: dict[str, int] = {}
    seen_ids: dict[str, int] = {}
    seen_dept_names: dict[str, int] = {}
    seen_hod_dept_ids: dict[int, int] = {}

    valid_rows: list[dict[str, Any]] = []
    invalid_rows: list[dict[str, Any]] = []

    for idx, raw_row in enumerate(rows, start=2):  # Row 1 is the Excel header row
        extracted: dict[str, str] = {}
        for field in schema:
            col_name = column_mapping.get(field["key"], "")
            extracted[field["key"]] = raw_row.get(col_name, "").strip() if col_name else ""

        errors: list[str] = []

        if import_type == "DEPARTMENT":
            code = extracted["code"].upper()
            name = extracted["name"]
            if not code:
                errors.append("Department code is required.")
            elif len(code) > 20:
                errors.append("Department code exceeds 20 characters.")
            if not name:
                errors.append("Department name is required.")

            if code and code.lower() in existing_dept_codes:
                errors.append(f"Department code '{code}' already exists in database.")
            if name and name.lower() in existing_dept_names:
                errors.append(f"Department name '{name}' already exists in database.")
            if code and code.lower() in seen_ids:
                errors.append(
                    f"Duplicate department code '{code}' in file (first seen at row {seen_ids[code.lower()]})."
                )
            if name and name.lower() in seen_dept_names:
                errors.append(
                    f"Duplicate department name '{name}' in file (first seen at row {seen_dept_names[name.lower()]})."
                )

            if errors:
                invalid_rows.append({"row_number": idx, "data": extracted, "errors": errors})
            else:
                seen_ids[code.lower()] = idx
                seen_dept_names[name.lower()] = idx
                valid_rows.append({"row_number": idx, "code": code, "name": name})
            continue

        # Shared Student / Faculty validations
        full_name = extracted["full_name"]
        email = extracted["email"].lower()
        dept_raw = extracted["department"]

        if not full_name:
            errors.append("Full Name is required.")
        if not email:
            errors.append("Institutional Email is required.")
        elif not EMAIL_REGEX.match(email):
            errors.append(f"Invalid email format '{extracted['email']}'.")
        elif email in existing_emails:
            errors.append(f"Email '{email}' already exists in database.")
        elif email in seen_emails:
            errors.append(
                f"Duplicate email '{email}' in file (first seen at row {seen_emails[email]})."
            )

        dept = dept_lookup.get(dept_raw.lower()) if dept_raw else None
        if not dept_raw:
            errors.append("Department is required.")
        elif dept is None:
            errors.append(
                f"Unknown department '{dept_raw}'. Active departments: {available_codes}."
            )

        if import_type == "STUDENT":
            student_id = extracted["student_id"]
            if not student_id:
                errors.append("Student / Register ID is required.")
            elif student_id.lower() in existing_student_ids:
                errors.append(f"Student ID '{student_id}' already exists in database.")
            elif student_id.lower() in seen_ids:
                errors.append(
                    f"Duplicate Student ID '{student_id}' in file (first seen at row {seen_ids[student_id.lower()]})."
                )

            semester = _parse_optional_int(extracted.get("semester", ""), "Semester", 1, 12, errors)
            academic_year = _parse_optional_int(
                extracted.get("academic_year", ""), "Academic Year", 1, 6, errors
            )
            if not extracted.get("admission_year"):
                errors.append("Admission Year is required.")
                admission_year = None
            else:
                admission_year = _parse_optional_int(
                    extracted["admission_year"], "Admission Year", 1990, 2100, errors
                )
            if semester is None and academic_year is None:
                errors.append("Either Semester or Academic Year must be provided.")

            if errors:
                invalid_rows.append({"row_number": idx, "data": extracted, "errors": errors})
            else:
                seen_emails[email] = idx
                seen_ids[student_id.lower()] = idx
                valid_rows.append(
                    {
                        "row_number": idx,
                        "student_id": student_id,
                        "full_name": full_name,
                        "email": email,
                        "department_id": dept.id,  # type: ignore[union-attr]
                        "department_code": dept.code,  # type: ignore[union-attr]
                        "semester": semester,
                        "academic_year": academic_year,
                        "admission_year": admission_year,
                        "phone": _clean_phone(extracted.get("phone", "")),
                        "gender": extracted.get("gender", "")[:20] or None,
                    }
                )

        elif import_type == "FACULTY":
            faculty_id = extracted["faculty_id"]
            if not faculty_id:
                errors.append("Faculty ID is required.")
            elif faculty_id.lower() in existing_faculty_ids:
                errors.append(f"Faculty ID '{faculty_id}' already exists in database.")
            elif faculty_id.lower() in seen_ids:
                errors.append(
                    f"Duplicate Faculty ID '{faculty_id}' in file (first seen at row {seen_ids[faculty_id.lower()]})."
                )

            desig_raw = extracted["designation"].upper()
            if desig_raw not in ("LECTURER", "HOD"):
                errors.append(
                    f"Invalid designation '{extracted['designation']}'. Must be LECTURER or HOD."
                )
            elif desig_raw == "HOD" and dept is not None:
                if dept.id in existing_hod_dept_ids:
                    errors.append(
                        f"Department '{dept.code}' already has an active HOD in database."
                    )
                elif dept.id in seen_hod_dept_ids:
                    errors.append(
                        f"Duplicate active HOD for department '{dept.code}' in file (first seen at row {seen_hod_dept_ids[dept.id]})."
                    )

            if errors:
                invalid_rows.append({"row_number": idx, "data": extracted, "errors": errors})
            else:
                seen_emails[email] = idx
                seen_ids[faculty_id.lower()] = idx
                if desig_raw == "HOD" and dept is not None:
                    seen_hod_dept_ids[dept.id] = idx
                valid_rows.append(
                    {
                        "row_number": idx,
                        "faculty_id": faculty_id,
                        "full_name": full_name,
                        "email": email,
                        "department_id": dept.id,  # type: ignore[union-attr]
                        "department_code": dept.code,  # type: ignore[union-attr]
                        "designation": desig_raw,
                        "phone": _clean_phone(extracted.get("phone", "")),
                    }
                )

    return {
        "import_type": import_type,
        "sheet_name": chosen_sheet,
        "summary": {
            "total_rows": len(rows),
            "valid_count": len(valid_rows),
            "invalid_count": len(invalid_rows),
        },
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
    }


def confirm_import_rows(
    filename: str,
    file_bytes: bytes,
    import_type_raw: str,
    column_mapping: dict[str, str],
    sheet_name: str | None,
    actor_user_id: int,
) -> dict[str, Any]:
    """Commit all valid rows inside one atomic database transaction."""
    preview = validate_import_rows(
        filename=filename,
        file_bytes=file_bytes,
        import_type_raw=import_type_raw,
        column_mapping=column_mapping,
        sheet_name=sheet_name,
    )
    import_type = preview["import_type"]
    valid_rows = preview["valid_rows"]
    invalid_rows = preview["invalid_rows"]

    if not valid_rows:
        raise APIError(
            "No valid rows to import. Resolve validation errors and try again.",
            status_code=422,
            code="NO_VALID_ROWS",
        )

    credential_rows: list[dict[str, Any]] = []
    report_token: str | None = None

    try:
        if import_type == "DEPARTMENT":
            for row in valid_rows:
                db.session.add(
                    Department(code=row["code"], name=row["name"], is_active=True)
                )
        else:
            role = SystemRole.STUDENT if import_type == "STUDENT" else SystemRole.FACULTY
            for row in valid_rows:
                temp_password = generate_temporary_password()
                user = User(
                    email=row["email"],
                    password_hash=hash_password(temp_password),
                    role=role,
                    is_active=True,
                    must_change_password=True,
                )
                db.session.add(user)
                db.session.flush()

                db.session.add(
                    UserProfile(
                        user_id=user.id,
                        full_name=row["full_name"],
                        phone=row["phone"],
                    )
                )

                if import_type == "STUDENT":
                    db.session.add(
                        StudentProfile(
                            user_id=user.id,
                            student_id=row["student_id"],
                            department_id=row["department_id"],
                            semester=row["semester"],
                            academic_year=row["academic_year"],
                            admission_year=row["admission_year"],
                            gender=row["gender"],
                        )
                    )
                    inst_id = row["student_id"]
                else:
                    db.session.add(
                        FacultyProfile(
                            user_id=user.id,
                            faculty_id=row["faculty_id"],
                            department_id=row["department_id"],
                            designation=FacultyDesignation(row["designation"]),
                        )
                    )
                    inst_id = row["faculty_id"]

                credential_rows.append(
                    {
                        "institutional_id": inst_id,
                        "full_name": row["full_name"],
                        "email": row["email"],
                        "department": row["department_code"],
                        "role": role.value,
                        "designation": row.get("designation", ""),
                        "temporary_password": temp_password,
                    }
                )

        batch = ImportBatch(
            uploaded_by_user_id=actor_user_id,
            import_type=import_type,
            filename=filename[:255],
            sheet_name=preview["sheet_name"],
            total_rows=preview["summary"]["total_rows"],
            created_count=len(valid_rows),
            skipped_count=len(invalid_rows),
            error_report_json=json.dumps(invalid_rows) if invalid_rows else None,
        )
        db.session.add(batch)
        db.session.flush()

        if credential_rows:
            report_token = create_one_time_credential_report(
                created_by_user_id=actor_user_id,
                credential_rows=credential_rows,
                import_batch_id=batch.id,
            )

        record_audit_log(
            action="EXCEL_IMPORT_CONFIRMED",
            actor_user_id=actor_user_id,
            entity_type="import_batch",
            entity_id=batch.id,
            details={
                "import_type": import_type,
                "created_count": len(valid_rows),
                "skipped_count": len(invalid_rows),
            },
        )
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        raise APIError(
            "Database error during import; transaction rolled back with zero partial records.",
            status_code=500,
            code="IMPORT_TRANSACTION_FAILED",
        ) from exc

    return {
        "batch": batch.to_dict(),
        "credential_report_token": report_token,
        "has_error_report": len(invalid_rows) > 0,
    }


def build_template_workbook(import_type_raw: str) -> BytesIO:
    """Build a starter .xlsx template with suggested headers and one synthetic sample row."""
    import_type = _validate_import_type(import_type_raw)
    wb = openpyxl.Workbook()
    ws = wb.active

    if import_type == "STUDENT":
        ws.title = "Students"
        ws.append(
            [
                "Student ID",
                "Full Name",
                "Institutional Email",
                "Department",
                "Semester",
                "Year",
                "Admission Year",
                "Phone Number",
                "Gender",
            ]
        )
        ws.append(
            [
                "SYN2026CS001",
                "Sample Student",
                "sample.student@campus.edu",
                "CSE",
                "1",
                "1",
                "2026",
                "9000000000",
                "F",
            ]
        )
    elif import_type == "FACULTY":
        ws.title = "Faculty"
        ws.append(
            [
                "Faculty ID",
                "Full Name",
                "Institutional Email",
                "Department",
                "Designation",
                "Phone Number",
            ]
        )
        ws.append(
            [
                "SYNFAC001",
                "Sample Lecturer",
                "sample.faculty@campus.edu",
                "CSE",
                "LECTURER",
                "9000000001",
            ]
        )
    else:
        ws.title = "Departments"
        ws.append(["Department Code", "Department Name"])
        ws.append(["CSE", "Computer Science and Engineering"])

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def build_credential_report_workbook(rows: list[dict[str, Any]]) -> BytesIO:
    """Build an .xlsx file containing one-time temporary credentials."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Temporary Credentials"
    ws.append(
        [
            "Institutional ID",
            "Full Name",
            "Institutional Email",
            "Department",
            "Role",
            "Designation",
            "Temporary Password (Must Change on First Login)",
        ]
    )
    for row in rows:
        ws.append(
            [
                row.get("institutional_id", ""),
                row.get("full_name", ""),
                row.get("email", ""),
                row.get("department", ""),
                row.get("role", ""),
                row.get("designation", ""),
                row.get("temporary_password", ""),
            ]
        )
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def build_error_report_workbook(batch: ImportBatch) -> BytesIO:
    """Build an .xlsx workbook summarizing invalid/skipped rows for an import batch."""
    if not batch.error_report_json:
        raise APIError(
            "This import batch has no validation errors.",
            status_code=404,
            code="NO_ERRORS",
        )
    errors_data = json.loads(batch.error_report_json)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Import Errors"
    ws.append(["Excel Row #", "Validation Errors", "Row Data (JSON)"])
    for item in errors_data:
        ws.append(
            [
                item.get("row_number", ""),
                " | ".join(item.get("errors", [])),
                json.dumps(item.get("data", {})),
            ]
        )
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output
