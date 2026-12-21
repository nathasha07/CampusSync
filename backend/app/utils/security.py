"""Password hashing (Argon2id), strength rules, temp passwords, and JWT utilities."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
import jwt

from app.models.user import User

_password_hasher = PasswordHasher()
_sys_random = secrets.SystemRandom()

_TEMP_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_TEMP_LOWER = "abcdefghijkmnopqrstuvwxyz"
_TEMP_DIGITS = "23456789"
_TEMP_SYMBOLS = "!@#$%^&*_-"
_TEMP_ALL = _TEMP_UPPER + _TEMP_LOWER + _TEMP_DIGITS + _TEMP_SYMBOLS


def generate_temporary_password(length: int = 12) -> str:
    """Generate a cryptographically random temporary password meeting policy rules."""
    if length < 10:
        length = 10
    chars = [
        secrets.choice(_TEMP_UPPER),
        secrets.choice(_TEMP_LOWER),
        secrets.choice(_TEMP_DIGITS),
        secrets.choice(_TEMP_SYMBOLS),
    ]
    chars.extend(secrets.choice(_TEMP_ALL) for _ in range(length - len(chars)))
    _sys_random.shuffle(chars)
    return "".join(chars)


def hash_token(raw_token: str) -> str:
    """Return a SHA-256 hex digest for storing one-time retrieval tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _get_fernet() -> Fernet:
    secret = current_app.config["SECRET_KEY"].encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


def encrypt_secret_payload(payload: Any) -> str:
    """Encrypt JSON-serializable sensitive data using a SECRET_KEY-derived Fernet key."""
    raw = json.dumps(payload).encode("utf-8")
    return _get_fernet().encrypt(raw).decode("utf-8")


def decrypt_secret_payload(token_text: str) -> Any:
    """Decrypt a Fernet-encrypted JSON payload."""
    try:
        raw = _get_fernet().decrypt(token_text.encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt credential payload.") from exc


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> tuple[bool, bool]:
    """Verify a password against an Argon2id hash.

    Returns (is_valid, needs_rehash).
    """
    try:
        is_valid = _password_hasher.verify(password_hash, plain_password)
        return is_valid, _password_hasher.check_needs_rehash(password_hash)
    except (VerifyMismatchError, InvalidHashError):
        return False, False


def validate_password_strength(password: str) -> list[str]:
    """Validate password complexity requirements and return any violation messages."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        errors.append("Password must include at least one lowercase letter.")
    if not re.search(r"\d", password):
        errors.append("Password must include at least one digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password must include at least one special character.")
    return errors


def create_access_token(user: User) -> str:
    """Issue a signed JWT containing role, designation, and token_version."""
    now = datetime.now(timezone.utc)
    expires_minutes = current_app.config["JWT_ACCESS_TOKEN_EXPIRES_MINUTES"]
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "designation": user.designation,
        "must_change_password": user.must_change_password,
        "tv": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )


def decode_access_token(token: str) -> dict:
    """Decode and validate a signed JWT."""
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET_KEY"],
        algorithms=[current_app.config["JWT_ALGORITHM"]],
    )
