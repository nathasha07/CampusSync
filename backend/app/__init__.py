"""Flask application factory for CampusSync."""

import os

from dotenv import load_dotenv
from flask import Flask

from app.config import CONFIG_MAP
from app.extensions import cors, db, limiter, migrate
from app.routes import register_blueprints
from app.utils.errors import register_error_handlers


def create_app(
    config_name: str | None = None,
    config_overrides: dict | None = None,
) -> Flask:
    """Create and configure a Flask application instance."""
    load_dotenv()

    env_name = config_name or os.getenv("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__)
    app.config.from_object(config_cls)
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)
    migrate.init_app(app, db)
    # Import ORM models so SQLAlchemy metadata & Flask-Migrate detect all tables.
    from app import models as _models  # noqa: F401
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )
    limiter.init_app(app)

    register_blueprints(app)
    register_error_handlers(app)

    from app.cli import register_cli_commands

    register_cli_commands(app)

    return app
