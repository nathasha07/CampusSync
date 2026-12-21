"""In-app notification generation and read/unread state management."""

from app.extensions import db
from app.models.base import utcnow
from app.models.bulletin import Bulletin, BulletinType, NoticePriority
from app.models.notification import Notification
from app.models.user import FacultyProfile, StudentProfile, SystemRole, User
from app.utils.errors import APIError


def create_notifications_for_users(
    user_ids: list[int],
    category: str,
    title: str,
    message: str,
    link_path: str | None = None,
) -> int:
    """Stage in-app notifications for a list of unique user IDs."""
    unique_ids = set(user_ids)
    for uid in unique_ids:
        db.session.add(
            Notification(
                user_id=uid,
                category=category[:40],
                title=title[:200],
                message=message[:500],
                link_path=link_path[:200] if link_path else None,
            )
        )
    return len(unique_ids)


def notify_bulletin_published(bulletin: Bulletin) -> int:
    """Deliver in-app notifications for important notices or published events."""
    if bulletin.content_type == BulletinType.NOTICE:
        priority = bulletin.notice_detail.priority if bulletin.notice_detail else NoticePriority.NORMAL
        if priority not in (NoticePriority.IMPORTANT, NoticePriority.URGENT):
            return 0
        notif_title = f"[{priority.value}] {bulletin.title}"
        notif_category = "NOTICE"
    else:
        notif_title = f"New Event: {bulletin.title}"
        notif_category = "EVENT"

    query = User.query.filter(User.is_active.is_(True), User.id != bulletin.author_id)

    if bulletin.content_type == BulletinType.NOTICE:
        audience = bulletin.target_audience
        if audience == "STUDENTS":
            query = query.filter(User.role == SystemRole.STUDENT)
        elif audience == "FACULTY":
            query = query.filter(User.role == SystemRole.FACULTY)
        elif audience == "DEPARTMENT" and bulletin.department_id:
            stu_ids = [
                r[0]
                for r in db.session.query(StudentProfile.user_id)
                .filter_by(department_id=bulletin.department_id)
                .all()
            ]
            fac_ids = [
                r[0]
                for r in db.session.query(FacultyProfile.user_id)
                .filter_by(department_id=bulletin.department_id)
                .all()
            ]
            dept_user_ids = [uid for uid in set(stu_ids + fac_ids) if uid != bulletin.author_id]
            return create_notifications_for_users(
                dept_user_ids,
                category=notif_category,
                title=notif_title,
                message=bulletin.description[:240],
                link_path="/bulletin",
            )

    recipient_ids = [u.id for u in query.all()]
    return create_notifications_for_users(
        recipient_ids,
        category=notif_category,
        title=notif_title,
        message=bulletin.description[:240],
        link_path="/bulletin",
    )


def list_user_notifications(user_id: int, unread_only: bool = False) -> list[dict]:
    """Return notifications for the given user ordered newest first."""
    query = Notification.query.filter_by(user_id=user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    items = query.order_by(Notification.created_at.desc()).limit(50).all()
    return [n.to_dict() for n in items]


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
