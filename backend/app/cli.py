"""Flask CLI commands for initial database bootstrapping without public signup."""

import click
from flask import Flask
from sqlalchemy import func

from app.extensions import db
from app.models.user import SystemRole, User, UserProfile
from app.data.coet_campus_map_seed import seed_coet_campus_map
from app.data.reputation_seed import seed_reputation_defaults
from app.services.service_booking_service import seed_default_services
from app.utils.audit import record_audit_log
from app.utils.security import hash_password, validate_password_strength


def register_cli_commands(app: Flask) -> None:
    """Attach administrative CLI commands to the Flask app."""

    @app.cli.command("seed-admin")
    @click.option("--email", prompt="Administrator institutional email")
    @click.option("--name", prompt="Administrator full name")
    @click.option(
        "--password",
        prompt=True,
        hide_input=True,
        confirmation_prompt=True,
        help="Initial administrator password.",
    )
    def seed_admin_command(email: str, name: str, password: str) -> None:
        """Create an initial ADMINISTRATOR account securely from the terminal."""
        normalized_email = email.strip().lower()
        existing = User.query.filter(func.lower(User.email) == normalized_email).first()
        if existing is not None:
            raise click.ClickException(f"User '{normalized_email}' already exists.")

        errors = validate_password_strength(password)
        if errors:
            raise click.ClickException(" ".join(errors))

        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            role=SystemRole.ADMINISTRATOR,
            is_active=True,
            must_change_password=False,
        )
        db.session.add(user)
        db.session.flush()

        profile = UserProfile(user_id=user.id, full_name=name.strip())
        db.session.add(profile)
        record_audit_log(
            action="ADMIN_SEEDED",
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        db.session.commit()
        click.echo(f"Created ADMINISTRATOR account: {normalized_email} (id={user.id})")

    @app.cli.command("seed-services")
    def seed_services_command() -> None:
        """Idempotently seed the 13 default Campus Service Booking catalogue items."""
        created = seed_default_services(commit=True)
        click.echo(f"Seeded {created} default campus service(s).")

    @app.cli.command("seed-campus-map")
    def seed_campus_map_command() -> None:
        """Idempotently seed the COET campus map (6 buildings, 19 floors, 165 rooms, 20 SVGs)."""
        stats = seed_coet_campus_map(commit=True)
        click.echo(
            "COET Campus Map seed complete: "
            f"buildings +{stats['buildings_created']} (skipped {stats['buildings_skipped']}), "
            f"floors +{stats['floors_created']} (skipped {stats['floors_skipped']}), "
            f"rooms +{stats['rooms_created']} (skipped {stats['rooms_skipped']}), "
            f"overview_svg +{stats['overview_svg_uploaded']}, "
            f"floor_svgs +{stats['floor_svgs_uploaded']}."
        )

    @app.cli.command("seed-reputation")
    def seed_reputation_command() -> None:
        """Idempotently seed the 7 reputation rules and 9 badges (no historical backfill)."""
        stats = seed_reputation_defaults(commit=True)
        click.echo(
            "Reputation seed complete: "
            f"rules +{stats['rules_created']} (skipped {stats['rules_skipped']}), "
            f"badges +{stats['badges_created']} (skipped {stats['badges_skipped']})."
        )
