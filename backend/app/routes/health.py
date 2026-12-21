"""Health check and API discovery routes."""

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db

health_bp = Blueprint("health", __name__)


@health_bp.get("/")
def api_index():
    """Return basic API metadata for the v1 root."""
    return jsonify(
        {
            "success": True,
            "data": {
                "app": current_app.config["APP_NAME"],
                "version": current_app.config["API_VERSION"],
                "message": "CampusSync API is running.",
            },
        }
    )


@health_bp.get("/health")
def health_check():
    """Verify API availability and test the configured database connection."""
    db_connected = False
    db_dialect = db.engine.dialect.name
    db_error = None

    try:
        db.session.execute(text("SELECT 1"))
        db_connected = True
    except SQLAlchemyError as exc:
        # Report degraded DB connectivity cleanly instead of failing with a 500 HTML page.
        db_error = exc.__class__.__name__
        current_app.logger.warning("Database health check failed: %s", exc)

    overall_status = "healthy" if db_connected else "degraded"

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "status": overall_status,
                    "app": current_app.config["APP_NAME"],
                    "version": current_app.config["API_VERSION"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "database": {
                        "connected": db_connected,
                        "dialect": db_dialect,
                        "error": db_error,
                    },
                },
            }
        ),
        200,
    )
