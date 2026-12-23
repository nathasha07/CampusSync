"""Unified Campus Bulletin service: Notices, Events, Google Forms links, and auto-expiry."""

from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
from app.models.bulletin import (
    Bulletin,
    BulletinRead,
    BulletinStatus,
    BulletinType,
    EventDetail,
    NoticeDetail,
    NoticePriority,
)
from app.models.department import Department
from app.models.user import SystemRole, User
from app.services.notification_service import (
    notify_bulletin_published,
    notify_bulletin_updated,
)
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import (
    delete_uploaded_file,
    save_uploaded_attachment,
    save_uploaded_image,
)

VALID_AUDIENCES = {"ALL", "STUDENTS", "FACULTY", "DEPARTMENT"}


def _parse_iso_datetime(raw: str, field_name: str) -> datetime:
    cleaned = (raw or "").strip()
    if not cleaned:
        raise APIError(f"{field_name} is required.", status_code=400, code="VALIDATION_ERROR")
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError as exc:
        raise APIError(
            f"{field_name} must be a valid ISO-8601 date/time.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def validate_google_forms_url(raw_url: str | None) -> str | None:
    """Validate optional external Google Forms registration URL."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    host = (parsed.netloc or "").lower()
    if parsed.scheme != "https":
        raise APIError(
            "Google Forms registration URL must start with https://.",
            status_code=422,
            code="INVALID_REGISTRATION_URL",
        )
    is_google_form = host == "forms.gle" or (
        (host == "docs.google.com" or host.endswith(".docs.google.com"))
        and "/forms" in parsed.path.lower()
    )
    if not is_google_form:
        raise APIError(
            "Registration URL must be a valid Google Forms link (docs.google.com/forms or forms.gle).",
            status_code=422,
            code="INVALID_REGISTRATION_URL",
        )
    return cleaned[:500]


def expire_due_bulletins() -> int:
    """Backend-enforced automatic expiry: mark due PUBLISHED bulletins as EXPIRED."""
    now = utcnow()
    due_items = Bulletin.query.filter(
        Bulletin.status == BulletinStatus.PUBLISHED,
        Bulletin.expires_at <= now,
    ).all()
    if not due_items:
        return 0

    for item in due_items:
        item.status = BulletinStatus.EXPIRED
    db.session.commit()
    return len(due_items)


def _user_department_id(user: User) -> int | None:
    if user.student_profile:
        return user.student_profile.department_id
    if user.faculty_profile:
        return user.faculty_profile.department_id
    return None


def _parse_notice_priority(raw) -> NoticePriority:
    """Validate and parse a notice priority string (NORMAL, IMPORTANT, or URGENT)."""
    if not isinstance(raw, str):
        raise APIError(
            "priority must be NORMAL, IMPORTANT, or URGENT.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    try:
        return NoticePriority(raw.strip().upper())
    except ValueError as exc:
        raise APIError(
            "priority must be NORMAL, IMPORTANT, or URGENT.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _can_user_view_bulletin(bulletin: Bulletin, user: User) -> bool:
    if user.role == SystemRole.ADMINISTRATOR or bulletin.author_id == user.id:
        return True
    if bulletin.content_type == BulletinType.EVENT:
        # Events are visible college-wide by default.
        return True

    aud = bulletin.target_audience
    if aud == "ALL":
        return True
    if aud == "STUDENTS":
        return user.role in (SystemRole.STUDENT, SystemRole.FACULTY)
    if aud == "FACULTY":
        return user.role == SystemRole.FACULTY
    if aud == "DEPARTMENT":
        return _user_department_id(user) == bulletin.department_id
    return False


def list_active_bulletins(
    user: User,
    content_type: str = "",
    q: str = "",
    category: str = "",
    priority: str = "",
) -> list[dict]:
    """Return active, non-expired Campus Bulletin entries visible to the user."""
    expire_due_bulletins()
    now = utcnow()

    query = Bulletin.query.filter(
        Bulletin.status == BulletinStatus.PUBLISHED,
        Bulletin.expires_at > now,
    )

    if content_type:
        try:
            parsed_type = BulletinType(content_type.strip().upper())
        except ValueError as exc:
            raise APIError("content_type must be NOTICE or EVENT.", status_code=400, code="VALIDATION_ERROR") from exc
        query = query.filter(Bulletin.content_type == parsed_type)

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Bulletin.title).like(pattern),
                func.lower(Bulletin.description).like(pattern),
                func.lower(Bulletin.category).like(pattern),
            )
        )

    if category:
        query = query.filter(func.lower(Bulletin.category) == category.strip().lower())

    items = query.order_by(Bulletin.published_at.desc(), Bulletin.created_at.desc()).all()

    if priority:
        pri_upper = priority.strip().upper()
        items = [
            b
            for b in items
            if b.content_type == BulletinType.NOTICE
            and b.notice_detail is not None
            and b.notice_detail.priority.value == pri_upper
        ]

    visible = [b for b in items if _can_user_view_bulletin(b, user)]

    # Pinned notices stay at the top of the feed.
    visible.sort(
        key=lambda b: (
            1
            if (b.content_type == BulletinType.NOTICE and b.notice_detail and b.notice_detail.is_pinned)
            else 0,
            b.published_at or b.created_at,
        ),
        reverse=True,
    )

    read_ids = {
        r.bulletin_id
        for r in BulletinRead.query.filter_by(user_id=user.id).all()
    }
    return [b.to_dict(is_read=(b.id in read_ids)) for b in visible]


def list_archive_bulletins(
    content_type: str = "", status: str = "", q: str = ""
) -> list[dict]:
    """Administrator archive listing covering EXPIRED, ARCHIVED, CANCELLED, and DRAFT."""
    expire_due_bulletins()
    query = Bulletin.query

    if status:
        try:
            parsed_status = BulletinStatus(status.strip().upper())
        except ValueError as exc:
            raise APIError("Invalid bulletin status filter.", status_code=400, code="VALIDATION_ERROR") from exc
        query = query.filter(Bulletin.status == parsed_status)
    else:
        query = query.filter(
            Bulletin.status.in_(
                [BulletinStatus.EXPIRED, BulletinStatus.ARCHIVED, BulletinStatus.CANCELLED]
            )
        )

    if content_type:
        try:
            query = query.filter(
                Bulletin.content_type == BulletinType(content_type.strip().upper())
            )
        except ValueError as exc:
            raise APIError("Invalid content_type.", status_code=400, code="VALIDATION_ERROR") from exc

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Bulletin.title).like(pattern),
                func.lower(Bulletin.description).like(pattern),
            )
        )

    return [b.to_dict() for b in query.order_by(Bulletin.expires_at.desc()).all()]


def create_bulletin(
    author: User, data: dict, file_upload: FileStorage | None = None
) -> Bulletin:
    """Create and publish (or save as draft) a unified NOTICE or EVENT bulletin."""
    if author.role == SystemRole.STUDENT:
        raise APIError(
            "Students cannot publish notices or events.",
            status_code=403,
            code="FORBIDDEN",
        )

    try:
        content_type = BulletinType((data.get("content_type") or "").strip().upper())
    except ValueError as exc:
        raise APIError("content_type must be NOTICE or EVENT.", status_code=400, code="VALIDATION_ERROR") from exc

    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    category = (data.get("category") or "").strip().upper()
    if not title or not description or not category:
        raise APIError(
            "title, description, and category are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    expires_at = _parse_iso_datetime(data.get("expires_at", ""), "expires_at")
    now = utcnow()
    if expires_at <= now:
        raise APIError(
            "expires_at must be in the future.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    status_raw = (data.get("status") or "PUBLISHED").strip().upper()
    if status_raw not in ("PUBLISHED", "DRAFT"):
        raise APIError("Initial status must be PUBLISHED or DRAFT.", status_code=422, code="VALIDATION_ERROR")
    status = BulletinStatus(status_raw)

    dept_id = data.get("department_id")
    parsed_dept_id = int(dept_id) if dept_id and str(dept_id).isdigit() else _user_department_id(author)
    if parsed_dept_id is not None and db.session.get(Department, parsed_dept_id) is None:
        raise APIError("Selected department does not exist.", status_code=422, code="VALIDATION_ERROR")

    if content_type == BulletinType.EVENT:
        # Events are college-wide by default (no department-specific restriction).
        target_audience = "ALL"
    else:
        target_audience = (data.get("target_audience") or "ALL").strip().upper()
        if target_audience not in VALID_AUDIENCES:
            raise APIError(
                f"target_audience must be one of {', '.join(sorted(VALID_AUDIENCES))}.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        if target_audience == "DEPARTMENT" and parsed_dept_id is None:
            raise APIError(
                "Department-targeted notices require a department_id.",
                status_code=422,
                code="VALIDATION_ERROR",
            )

    # Validate subtype fields and uploads BEFORE staging DB records
    notice_priority = NoticePriority.NORMAL
    notice_pinned = False
    attachment_filename = None
    event_data: dict = {}
    poster_filename = None

    if content_type == BulletinType.NOTICE:
        raw_priority = data.get("priority")
        if raw_priority is None or (isinstance(raw_priority, str) and not raw_priority.strip()):
            notice_priority = NoticePriority.NORMAL
        else:
            notice_priority = _parse_notice_priority(raw_priority)

        notice_pinned = str(data.get("is_pinned", "false")).lower() == "true"
        if notice_pinned and author.role != SystemRole.ADMINISTRATOR:
            raise APIError(
                "Only administrators can pin notices.",
                status_code=403,
                code="FORBIDDEN",
            )
        if file_upload and file_upload.filename:
            attachment_filename = save_uploaded_attachment(file_upload, "bulletins")
    else:
        organizer = (data.get("organizer") or "").strip()
        venue = (data.get("venue") or "").strip()
        if not organizer or not venue:
            raise APIError(
                "Events require organizer and venue.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        start_at = _parse_iso_datetime(data.get("start_at", ""), "start_at")
        end_at = _parse_iso_datetime(data.get("end_at", ""), "end_at")
        if end_at < start_at:
            raise APIError("Event end_at must be after start_at.", status_code=422, code="VALIDATION_ERROR")

        reg_url = validate_google_forms_url(data.get("registration_url"))
        reg_deadline = (
            _parse_iso_datetime(data["registration_deadline"], "registration_deadline")
            if data.get("registration_deadline")
            else None
        )
        if file_upload and file_upload.filename:
            poster_filename = save_uploaded_image(file_upload, "bulletins")
        event_data = {
            "organizer": organizer[:150],
            "venue": venue[:200],
            "start_at": start_at,
            "end_at": end_at,
            "registration_url": reg_url,
            "registration_deadline": reg_deadline,
        }

    bulletin = Bulletin(
        content_type=content_type,
        title=title[:200],
        description=description,
        category=category[:60],
        author_id=author.id,
        department_id=parsed_dept_id,
        target_audience=target_audience,
        published_at=now if status == BulletinStatus.PUBLISHED else None,
        expires_at=expires_at,
        status=status,
    )
    db.session.add(bulletin)
    db.session.flush()

    if content_type == BulletinType.NOTICE:
        db.session.add(
            NoticeDetail(
                bulletin_id=bulletin.id,
                priority=notice_priority,
                is_pinned=notice_pinned,
                attachment_filename=attachment_filename,
            )
        )
    else:
        db.session.add(
            EventDetail(
                bulletin_id=bulletin.id,
                organizer=event_data["organizer"],
                venue=event_data["venue"],
                start_at=event_data["start_at"],
                end_at=event_data["end_at"],
                registration_url=event_data["registration_url"],
                registration_deadline=event_data["registration_deadline"],
                poster_filename=poster_filename,
            )
        )

    db.session.flush()
    if status == BulletinStatus.PUBLISHED:
        notify_bulletin_published(bulletin, actor_user_id=author.id)

    record_audit_log(
        action="BULLETIN_CREATED",
        actor_user_id=author.id,
        entity_type="bulletin",
        entity_id=bulletin.id,
        details={"content_type": content_type.value, "status": status.value},
    )
    db.session.commit()
    return bulletin


def update_bulletin(bulletin_id: int, actor: User, data: dict) -> Bulletin:
    """Edit own bulletin or allow administrator moderation."""
    bulletin = db.session.get(Bulletin, bulletin_id)
    if bulletin is None:
        raise APIError("Bulletin entry not found.", status_code=404, code="NOT_FOUND")

    is_admin = actor.role == SystemRole.ADMINISTRATOR
    if bulletin.author_id != actor.id and not is_admin:
        raise APIError("Only the author or an administrator can edit this bulletin.", status_code=403, code="FORBIDDEN")

    old_status = bulletin.status
    old_priority = (
        bulletin.notice_detail.priority
        if bulletin.content_type == BulletinType.NOTICE and bulletin.notice_detail
        else None
    )
    just_published = False
    priority_escalated = False

    if "title" in data and (data["title"] or "").strip():
        bulletin.title = data["title"].strip()[:200]
    if "description" in data and (data["description"] or "").strip():
        bulletin.description = data["description"].strip()
    if "expires_at" in data and data["expires_at"]:
        bulletin.expires_at = _parse_iso_datetime(data["expires_at"], "expires_at")

    if "status" in data and data["status"]:
        try:
            new_status = BulletinStatus(data["status"].strip().upper())
        except ValueError as exc:
            raise APIError("Invalid bulletin status.", status_code=422, code="VALIDATION_ERROR") from exc
        if new_status == BulletinStatus.ARCHIVED and not is_admin:
            raise APIError("Only administrators can archive bulletins.", status_code=403, code="FORBIDDEN")
        bulletin.status = new_status
        if new_status == BulletinStatus.PUBLISHED and bulletin.published_at is None:
            bulletin.published_at = utcnow()
            just_published = True

    if "moderation_note" in data:
        if not is_admin:
            raise APIError("Only administrators can set moderation notes.", status_code=403, code="FORBIDDEN")
        bulletin.moderation_note = (data["moderation_note"] or "").strip()[:500] or None

    if bulletin.content_type == BulletinType.NOTICE and bulletin.notice_detail:
        if "is_pinned" in data:
            if not is_admin:
                raise APIError("Only administrators can pin or unpin notices.", status_code=403, code="FORBIDDEN")
            bulletin.notice_detail.is_pinned = bool(data["is_pinned"])
        if "priority" in data:
            raw_priority = data.get("priority")
            if raw_priority is not None and not (
                isinstance(raw_priority, str) and not raw_priority.strip()
            ):
                new_priority = _parse_notice_priority(raw_priority)
                bulletin.notice_detail.priority = new_priority
                if (
                    old_priority == NoticePriority.NORMAL
                    and new_priority in (NoticePriority.IMPORTANT, NoticePriority.URGENT)
                ):
                    priority_escalated = True

    if bulletin.content_type == BulletinType.EVENT and bulletin.event_detail:
        if "registration_url" in data:
            bulletin.event_detail.registration_url = validate_google_forms_url(data["registration_url"])
        if "venue" in data and (data["venue"] or "").strip():
            bulletin.event_detail.venue = data["venue"].strip()[:200]

    if just_published:
        notify_bulletin_published(bulletin, actor_user_id=actor.id)
    elif (
        old_status == BulletinStatus.PUBLISHED
        and bulletin.status == BulletinStatus.CANCELLED
    ):
        notify_bulletin_updated(bulletin, event_kind="CANCELLED", actor_user_id=actor.id)
    elif priority_escalated and bulletin.status == BulletinStatus.PUBLISHED:
        notify_bulletin_updated(bulletin, event_kind="ESCALATED", actor_user_id=actor.id)

    record_audit_log(
        action="BULLETIN_UPDATED",
        actor_user_id=actor.id,
        entity_type="bulletin",
        entity_id=bulletin.id,
    )
    db.session.commit()
    return bulletin


def delete_bulletin(bulletin_id: int, actor: User) -> None:
    """Delete a bulletin (author or administrator) and clean up uploaded file."""
    bulletin = db.session.get(Bulletin, bulletin_id)
    if bulletin is None:
        raise APIError("Bulletin entry not found.", status_code=404, code="NOT_FOUND")
    if bulletin.author_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError("You do not have permission to delete this bulletin.", status_code=403, code="FORBIDDEN")

    filename = None
    if bulletin.notice_detail and bulletin.notice_detail.attachment_filename:
        filename = bulletin.notice_detail.attachment_filename
    elif bulletin.event_detail and bulletin.event_detail.poster_filename:
        filename = bulletin.event_detail.poster_filename

    db.session.delete(bulletin)
    db.session.commit()
    delete_uploaded_file("bulletins", filename)


def mark_bulletin_read(bulletin_id: int, user: User) -> None:
    """Mark an active, published, authorized bulletin post as read by the current user."""
    bulletin = db.session.get(Bulletin, bulletin_id)
    if bulletin is None:
        raise APIError("Bulletin entry not found.", status_code=404, code="NOT_FOUND")

    expires_at = bulletin.expires_at
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if (
        bulletin.status != BulletinStatus.PUBLISHED
        or expires_at is None
        or expires_at <= utcnow()
    ):
        raise APIError("Bulletin entry not found.", status_code=404, code="NOT_FOUND")

    if not _can_user_view_bulletin(bulletin, user):
        raise APIError(
            "You do not have permission to access this bulletin.",
            status_code=403,
            code="FORBIDDEN",
        )

    existing = BulletinRead.query.filter_by(bulletin_id=bulletin_id, user_id=user.id).first()
    if existing is None:
        db.session.add(BulletinRead(bulletin_id=bulletin_id, user_id=user.id))
        db.session.commit()
