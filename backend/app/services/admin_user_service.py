"""Administrator user management and one-time credential issuance."""

from datetime import timedelta
import secrets

from sqlalchemy import func, or_

from app.extensions import db
from app.models.base import utcnow
from app.models.department import Department
from app.models.import_batch import CredentialReport
from app.models.user import (
    FacultyDesignation,
    FacultyProfile,
    StudentProfile,
    SystemRole,
    User,
    UserProfile,
)
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.security import (
    decrypt_secret_payload,
    encrypt_secret_payload,
    generate_temporary_password,
    hash_password,
    hash_token,
)


def create_one_time_credential_report(
    created_by_user_id: int,
    credential_rows: list[dict],
    import_batch_id: int | None = None,
    ttl_minutes: int = 30,
) -> str:
    """Encrypt temporary credentials and return a single-use retrieval token."""
    raw_token = secrets.token_urlsafe(32)
    report = CredentialReport(
        token_hash=hash_token(raw_token),
        created_by_user_id=created_by_user_id,
        import_batch_id=import_batch_id,
        encrypted_payload=encrypt_secret_payload(credential_rows),
        expires_at=utcnow() + timedelta(minutes=ttl_minutes),
    )
    db.session.add(report)
    return raw_token


def consume_one_time_credential_report(
    raw_token: str, requester_user_id: int
) -> list[dict]:
    """Retrieve a credential report exactly once, then purge its encrypted payload."""
    report = CredentialReport.query.filter_by(token_hash=hash_token(raw_token)).first()
    if report is None:
        raise APIError("Credential report not found.", status_code=404, code="NOT_FOUND")

    if report.created_by_user_id != requester_user_id:
        raise APIError(
            "Only the administrator who generated this report can download it.",
            status_code=403,
            code="FORBIDDEN",
        )

    if report.consumed_at is not None or not report.encrypted_payload:
        raise APIError(
            "This credential report has already been downloaded and purged.",
            status_code=410,
            code="REPORT_ALREADY_CONSUMED",
        )

    now = utcnow()
    expires_at = report.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=now.tzinfo)
    if expires_at < now:
        report.encrypted_payload = None
        db.session.commit()
        raise APIError(
            "This credential report has expired and was purged.",
            status_code=410,
            code="REPORT_EXPIRED",
        )

    rows = decrypt_secret_payload(report.encrypted_payload)
    # Mark consumed and wipe payload inside the same transaction.
    report.consumed_at = now
    report.encrypted_payload = None
    record_audit_log(
        action="CREDENTIAL_REPORT_DOWNLOADED",
        actor_user_id=requester_user_id,
        entity_type="credential_report",
        entity_id=report.id,
        details={"row_count": len(rows)},
    )
    db.session.commit()
    return rows


