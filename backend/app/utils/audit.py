"""Helper for writing security and administrative audit log entries."""

import json
from typing import Any

from flask import has_request_context, request

from app.extensions import db
from app.models.audit_log import AuditLog


def record_audit_log(
    action: str,
    actor_user_id: int | None = None,
    entity_type: str | None = None,
    entity_id: str | int | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Stage an AuditLog entry in the current SQLAlchemy session."""
    ip_address = None
    if has_request_context():
        ip_address = request.headers.get("X-Forwarded-For", request.remote_addr)

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details_json=json.dumps(details) if details is not None else None,
        ip_address=ip_address,
    )
    db.session.add(entry)
    return entry
