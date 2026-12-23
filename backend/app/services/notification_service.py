"""In-app notification generation and read/unread state management."""

from app.extensions import db
from app.models.base import utcnow
from app.models.bulletin import Bulletin, BulletinType, NoticePriority
from app.models.notification import Notification
from app.models.user import FacultyProfile, StudentProfile, SystemRole, User
from app.utils.errors import APIError

DEFAULT_NOTIFICATIONS_PER_PAGE = 20
MAX_NOTIFICATIONS_PER_PAGE = 50
MAX_LINK_PATH_LENGTH = 200


def validate_notification_link_path(link_path: str | None) -> str | None:
    """Validate that a notification link_path is None or a safe same-origin relative path."""
    if link_path is None:
        return None
    if not isinstance(link_path, str):
        raise APIError(
            "Notification link_path must be a string or null.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    cleaned = link_path.strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_LINK_PATH_LENGTH:
        raise APIError(
            f"Notification link_path must be {MAX_LINK_PATH_LENGTH} characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise APIError(
            "Notification link_path must not contain control characters.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    if "\\" in cleaned or not cleaned.startswith("/") or cleaned.startswith("//"):
        raise APIError(
            "Notification link_path must be a safe internal relative path starting with '/'.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return cleaned


def create_notifications_for_users(
    user_ids: list[int],
    category: str,
    title: str,
    message: str,
    link_path: str | None = None,
) -> int:
    """Stage in-app notifications for unique, existing, active user IDs.

    Never commits — callers control transaction boundaries so notifications roll back
    atomically if the triggering workflow fails.
    """
    validated_link = validate_notification_link_path(link_path)

    unique_ids = {
        uid for uid in user_ids if isinstance(uid, int) and not isinstance(uid, bool) and uid > 0
    }
    if not unique_ids:
        return 0

    active_ids = [
        uid
        for (uid,) in db.session.query(User.id)
        .filter(User.id.in_(unique_ids), User.is_active.is_(True))
        .all()
    ]
    for uid in active_ids:
        db.session.add(
            Notification(
                user_id=uid,
                category=category[:40],
                title=title[:200],
                message=message[:500],
                link_path=validated_link,
            )
        )
    return len(active_ids)


def _resolve_bulletin_recipient_ids(bulletin: Bulletin, exclude_user_id: int | None = None) -> list[int]:
    """Return active recipient user IDs matching the bulletin's visibility & department rules."""
    excluded = {uid for uid in (exclude_user_id,) if uid is not None}

    if bulletin.content_type == BulletinType.NOTICE:
        audience = bulletin.target_audience
        if audience == "DEPARTMENT":
            if not bulletin.department_id:
                return []
            stu_ids = [
                uid
                for (uid,) in db.session.query(User.id)
                .join(StudentProfile, StudentProfile.user_id == User.id)
                .filter(
                    User.is_active.is_(True),
                    User.role == SystemRole.STUDENT,
                    StudentProfile.department_id == bulletin.department_id,
                )
                .all()
            ]
            fac_ids = [
                uid
                for (uid,) in db.session.query(User.id)
                .join(FacultyProfile, FacultyProfile.user_id == User.id)
                .filter(
                    User.is_active.is_(True),
                    User.role == SystemRole.FACULTY,
                    FacultyProfile.department_id == bulletin.department_id,
                )
                .all()
            ]
            return [uid for uid in set(stu_ids + fac_ids) if uid not in excluded]

        query = User.query.filter(User.is_active.is_(True))
        if audience == "STUDENTS":
            query = query.filter(User.role == SystemRole.STUDENT)
        elif audience == "FACULTY":
            query = query.filter(User.role == SystemRole.FACULTY)
        return [u.id for u in query.all() if u.id not in excluded]

    query = User.query.filter(User.is_active.is_(True))
    return [u.id for u in query.all() if u.id not in excluded]


def notify_bulletin_published(
    bulletin: Bulletin,
    *,
    actor_user_id: int | None = None,
) -> int:
    """Deliver in-app notifications for important notices or published events."""
    if bulletin.content_type == BulletinType.NOTICE:
        priority = (
            bulletin.notice_detail.priority if bulletin.notice_detail else NoticePriority.NORMAL
        )
        if priority not in (NoticePriority.IMPORTANT, NoticePriority.URGENT):
            return 0
        notif_title = f"[{priority.value}] {bulletin.title}"
        notif_category = "NOTICE"
    else:
        notif_title = f"New Event: {bulletin.title}"
        notif_category = "EVENT"

    excluded_id = actor_user_id if actor_user_id is not None else bulletin.author_id
    recipient_ids = _resolve_bulletin_recipient_ids(bulletin, exclude_user_id=excluded_id)
    return create_notifications_for_users(
        recipient_ids,
        category=notif_category,
        title=notif_title,
        message=bulletin.description[:240],
        link_path="/bulletin",
    )


def notify_bulletin_updated(
    bulletin: Bulletin,
    *,
    event_kind: str,
    actor_user_id: int | None = None,
) -> int:
    """Notify active bulletin audience on priority escalation or cancellation."""
    is_notice = bulletin.content_type == BulletinType.NOTICE
    notif_category = "NOTICE" if is_notice else "EVENT"
    label = "Notice" if is_notice else "Event"

    if event_kind == "ESCALATED":
        priority = (
            bulletin.notice_detail.priority if bulletin.notice_detail else NoticePriority.NORMAL
        )
        if priority not in (NoticePriority.IMPORTANT, NoticePriority.URGENT):
            return 0
        notif_title = f"[{priority.value}] {bulletin.title}"
        notif_message = bulletin.description[:240]
    elif event_kind == "CANCELLED":
        notif_title = f"{label} Cancelled: {bulletin.title}"
        notif_message = (
            (bulletin.moderation_note or f"This {label.lower()} has been cancelled.")[:240]
        )
    else:
        return 0

    recipient_ids = _resolve_bulletin_recipient_ids(bulletin, exclude_user_id=actor_user_id)
    return create_notifications_for_users(
        recipient_ids,
        category=notif_category,
        title=notif_title,
        message=notif_message,
        link_path="/bulletin",
    )


def list_user_notifications(user_id: int, unread_only: bool = False) -> list[dict]:
    """Return up to 50 recent notifications for the given user ordered newest first."""
    query = Notification.query.filter_by(user_id=user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    items = query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(50).all()
    return [n.to_dict() for n in items]


def _parse_int_param(raw: str | None, field_name: str, default: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    cleaned = raw.strip()
    try:
        return int(cleaned)
    except ValueError as exc:
        raise APIError(
            f"{field_name} must be a valid integer.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def list_user_notifications_paginated(
    user_id: int,
    *,
    unread_only: bool = False,
    category: str | None = None,
    page_raw: str | None = None,
    per_page_raw: str | None = None,
) -> dict:
    """Return filtered, paginated notification history plus global unread count and categories."""
    page = _parse_int_param(page_raw, "page", 1)
    per_page = _parse_int_param(per_page_raw, "per_page", DEFAULT_NOTIFICATIONS_PER_PAGE)

    if page < 1:
        raise APIError(
            "page must be at least 1.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    if per_page < 1 or per_page > MAX_NOTIFICATIONS_PER_PAGE:
        raise APIError(
            f"per_page must be between 1 and {MAX_NOTIFICATIONS_PER_PAGE}.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    clean_category = (category or "").strip().upper()
    if len(clean_category) > 40:
        raise APIError(
            "category must be 40 characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )

    query = Notification.query.filter_by(user_id=user_id)
    if clean_category:
        query = query.filter(Notification.category == clean_category)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))

    total = query.count()
    total_pages = (total + per_page - 1) // per_page if total > 0 else 0
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    categories = [
        cat
        for (cat,) in db.session.query(Notification.category)
        .filter(Notification.user_id == user_id)
        .distinct()
        .order_by(Notification.category.asc())
        .all()
    ]

    return {
        "notifications": [n.to_dict() for n in items],
        "unread_count": count_unread_notifications(user_id),
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
        },
        "categories": categories,
    }


def count_unread_notifications(user_id: int) -> int:
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()


def mark_notification_read(notification_id: int, user_id: int) -> Notification:
    notif = db.session.get(Notification, notification_id)
    if notif is None or notif.user_id != user_id:
        raise APIError("Notification not found.", status_code=404, code="NOT_FOUND")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = utcnow()
        db.session.commit()
    return notif


def mark_all_notifications_read(user_id: int) -> int:
    now = utcnow()
    updated = Notification.query.filter_by(user_id=user_id, is_read=False).update(
        {"is_read": True, "read_at": now},
        synchronize_session=False,
    )
    db.session.commit()
    return updated