def search_users(
    q: str = "",
    role: str = "",
    department_id: int | None = None,
    is_active: str = "",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Search and paginate users for administrators."""
    query = User.query.outerjoin(UserProfile).outerjoin(StudentProfile).outerjoin(FacultyProfile)

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(UserProfile.full_name).like(pattern),
                func.lower(StudentProfile.student_id).like(pattern),
                func.lower(FacultyProfile.faculty_id).like(pattern),
            )
        )

    if role:
        try:
            parsed_role = SystemRole(role.strip().upper())
        except ValueError as exc:
            raise APIError("Invalid role filter.", status_code=400, code="VALIDATION_ERROR") from exc
        query = query.filter(User.role == parsed_role)

    if department_id is not None:
        query = query.filter(
            or_(
                StudentProfile.department_id == department_id,
                FacultyProfile.department_id == department_id,
            )
        )

    if is_active in ("true", "false"):
        query = query.filter(User.is_active.is_(is_active == "true"))

    total = query.count()
    page = max(1, page)
    per_page = max(1, min(per_page, 100))
    users = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return {
        "users": [u.to_dict() for u in users],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page,
        },
    }


def _ensure_single_active_hod(
    department_id: int,
    exclude_user_id: int | None = None,
) -> None:
    """Enforce at most one active FACULTY user with HOD designation per department."""
    query = (
        FacultyProfile.query.join(User, FacultyProfile.user_id == User.id)
        .filter(
            User.is_active.is_(True),
            User.role == SystemRole.FACULTY,
            FacultyProfile.department_id == department_id,
            FacultyProfile.designation == FacultyDesignation.HOD,
        )
    )
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    existing_hod = query.first()
    if existing_hod is not None:
        dept = db.session.get(Department, department_id)
        dept_label = dept.code if dept else f"#{department_id}"
        raise APIError(
            f"Department '{dept_label}' already has an active HOD.",
            status_code=409,
            code="HOD_ALREADY_EXISTS",
        )


def create_single_user(payload: dict, actor_user_id: int) -> tuple[User, str]:
    """Create a single user account with a secrets-generated temporary password."""
    email = (payload.get("email") or "").strip().lower()
    full_name = (payload.get("full_name") or "").strip()
    role_raw = (payload.get("role") or "").strip().upper()
    phone = (payload.get("phone") or "").strip() or None

    if not email or "@" not in email or not full_name or not role_raw:
        raise APIError(
            "email, full_name, and role are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    try:
        role = SystemRole(role_raw)
    except ValueError as exc:
        raise APIError(
            "Role must be STUDENT, FACULTY, or ADMINISTRATOR.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc

    if User.query.filter(func.lower(User.email) == email).first() is not None:
        raise APIError(
            f"An account with email '{email}' already exists.",
            status_code=409,
            code="DUPLICATE_EMAIL",
        )

    temp_password = generate_temporary_password()
    user = User(
        email=email,
        password_hash=hash_password(temp_password),
        role=role,
        is_active=True,
        must_change_password=True,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserProfile(user_id=user.id, full_name=full_name, phone=phone))

    institutional_id = email
    if role == SystemRole.STUDENT:
        student_id = (payload.get("student_id") or "").strip()
        dept_id = payload.get("department_id")
        admission_year = payload.get("admission_year")
        semester = payload.get("semester")
        academic_year = payload.get("academic_year")
        gender = (payload.get("gender") or "").strip() or None
        if not student_id or not dept_id or not admission_year:
            raise APIError(
                "Students require student_id, department_id, and admission_year.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        dept = db.session.get(Department, int(dept_id))
        if dept is None:
            raise APIError("Selected department does not exist.", status_code=422, code="VALIDATION_ERROR")
        if StudentProfile.query.filter(func.lower(StudentProfile.student_id) == student_id.lower()).first():
            raise APIError(
                f"Student ID '{student_id}' already exists.",
                status_code=409,
                code="DUPLICATE_ID",
            )
        db.session.add(
            StudentProfile(
                user_id=user.id,
                student_id=student_id,
                department_id=dept.id,
                semester=int(semester) if semester is not None else None,
                academic_year=int(academic_year) if academic_year is not None else None,
                admission_year=int(admission_year),
                gender=gender,
            )
        )
        institutional_id = student_id

    elif role == SystemRole.FACULTY:
        faculty_id = (payload.get("faculty_id") or "").strip()
        dept_id = payload.get("department_id")
        designation_raw = (payload.get("designation") or "LECTURER").strip().upper()
        if not faculty_id or not dept_id:
            raise APIError(
                "Faculty require faculty_id and department_id.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        try:
            designation = FacultyDesignation(designation_raw)
        except ValueError as exc:
            raise APIError(
                "Designation must be LECTURER or HOD.",
                status_code=422,
                code="VALIDATION_ERROR",
            ) from exc
        dept = db.session.get(Department, int(dept_id))
        if dept is None:
            raise APIError("Selected department does not exist.", status_code=422, code="VALIDATION_ERROR")
        if FacultyProfile.query.filter(func.lower(FacultyProfile.faculty_id) == faculty_id.lower()).first():
            raise APIError(
                f"Faculty ID '{faculty_id}' already exists.",
                status_code=409,
                code="DUPLICATE_ID",
            )
        if designation == FacultyDesignation.HOD:
            _ensure_single_active_hod(dept.id)
        db.session.add(
            FacultyProfile(
                user_id=user.id,
                faculty_id=faculty_id,
                department_id=dept.id,
                designation=designation,
            )
        )
        institutional_id = faculty_id

    record_audit_log(
        action="USER_CREATED",
        actor_user_id=actor_user_id,
        entity_type="user",
        entity_id=user.id,
        details={"role": role.value, "institutional_id": institutional_id},
    )
    report_token = create_one_time_credential_report(
        created_by_user_id=actor_user_id,
        credential_rows=[
            {
                "institutional_id": institutional_id,
                "full_name": full_name,
                "email": email,
                "role": role.value,
                "temporary_password": temp_password,
            }
        ],
    )
    db.session.commit()
    return user, report_token


def update_user_account(user_id: int, payload: dict, actor_user_id: int) -> User:
    """Update user status, profile fields, designation, or role (admin only)."""
    user = db.session.get(User, user_id)
    if user is None:
        raise APIError("User not found.", status_code=404, code="NOT_FOUND")

    if "is_active" in payload:
        new_active = bool(payload["is_active"])
        if user.id == actor_user_id and not new_active:
            raise APIError(
                "Administrators cannot deactivate their own active account.",
                status_code=400,
                code="SELF_DEACTIVATION_BLOCKED",
            )
        if not new_active and user.is_active:
            user.token_version += 1
        user.is_active = new_active

    if "role" in payload:
        try:
            new_role = SystemRole((payload["role"] or "").strip().upper())
        except ValueError as exc:
            raise APIError("Invalid system role.", status_code=422, code="VALIDATION_ERROR") from exc
        if user.id == actor_user_id and new_role != SystemRole.ADMINISTRATOR:
            raise APIError(
                "Administrators cannot remove their own ADMINISTRATOR role.",
                status_code=400,
                code="SELF_DEMOTION_BLOCKED",
            )
        if new_role != user.role:
            user.role = new_role
            user.token_version += 1

    if user.profile:
        if "full_name" in payload and (payload["full_name"] or "").strip():
            user.profile.full_name = payload["full_name"].strip()
        if "phone" in payload:
            user.profile.phone = (payload["phone"] or "").strip() or None

    if user.faculty_profile:
        target_designation = user.faculty_profile.designation
        target_dept_id = user.faculty_profile.department_id
        if "designation" in payload:
            try:
                target_designation = FacultyDesignation(
                    (payload["designation"] or "").strip().upper()
                )
            except ValueError as exc:
                raise APIError(
                    "Designation must be LECTURER or HOD.",
                    status_code=422,
                    code="VALIDATION_ERROR",
                ) from exc
        if "department_id" in payload and payload["department_id"]:
            dept = db.session.get(Department, int(payload["department_id"]))
            if dept is None:
                raise APIError("Department not found.", status_code=422, code="VALIDATION_ERROR")
            target_dept_id = dept.id
        if (
            user.is_active
            and user.role == SystemRole.FACULTY
            and target_designation == FacultyDesignation.HOD
        ):
            _ensure_single_active_hod(target_dept_id, exclude_user_id=user.id)
        user.faculty_profile.designation = target_designation
        user.faculty_profile.department_id = target_dept_id

    if user.student_profile:
        if "semester" in payload:
            user.student_profile.semester = (
                int(payload["semester"]) if payload["semester"] is not None else None
            )
        if "academic_year" in payload:
            user.student_profile.academic_year = (
                int(payload["academic_year"]) if payload["academic_year"] is not None else None
            )
        if "department_id" in payload and payload["department_id"]:
            dept = db.session.get(Department, int(payload["department_id"]))
            if dept is None:
                raise APIError("Department not found.", status_code=422, code="VALIDATION_ERROR")
            user.student_profile.department_id = dept.id

    record_audit_log(
        action="USER_UPDATED",
        actor_user_id=actor_user_id,
        entity_type="user",
        entity_id=user.id,
        details={"updated_keys": sorted(payload.keys())},
    )
    db.session.commit()
    return user


def reset_user_temporary_password(user_id: int, actor_user_id: int) -> tuple[User, str]:
    """Issue a new temporary password for a user and return a one-time report token."""
    user = db.session.get(User, user_id)
    if user is None:
        raise APIError("User not found.", status_code=404, code="NOT_FOUND")

    temp_password = generate_temporary_password()
    user.password_hash = hash_password(temp_password)
    user.must_change_password = True
    user.token_version += 1

    institutional_id = (
        user.student_profile.student_id
        if user.student_profile
        else user.faculty_profile.faculty_id
        if user.faculty_profile
        else user.email
    )

    record_audit_log(
        action="ADMIN_PASSWORD_RESET",
        actor_user_id=actor_user_id,
        entity_type="user",
        entity_id=user.id,
    )
    report_token = create_one_time_credential_report(
        created_by_user_id=actor_user_id,
        credential_rows=[
            {
                "institutional_id": institutional_id,
                "full_name": user.profile.full_name if user.profile else "",
                "email": user.email,
                "role": user.role.value,
                "temporary_password": temp_password,
            }
        ],
    )
    db.session.commit()
    return user, report_token
