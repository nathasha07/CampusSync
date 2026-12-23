"""Blueprint registration for CampusSync API."""

from flask import Flask

from app.routes.academic_resources import academic_resources_bp
from app.routes.admin_imports import admin_imports_bp
from app.routes.admin_users import admin_users_bp
from app.routes.analytics import analytics_bp
from app.routes.auth import auth_bp
from app.routes.bulletins import bulletins_bp
from app.routes.campus_map import campus_map_bp
from app.routes.complaints import complaints_bp
from app.routes.dashboard import dashboard_bp
from app.routes.departments import departments_bp
from app.routes.health import health_bp
from app.routes.lost_found import lost_found_bp
from app.routes.notifications import notifications_bp
from app.routes.profile import profile_bp
from app.routes.reputation import reputation_bp
from app.routes.resources import resources_bp
from app.routes.rides import rides_bp
from app.routes.services import services_bp


def register_blueprints(app: Flask) -> None:
    """Mount all versioned API blueprints onto the Flask app."""
    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(profile_bp, url_prefix="/api/v1/profile")
    app.register_blueprint(dashboard_bp, url_prefix="/api/v1/dashboard")
    app.register_blueprint(departments_bp, url_prefix="/api/v1/departments")
    app.register_blueprint(resources_bp, url_prefix="/api/v1/resources")
    app.register_blueprint(lost_found_bp, url_prefix="/api/v1/lost-found")
    app.register_blueprint(rides_bp, url_prefix="/api/v1/rides")
    app.register_blueprint(bulletins_bp, url_prefix="/api/v1/bulletins")
    app.register_blueprint(complaints_bp, url_prefix="/api/v1/complaints")
    app.register_blueprint(services_bp, url_prefix="/api/v1/services")
    app.register_blueprint(academic_resources_bp, url_prefix="/api/v1/academic-resources")
    app.register_blueprint(campus_map_bp, url_prefix="/api/v1/campus-map")
    app.register_blueprint(reputation_bp, url_prefix="/api/v1/reputation")
    app.register_blueprint(analytics_bp, url_prefix="/api/v1/analytics")
    app.register_blueprint(notifications_bp, url_prefix="/api/v1/notifications")
    app.register_blueprint(admin_users_bp, url_prefix="/api/v1/admin/users")
    app.register_blueprint(admin_imports_bp, url_prefix="/api/v1/admin/imports")
