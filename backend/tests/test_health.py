"""Foundation tests for API health, discovery, and JSON error handling."""


def test_api_index_returns_metadata(client):
    response = client.get("/api/v1/")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["app"] == "CampusSync"
    assert payload["data"]["version"] == "v1"


def test_health_endpoint_reports_database_status(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "healthy"
    assert payload["data"]["database"]["connected"] is True
    assert payload["data"]["database"]["dialect"] == "sqlite"


def test_not_found_returns_structured_json(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "NOT_FOUND"
    assert "message" in payload["error"]


def test_method_not_allowed_returns_structured_json(client):
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_production_config_requires_explicit_strong_secrets():
    import pytest

    from app import create_app
    from app.config import DEV_FALLBACK_SECRET_KEY

    valid_secret = "p" * 40
    valid_jwt = "j" * 40

    # Missing SECRET_KEY
    with pytest.raises(RuntimeError) as exc_info:
        create_app(
            "production",
            config_overrides={
                "SECRET_KEY": None,
                "JWT_SECRET_KEY": valid_jwt,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            },
        )
    assert "SECRET_KEY" in str(exc_info.value)
    assert valid_jwt not in str(exc_info.value)

    # Missing JWT_SECRET_KEY
    with pytest.raises(RuntimeError) as exc_info:
        create_app(
            "production",
            config_overrides={
                "SECRET_KEY": valid_secret,
                "JWT_SECRET_KEY": "",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            },
        )
    assert "JWT_SECRET_KEY" in str(exc_info.value)
    assert valid_secret not in str(exc_info.value)

    # Development fallback rejected and never echoed
    with pytest.raises(RuntimeError) as exc_info:
        create_app(
            "production",
            config_overrides={
                "SECRET_KEY": DEV_FALLBACK_SECRET_KEY,
                "JWT_SECRET_KEY": valid_jwt,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            },
        )
    assert "development fallback" in str(exc_info.value).lower()
    assert DEV_FALLBACK_SECRET_KEY not in str(exc_info.value)

    with pytest.raises(RuntimeError) as exc_info:
        create_app(
            "production",
            config_overrides={
                "SECRET_KEY": valid_secret,
                "JWT_SECRET_KEY": DEV_FALLBACK_SECRET_KEY,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            },
        )
    assert "JWT_SECRET_KEY" in str(exc_info.value)
    assert DEV_FALLBACK_SECRET_KEY not in str(exc_info.value)

    # Weak/short secret rejected and never echoed
    weak_secret = "too-short-secret"
    with pytest.raises(RuntimeError) as exc_info:
        create_app(
            "production",
            config_overrides={
                "SECRET_KEY": weak_secret,
                "JWT_SECRET_KEY": valid_jwt,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            },
        )
    assert "32 characters" in str(exc_info.value)
    assert weak_secret not in str(exc_info.value)

    # Valid explicit secrets succeed
    prod_app = create_app(
        "production",
        config_overrides={
            "SECRET_KEY": valid_secret,
            "JWT_SECRET_KEY": valid_jwt,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        },
    )
    assert prod_app.config["DEBUG"] is False
    assert prod_app.config["SECRET_KEY"] == valid_secret
    assert prod_app.config["JWT_SECRET_KEY"] == valid_jwt

    # Development & testing configs continue working unchanged
    dev_app = create_app("testing")
    assert dev_app.config["TESTING"] is True
