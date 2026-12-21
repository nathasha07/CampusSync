"""Application configuration classes for CampusSync."""

import os
from urllib.parse import quote_plus


def _build_mysql_uri() -> str:
    """Build a MySQL SQLAlchemy URI from individual env vars when DATABASE_URL is absent."""
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url

    user = os.getenv("DB_USER", "root")
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    db_name = os.getenv("DB_NAME", "campussync_db")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{db_name}?charset=utf8mb4"


class BaseConfig:
    """Shared defaults across all environments."""

    APP_NAME = "CampusSync"
    API_VERSION = "v1"
    SECRET_KEY = os.getenv(
        "SECRET_KEY", "dev-only-campussync-fallback-secret-key-min-32-bytes"
    )
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or SECRET_KEY
    JWT_ALGORITHM = "HS256"
    JWT_ACCESS_TOKEN_EXPIRES_MINUTES = int(
        os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "480")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "connect_args": {"connect_timeout": 2},
    }
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB global upload ceiling
    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads")),
    )
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    # OpenStreetMap / Nominatim / OSRM configurable providers (Phase 7)
    NOMINATIM_BASE_URL = os.getenv(
        "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
    )
    OSRM_BASE_URL = os.getenv("OSRM_BASE_URL", "https://router.project-osrm.org")
    OSM_USER_AGENT = os.getenv("OSM_USER_AGENT", "CampusSync/1.0 (campus-carpool)")
    OSM_CACHE_TTL_HOURS = int(os.getenv("OSM_CACHE_TTL_HOURS", "24"))


class DevelopmentConfig(BaseConfig):
    """Local development configuration targeting MySQL 8.0."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()


class TestingConfig(BaseConfig):
    """Isolated test configuration using in-memory SQLite."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URI", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}
    RATELIMIT_ENABLED = False


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit environment secrets."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
