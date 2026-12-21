"""Phase 2 tests for authentication, Argon2id hashing, first-login enforcement, and RBAC."""

from app import create_app
from app.extensions import db
from app.models import AuditLog, SystemRole, User, UserProfile
from app.utils.security import hash_password


def _login(client, identifier: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_no_public_self_registration_route(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "hacker@campus.edu", "password": "Password@123"},
    )
    assert response.status_code == 404


def test_password_is_hashed_with_argon2id(app, seed_users):
    with app.app_context():
        user = User.query.filter_by(email=seed_users["student_email"]).first()
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert "Campus@1234" not in user.password_hash


def test_login_by_email_and_institutional_id(client, seed_users):
    by_email = _login(client, seed_users["student_email"].upper(), "Campus@1234")
    assert by_email.status_code == 200
    assert by_email.get_json()["data"]["user"]["student_id"] == "CS2024001"

    by_id = _login(client, seed_users["student_id"], "Campus@1234")
    assert by_id.status_code == 200
    assert by_id.get_json()["data"]["user"]["email"] == seed_users["student_email"]

    by_fac_id = _login(client, seed_users["hod_faculty_id"], "Campus@1234")
    assert by_fac_id.status_code == 200
    assert by_fac_id.get_json()["data"]["user"]["designation"] == "HOD"


def test_invalid_login_rejected_and_audited(app, client, seed_users):
    response = _login(client, seed_users["student_email"], "WrongPassword!")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    with app.app_context():
        failed_log = AuditLog.query.filter_by(action="LOGIN_FAILED").first()
        assert failed_log is not None


def test_inactive_user_cannot_log_in(client, seed_users):
    response = _login(client, seed_users["inactive_email"], "Campus@1234")
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_first_login_requires_password_change_and_invalidates_old_token(client, seed_users):
    login_resp = _login(client, seed_users["temp_student_email"], "TempPass@999")
    assert login_resp.status_code == 200
    login_data = login_resp.get_json()["data"]
    assert login_data["must_change_password"] is True
    temp_token = login_data["access_token"]

    # Allowed to fetch /me while password change is pending
    me_resp = client.get("/api/v1/auth/me", headers=_auth_header(temp_token))
    assert me_resp.status_code == 200

    # Blocked from normal protected endpoints until password is changed
    blocked_resp = client.get("/api/v1/auth/verify/student", headers=_auth_header(temp_token))
    assert blocked_resp.status_code == 403
    assert blocked_resp.get_json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Reject weak new password
    weak_resp = client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(temp_token),
        json={"current_password": "TempPass@999", "new_password": "weak"},
    )
    assert weak_resp.status_code == 422
    assert weak_resp.get_json()["error"]["code"] == "WEAK_PASSWORD"

    # Change to a strong password
    change_resp = client.post(
        "/api/v1/auth/change-password",
        headers=_auth_header(temp_token),
        json={"current_password": "TempPass@999", "new_password": "NewStrong@2026"},
    )
    assert change_resp.status_code == 200
    change_data = change_resp.get_json()["data"]
    assert change_data["must_change_password"] is False
    fresh_token = change_data["access_token"]

    # Old temporary credential & old JWT are both invalid now
    old_creds_resp = _login(client, seed_users["temp_student_email"], "TempPass@999")
    assert old_creds_resp.status_code == 401

    old_jwt_resp = client.get("/api/v1/auth/me", headers=_auth_header(temp_token))
    assert old_jwt_resp.status_code == 401
    assert old_jwt_resp.get_json()["error"]["code"] == "TOKEN_REVOKED"

    # Fresh token grants full access to student endpoint
    ok_resp = client.get("/api/v1/auth/verify/student", headers=_auth_header(fresh_token))
    assert ok_resp.status_code == 200


def test_logout_revokes_active_token(client, seed_users):
    token = _login(client, seed_users["student_email"], "Campus@1234").get_json()["data"][
        "access_token"
    ]
    logout_resp = client.post("/api/v1/auth/logout", headers=_auth_header(token))
    assert logout_resp.status_code == 200

    reused_resp = client.get("/api/v1/auth/me", headers=_auth_header(token))
    assert reused_resp.status_code == 401
    assert reused_resp.get_json()["error"]["code"] == "TOKEN_REVOKED"


def test_rbac_matrix_and_hod_not_admin(client, seed_users):
    tokens = {
        role: _login(client, email, "Campus@1234").get_json()["data"]["access_token"]
        for role, email in [
            ("student", seed_users["student_email"]),
            ("lecturer", seed_users["lecturer_email"]),
            ("hod", seed_users["hod_email"]),
            ("admin", seed_users["admin_email"]),
        ]
    }

    expectations = {
        "/api/v1/auth/verify/student": {"student": 200, "lecturer": 403, "hod": 403, "admin": 403},
        "/api/v1/auth/verify/faculty": {"student": 403, "lecturer": 200, "hod": 200, "admin": 403},
        "/api/v1/auth/verify/hod": {"student": 403, "lecturer": 403, "hod": 200, "admin": 403},
        "/api/v1/auth/verify/admin": {"student": 403, "lecturer": 403, "hod": 403, "admin": 200},
    }

    for endpoint, role_codes in expectations.items():
        for role, expected_status in role_codes.items():
            resp = client.get(endpoint, headers=_auth_header(tokens[role]))
            assert resp.status_code == expected_status, (
                f"Expected {expected_status} for {role} on {endpoint}, got {resp.status_code}"
            )


def test_login_rate_limiting_triggers_429():
    from app.extensions import limiter

    app = create_app("testing", config_overrides={"RATELIMIT_ENABLED": True})
    try:
        with app.app_context():
            db.create_all()
            user = User(
                email="ratelimit@campus.edu",
                password_hash=hash_password("Campus@1234"),
                role=SystemRole.STUDENT,
                must_change_password=False,
            )
            db.session.add(user)
            db.session.flush()
            db.session.add(UserProfile(user_id=user.id, full_name="Rate Limit Test"))
            db.session.commit()

            client = app.test_client()
            for _ in range(10):
                resp = _login(client, "ratelimit@campus.edu", "WrongPass!")
                assert resp.status_code == 401

            throttled = _login(client, "ratelimit@campus.edu", "WrongPass!")
            assert throttled.status_code == 429
            assert throttled.get_json()["error"]["code"] == "TOO_MANY_REQUESTS"

            db.session.remove()
            db.drop_all()
    finally:
        limiter.reset()
        limiter.enabled = False
