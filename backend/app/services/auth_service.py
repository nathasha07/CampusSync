"""Authentication and password management business logic."""

from sqlalchemy import func

from app.extensions import db
from app.models.base import utcnow
from app.models.user import FacultyProfile, StudentProfile, User
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.security import (
    create_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)


def _find_user_by_identifier(identifier: str) -> User | None:
    cleaned = identifier.strip()
    if not cleaned:
        return None

    lowered = cleaned.lower()
    user = User.query.filter(func.lower(User.email) == lowered).first()
    if user is not None:
        return user

    student = StudentProfile.query.filter(
        func.lower(StudentProfile.student_id) == lowered
    ).first()
    if student is not None:
        return student.user

    faculty = FacultyProfile.query.filter(
        func.lower(FacultyProfile.faculty_id) == lowered
    ).first()
    if faculty is not None:
        return faculty.user

    return None


def authenticate_user(identifier: str, password: str) -> tuple[User, str]:
    """Authenticate a user by institutional email or ID and return (user, jwt)."""
    user = _find_user_by_identifier(identifier)

    if user is None:
        record_audit_log(
            action="LOGIN_FAILED",
            details={"identifier": identifier.strip()[:120], "reason": "unknown_user"},
        )
        db.session.commit()
        raise APIError(
            "Invalid institutional credentials.",
            status_code=401,
            code="INVALID_CREDENTIALS",
        )

    is_valid, needs_rehash = verify_password(user.password_hash, password)
    if not is_valid:
        record_audit_log(
            action="LOGIN_FAILED",
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
            details={"reason": "invalid_password"},
        )
        db.session.commit()
        raise APIError(
            "Invalid institutional credentials.",
            status_code=401,
            code="INVALID_CREDENTIALS",
        )

    if not user.is_active:
        record_audit_log(
            action="LOGIN_BLOCKED_INACTIVE",
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        db.session.commit()
        raise APIError(
            "This account has been deactivated. Contact an administrator.",
            status_code=403,
            code="ACCOUNT_INACTIVE",
        )

    if needs_rehash:
        user.password_hash = hash_password(password)

    user.last_login_at = utcnow()
    record_audit_log(
        action="LOGIN_SUCCESS",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=user.id,
    )
    db.session.commit()

    token = create_access_token(user)
    return user, token


def change_user_password(
    user: User, current_password: str, new_password: str
) -> tuple[User, str]:
    """Verify current password, enforce strength, clear first-login flag, and rotate tokens."""
    is_valid, _ = verify_password(user.password_hash, current_password)
    if not is_valid:
        raise APIError(
            "Current password is incorrect.",
            status_code=400,
            code="INVALID_CURRENT_PASSWORD",
        )

    if current_password == new_password:
        raise APIError(
            "New password must be different from your current password.",
            status_code=400,
            code="PASSWORD_REUSE_NOT_ALLOWED",
        )

    strength_errors = validate_password_strength(new_password)
    if strength_errors:
        raise APIError(
            "Password does not meet security requirements.",
            status_code=422,
            code="WEAK_PASSWORD",
            details=strength_errors,
        )

    was_forced = user.must_change_password
    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    user.password_changed_at = utcnow()
    # Invalidate temporary or previously issued JWTs immediately.
    user.token_version += 1

    record_audit_log(
        action="PASSWORD_CHANGED",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        details={"first_login_completed": was_forced},
    )
    db.session.commit()

    fresh_token = create_access_token(user)
    return user, fresh_token


def logout_user(user: User) -> None:
    """Revoke all existing tokens for the user by incrementing token_version."""
    user.token_version += 1
    record_audit_log(
        action="LOGOUT",
        actor_user_id=user.id,
        entity_type="user",
        entity_id=user.id,
    )
    db.session.commit()
