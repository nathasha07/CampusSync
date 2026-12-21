"""Authentication, password-change enforcement, and RBAC decorators."""

from functools import wraps

from flask import g, request
import jwt

from app.extensions import db
from app.models.user import FacultyDesignation, SystemRole, User
from app.utils.errors import APIError
from app.utils.security import decode_access_token


def _extract_bearer_token() -> str:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise APIError(
            "Authentication credentials were not provided.",
            status_code=401,
            code="UNAUTHORIZED",
        )
    token = auth_header[7:].strip()
    if not token:
        raise APIError(
            "Authentication token is missing.",
            status_code=401,
            code="UNAUTHORIZED",
        )
    return token


def load_authenticated_user() -> User:
    """Validate Bearer JWT and return the active matching User record."""
    token = _extract_bearer_token()
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise APIError(
            "Session token has expired. Please log in again.",
            status_code=401,
            code="TOKEN_EXPIRED",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise APIError(
            "Invalid authentication token.",
            status_code=401,
            code="INVALID_TOKEN",
        ) from exc

    user_id = payload.get("sub")
    token_version = payload.get("tv")
    user = db.session.get(User, int(user_id)) if user_id is not None else None

    if user is None or not user.is_active:
        raise APIError(
            "Account is inactive or unavailable.",
            status_code=401,
            code="UNAUTHORIZED",
        )

    if user.token_version != token_version:
        raise APIError(
            "Session has been invalidated. Please log in again.",
            status_code=401,
            code="TOKEN_REVOKED",
        )

    g.current_user = user
    g.token_payload = payload
    return user


def require_auth(allow_password_change_pending: bool = False):
    """Require a valid active user, optionally blocking until temp password is changed."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = load_authenticated_user()
            if user.must_change_password and not allow_password_change_pending:
                raise APIError(
                    "You must change your temporary password before accessing CampusSync.",
                    status_code=403,
                    code="PASSWORD_CHANGE_REQUIRED",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_roles(*allowed_roles: SystemRole):
    """Require authentication, completed password change, and one of allowed_roles."""

    def decorator(fn):
        @wraps(fn)
        @require_auth(allow_password_change_pending=False)
        def wrapper(*args, **kwargs):
            user: User = g.current_user
            if user.role not in allowed_roles:
                raise APIError(
                    "You do not have permission to perform this action.",
                    status_code=403,
                    code="FORBIDDEN",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_faculty_designation(*allowed_designations: FacultyDesignation):
    """Require a FACULTY user whose designation matches (e.g. HOD, never ADMIN)."""

    def decorator(fn):
        @wraps(fn)
        @require_roles(SystemRole.FACULTY)
        def wrapper(*args, **kwargs):
            user: User = g.current_user
            faculty_profile = user.faculty_profile
            if (
                faculty_profile is None
                or faculty_profile.designation not in allowed_designations
            ):
                raise APIError(
                    "This action requires a matching faculty designation.",
                    status_code=403,
                    code="FORBIDDEN",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
