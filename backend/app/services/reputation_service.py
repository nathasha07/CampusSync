"""Core Reputation and Contributions engine (Phase 14)."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.base import utcnow
from app.models.reputation import (
    Badge,
    BadgeCriteriaType,
    BadgeHistoryAction,
    CANONICAL_SOURCE_ENTITY_TYPES,
    ContributionEvent,
    ContributionStatus,
    ReputationRule,
    UserBadge,
    UserBadgeHistory,
)
from app.models.user import SystemRole, User, UserProfile
from app.services.notification_service import create_notifications_for_users
from app.utils.audit import record_audit_log
from app.utils.errors import APIError

REPUTATION_NOTIFICATION_CATEGORY = "REPUTATION"
REPUTATION_LINK_PATH = "/reputation"
CORE_CONTRIBUTION_MODULES: frozenset[str] = frozenset(
    {"RESOURCE_EXCHANGE", "LOST_FOUND", "ACADEMIC_RESOURCES"}
)
RESOURCE_EXCHANGE_COOLDOWN_DAYS = 30


def build_pair_key(user_a_id: int, user_b_id: int) -> str:
    """Return a canonical symmetric pair key for two distinct users."""
    if user_a_id == user_b_id:
        raise APIError(
            "A student cannot be paired with themselves for a contribution.",
            status_code=400,
            code="SELF_PAIR_NOT_ALLOWED",
        )
    low, high = (user_a_id, user_b_id) if user_a_id < user_b_id else (user_b_id, user_a_id)
    return f"{low}:{high}"


def is_eligible_student(user: User | None) -> bool:
    """Return True only for active STUDENT accounts (Faculty/HOD/Admin never earn points)."""
    return user is not None and bool(user.is_active) and user.role == SystemRole.STUDENT


def validate_contribution_event_fields(
    *,
    user_id: int,
    rule: ReputationRule,
    source_entity_type: str,
    source_entity_id: int | None,
    counterparty_user_id: int | None = None,
    points_override: int | None = None,
) -> int:
    """Validate server-derived contribution fields and return authoritative points.

    Never trusts client-supplied point values or user IDs: points are always derived
    from the server-side ``ReputationRule`` (with range bounds for manual awards),
    and self-pair contributions (``user_id == counterparty_user_id``) are rejected.
    """
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise APIError(
            "A valid recipient user_id is required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    if counterparty_user_id is not None:
        if (
            not isinstance(counterparty_user_id, int)
            or isinstance(counterparty_user_id, bool)
            or counterparty_user_id <= 0
        ):
            raise APIError(
                "Invalid counterparty_user_id.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        if counterparty_user_id == user_id:
            raise APIError(
                "A contribution event cannot have the same user as both recipient and counterparty.",
                status_code=400,
                code="SELF_PAIR_NOT_ALLOWED",
            )

    if source_entity_type not in CANONICAL_SOURCE_ENTITY_TYPES:
        allowed = ", ".join(CANONICAL_SOURCE_ENTITY_TYPES)
        raise APIError(
            f"Invalid source_entity_type. Allowed lowercase values: {allowed}.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    if source_entity_type == "admin_manual":
        if source_entity_id is not None:
            raise APIError(
                "source_entity_id must be NULL for admin_manual awards.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        if (
            points_override is None
            or not isinstance(points_override, int)
            or isinstance(points_override, bool)
        ):
            raise APIError(
                "An integer point amount is required for manual awards.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        min_pts = rule.min_points if rule.min_points is not None else 1
        max_pts = rule.max_points if rule.max_points is not None else min_pts
        if points_override < min_pts or points_override > max_pts:
            raise APIError(
                f"Manual award points must be between {min_pts} and {max_pts}.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        resolved_points = points_override
    else:
        if (
            source_entity_id is None
            or not isinstance(source_entity_id, int)
            or isinstance(source_entity_id, bool)
            or source_entity_id <= 0
        ):
            raise APIError(
                "A valid source_entity_id is required for automated contribution events.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        if points_override is not None:
            raise APIError(
                "Point overrides are not permitted for automated contribution rules.",
                status_code=400,
                code="VALIDATION_ERROR",
            )
        resolved_points = rule.points

    if not isinstance(resolved_points, int) or resolved_points <= 0:
        raise APIError(
            "Contribution points must be a positive integer.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    return resolved_points


def build_contribution_event(
    *,
    user_id: int,
    rule: ReputationRule,
    source_entity_type: str,
    source_entity_id: int | None,
    summary: str,
    counterparty_user_id: int | None = None,
    created_by_id: int | None = None,
    points_override: int | None = None,
) -> ContributionEvent:
    """Construct a validated ContributionEvent instance without committing."""
    clean_summary = (summary or "").strip()
    if not clean_summary:
        raise APIError(
            "A contribution summary is required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    resolved_points = validate_contribution_event_fields(
        user_id=user_id,
        rule=rule,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        counterparty_user_id=counterparty_user_id,
        points_override=points_override,
    )

    pair_key = None
    if rule.module == "RESOURCE_EXCHANGE" and counterparty_user_id is not None:
        pair_key = build_pair_key(user_id, counterparty_user_id)

    return ContributionEvent(
        user_id=user_id,
        rule_code=rule.code,
        module=rule.module,
        points_awarded=resolved_points,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        counterparty_user_id=counterparty_user_id,
        pair_key=pair_key,
        summary=clean_summary[:255],
        status=ContributionStatus.AWARDED,
        created_by_id=created_by_id,
    )


def _lock_user_pair(user_a_id: int, user_b_id: int) -> None:
    """Lock two user rows in ascending ID order to avoid cooldown races and deadlocks."""
    ids = sorted({user_a_id, user_b_id})
    User.query.filter(User.id.in_(ids)).order_by(User.id.asc()).with_for_update().all()


def is_resource_exchange_pair_in_cooldown(
    user_a_id: int,
    user_b_id: int,
    cooldown_days: int = RESOURCE_EXCHANGE_COOLDOWN_DAYS,
) -> bool:
    """Return True if the student pair has any AWARDED Resource Exchange event within cooldown.

    Symmetric across all Resource Exchange types and both directions. Revoked awards
    do not count; reinstated awards count using their original ``created_at`` timestamp.
    """
    if cooldown_days <= 0:
        return False
    pair_key = build_pair_key(user_a_id, user_b_id)
    _lock_user_pair(user_a_id, user_b_id)
    cutoff = utcnow() - timedelta(days=cooldown_days)
    recent = (
        ContributionEvent.query.filter(
            ContributionEvent.pair_key == pair_key,
            ContributionEvent.module == "RESOURCE_EXCHANGE",
            ContributionEvent.status == ContributionStatus.AWARDED,
            ContributionEvent.created_at >= cutoff,
        )
        .first()
    )
    return recent is not None


def _get_student_metrics(user_id: int) -> tuple[int, dict[str, int], set[str]]:
    """Aggregate currently AWARDED points, per-rule counts, and qualifying core modules."""
    total_points = int(
        db.session.query(func.coalesce(func.sum(ContributionEvent.points_awarded), 0))
        .filter(
            ContributionEvent.user_id == user_id,
            ContributionEvent.status == ContributionStatus.AWARDED,
        )
        .scalar()
        or 0
    )

    rule_rows = (
        db.session.query(ContributionEvent.rule_code, func.count(ContributionEvent.id))
        .filter(
            ContributionEvent.user_id == user_id,
            ContributionEvent.status == ContributionStatus.AWARDED,
        )
        .group_by(ContributionEvent.rule_code)
        .all()
    )
    rule_counts = {code: int(cnt) for code, cnt in rule_rows}

    module_rows = (
        db.session.query(ContributionEvent.module)
        .filter(
            ContributionEvent.user_id == user_id,
            ContributionEvent.status == ContributionStatus.AWARDED,
            ContributionEvent.module.in_(CORE_CONTRIBUTION_MODULES),
        )
        .distinct()
        .all()
    )
    qualifying_modules = {row[0] for row in module_rows}
    return total_points, rule_counts, qualifying_modules


def recalculate_user_badges(
    user_id: int,
    *,
    source_event_id: int | None = None,
    actor_user_id: int | None = None,
    reason: str | None = None,
) -> list[UserBadgeHistory]:
    """Recalculate a student's badge eligibility from currently AWARDED events.

    Appends EARNED, REVOKED, or REINSTATED history rows only on state transitions
    and stages in-app notifications. Never commits — caller owns transaction boundary.
    """
    total_points, rule_counts, qualifying_modules = _get_student_metrics(user_id)
    badges = Badge.query.filter_by(is_active=True).order_by(Badge.sort_order.asc()).all()
    existing_map = {
        ub.badge_id: ub
        for ub in UserBadge.query.filter_by(user_id=user_id).with_for_update().all()
    }
    now = utcnow()
    clean_reason = (reason or "").strip()[:500] or None
    transitions: list[UserBadgeHistory] = []

    for badge in badges:
        if badge.criteria_type == BadgeCriteriaType.TOTAL_POINTS:
            eligible = total_points >= badge.threshold
        elif badge.criteria_type == BadgeCriteriaType.RULE_COUNT:
            eligible = (
                badge.criteria_rule_code is not None
                and rule_counts.get(badge.criteria_rule_code, 0) >= badge.threshold
            )
        elif badge.criteria_type == BadgeCriteriaType.ALL_MODULES:
            eligible = len(qualifying_modules) >= 3
        else:
            eligible = False

        ub = existing_map.get(badge.id)
        if eligible and ub is None:
            ub = UserBadge(
                user_id=user_id,
                badge_id=badge.id,
                is_active=True,
                first_awarded_at=now,
                last_awarded_at=now,
            )
            db.session.add(ub)
            db.session.flush()
            hist = UserBadgeHistory(
                user_badge_id=ub.id,
                user_id=user_id,
                badge_id=badge.id,
                action=BadgeHistoryAction.EARNED,
                reason=clean_reason or f"Earned badge '{badge.name}'.",
                source_event_id=source_event_id,
                actor_user_id=actor_user_id,
            )
            db.session.add(hist)
            transitions.append(hist)
            create_notifications_for_users(
                [user_id],
                category=REPUTATION_NOTIFICATION_CATEGORY,
                title=f"Badge Earned: {badge.name}",
                message=badge.description,
                link_path=REPUTATION_LINK_PATH,
            )
        elif eligible and ub is not None and not ub.is_active:
            ub.is_active = True
            ub.last_awarded_at = now
            hist = UserBadgeHistory(
                user_badge_id=ub.id,
                user_id=user_id,
                badge_id=badge.id,
                action=BadgeHistoryAction.REINSTATED,
                reason=clean_reason or f"Badge '{badge.name}' reinstated.",
                source_event_id=source_event_id,
                actor_user_id=actor_user_id,
            )
            db.session.add(hist)
            transitions.append(hist)
            create_notifications_for_users(
                [user_id],
                category=REPUTATION_NOTIFICATION_CATEGORY,
                title=f"Badge Reinstated: {badge.name}",
                message=clean_reason or f"Your '{badge.name}' badge has been reinstated.",
                link_path=REPUTATION_LINK_PATH,
            )
        elif not eligible and ub is not None and ub.is_active:
            ub.is_active = False
            ub.last_revoked_at = now
            hist = UserBadgeHistory(
                user_badge_id=ub.id,
                user_id=user_id,
                badge_id=badge.id,
                action=BadgeHistoryAction.REVOKED,
                reason=clean_reason or f"Eligibility lost for badge '{badge.name}'.",
                source_event_id=source_event_id,
                actor_user_id=actor_user_id,
            )
            db.session.add(hist)
            transitions.append(hist)
            create_notifications_for_users(
                [user_id],
                category=REPUTATION_NOTIFICATION_CATEGORY,
                title=f"Badge Revoked: {badge.name}",
                message=clean_reason or f"Your '{badge.name}' badge was revoked due to point changes.",
                link_path=REPUTATION_LINK_PATH,
            )

    return transitions


def award_automated_contribution(
    *,
    rule_code: str,
    recipient: User | None,
    source_entity_type: str,
    source_entity_id: int,
    summary: str,
    counterparty_user_id: int | None = None,
    actor_user_id: int | None = None,
) -> ContributionEvent | None:
    """Stage an automated student contribution award without committing.

    Enforces active STUDENT eligibility, active rule check, duplicate prevention
    (never re-awards or auto-reinstates an existing AWARDED or REVOKED record),
    savepoint-safe unique insertion, badge recalculation, audit log, and notification.
    """
    if not is_eligible_student(recipient):
        return None

    rule = ReputationRule.query.filter_by(code=rule_code).first()
    if rule is None or not rule.is_active:
        return None

    existing = ContributionEvent.query.filter_by(
        rule_code=rule_code,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        user_id=recipient.id,
    ).first()
    if existing is not None:
        return None

    event = build_contribution_event(
        user_id=recipient.id,
        rule=rule,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        counterparty_user_id=counterparty_user_id,
        summary=summary,
        created_by_id=actor_user_id,
    )

    try:
        with db.session.begin_nested():
            db.session.add(event)
            db.session.flush()
    except IntegrityError:
        return None

    record_audit_log(
        action="REPUTATION_EVENT_AWARDED",
        actor_user_id=actor_user_id,
        entity_type="contribution_event",
        entity_id=event.id,
        details={
            "user_id": recipient.id,
            "rule_code": rule.code,
            "module": rule.module,
            "points": event.points_awarded,
            "source_entity_type": source_entity_type,
            "source_entity_id": source_entity_id,
        },
    )
    create_notifications_for_users(
        [recipient.id],
        category=REPUTATION_NOTIFICATION_CATEGORY,
        title=f"+{event.points_awarded} Reputation Points Earned",
        message=event.summary,
        link_path=REPUTATION_LINK_PATH,
    )
    recalculate_user_badges(
        recipient.id,
        source_event_id=event.id,
        actor_user_id=actor_user_id,
        reason=f"Earned from {rule.name}.",
    )
    return event


def record_resource_exchange_awards(
    *,
    request_id: int,
    owner: User,
    requester: User,
    preference: str,
    listing_title: str,
    listing_removed: bool,
    actor_user_id: int,
) -> dict:
    """Apply Resource Exchange reputation logic inside the caller's transaction."""
    if preference == "LEND":
        candidates = [
            ("RESOURCE_LEND_OWNER", owner, requester.id, f"Completed LEND (owner): {listing_title}"),
            (
                "RESOURCE_LEND_BORROWER",
                requester,
                owner.id,
                f"Returned LEND item (borrower): {listing_title}",
            ),
        ]
    elif preference == "EXCHANGE":
        candidates = [
            (
                "RESOURCE_EXCHANGE_PARTICIPANT",
                owner,
                requester.id,
                f"Completed EXCHANGE: {listing_title}",
            ),
            (
                "RESOURCE_EXCHANGE_PARTICIPANT",
                requester,
                owner.id,
                f"Completed EXCHANGE: {listing_title}",
            ),
        ]
    elif preference == "GIVE_AWAY":
        candidates = [
            (
                "RESOURCE_GIVE_AWAY_GIVER",
                owner,
                requester.id,
                f"Completed GIVE_AWAY: {listing_title}",
            ),
        ]
    else:
        return {"awarded": False, "skipped_reason": "UNSUPPORTED_PREFERENCE", "explanation": None, "events": []}

    eligible_candidates = [c for c in candidates if is_eligible_student(c[1])]
    if not eligible_candidates:
        return {
            "awarded": False,
            "skipped_reason": "NO_ELIGIBLE_STUDENT",
            "explanation": "No reputation points awarded because no eligible active student recipient qualified.",
            "events": [],
        }

    if listing_removed:
        record_audit_log(
            action="REPUTATION_SKIPPED_REMOVED_LISTING",
            actor_user_id=actor_user_id,
            entity_type="resource_request",
            entity_id=request_id,
            details={"preference": preference, "pair_key": build_pair_key(owner.id, requester.id)},
        )
        return {
            "awarded": False,
            "skipped_reason": "LISTING_REMOVED",
            "explanation": "Transaction completed, but no reputation points were awarded because the listing was removed.",
            "events": [],
        }

    # Determine effective cooldown from active rule(s); default 30 days.
    cooldown_days = RESOURCE_EXCHANGE_COOLDOWN_DAYS
    sample_rule = ReputationRule.query.filter_by(code=eligible_candidates[0][0]).first()
    if sample_rule is not None and sample_rule.cooldown_days is not None:
        cooldown_days = sample_rule.cooldown_days

    if is_resource_exchange_pair_in_cooldown(owner.id, requester.id, cooldown_days=cooldown_days):
        pair_key = build_pair_key(owner.id, requester.id)
        record_audit_log(
            action="REPUTATION_SKIPPED_COOLDOWN",
            actor_user_id=actor_user_id,
            entity_type="resource_request",
            entity_id=request_id,
            details={
                "preference": preference,
                "pair_key": pair_key,
                "cooldown_days": cooldown_days,
            },
        )
        return {
            "awarded": False,
            "skipped_reason": "PAIR_COOLDOWN",
            "explanation": (
                f"Transaction completed, but no reputation points were awarded because this student pair "
                f"is within the {cooldown_days}-day Resource Exchange cooldown."
            ),
            "events": [],
        }

    events: list[ContributionEvent] = []
    for rule_code, recipient, counterparty_id, summary in eligible_candidates:
        evt = award_automated_contribution(
            rule_code=rule_code,
            recipient=recipient,
            source_entity_type="resource_request",
            source_entity_id=request_id,
            counterparty_user_id=counterparty_id,
            summary=summary,
            actor_user_id=actor_user_id,
        )
        if evt is not None:
            events.append(evt)

    if not events:
        return {
            "awarded": False,
            "skipped_reason": "NO_AWARD_CREATED",
            "explanation": "Transaction completed with no new reputation points awarded.",
            "events": [],
        }

    return {
        "awarded": True,
        "skipped_reason": None,
        "explanation": f"Awarded reputation points for {len(events)} eligible contribution(s).",
        "events": events,
    }


def _validate_required_text(
    raw,
    field_label: str,
    *,
    max_length: int,
    empty_message: str,
) -> str:
    if not isinstance(raw, str):
        raise APIError(
            f"{field_label} must be a string.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    cleaned = raw.strip()
    if not cleaned:
        raise APIError(
            empty_message,
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(cleaned) > max_length:
        raise APIError(
            f"{field_label} must be {max_length} characters or fewer.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return cleaned


def grant_manual_award(
    *,
    admin: User,
    target_user_id: int,
    points: int,
    summary: str,
    reason: str,
) -> ContributionEvent:
    """Administrator-only manual positive contribution award (+5 to +50) with mandatory reason."""
    if admin.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only administrators can grant manual contribution awards.",
            status_code=403,
            code="FORBIDDEN",
        )

    clean_summary = _validate_required_text(
        summary,
        "Summary",
        max_length=255,
        empty_message="A contribution summary is required.",
    )
    clean_reason = _validate_required_text(
        reason,
        "Reason",
        max_length=500,
        empty_message="A mandatory reason is required for manual contribution awards.",
    )

    recipient = db.session.get(User, target_user_id)
    if recipient is None:
        raise APIError("Target student not found.", status_code=404, code="NOT_FOUND")
    if not is_eligible_student(recipient):
        raise APIError(
            "Manual contribution awards can only be granted to active student accounts.",
            status_code=400,
            code="INELIGIBLE_RECIPIENT",
        )

    rule = ReputationRule.query.filter_by(code="ADMIN_MANUAL_AWARD").first()
    if rule is None or not rule.is_active:
        raise APIError(
            "Manual contribution rule is not active or not configured.",
            status_code=400,
            code="RULE_UNAVAILABLE",
        )

    event = build_contribution_event(
        user_id=recipient.id,
        rule=rule,
        source_entity_type="admin_manual",
        source_entity_id=None,
        summary=clean_summary,
        created_by_id=admin.id,
        points_override=points,
    )
    db.session.add(event)
    db.session.flush()

    record_audit_log(
        action="REPUTATION_MANUAL_AWARD",
        actor_user_id=admin.id,
        entity_type="contribution_event",
        entity_id=event.id,
        details={
            "user_id": recipient.id,
            "points": event.points_awarded,
            "summary": event.summary,
            "reason": clean_reason,
        },
    )
    create_notifications_for_users(
        [recipient.id],
        category=REPUTATION_NOTIFICATION_CATEGORY,
        title=f"+{event.points_awarded} Reputation Points Awarded",
        message=f"{event.summary} — Reason: {clean_reason}"[:500],
        link_path=REPUTATION_LINK_PATH,
    )
    recalculate_user_badges(
        recipient.id,
        source_event_id=event.id,
        actor_user_id=admin.id,
        reason=clean_reason,
    )
    db.session.commit()
    return event


def revoke_contribution_event(
    event_id: int,
    admin: User,
    reason: str,
) -> ContributionEvent:
    """Administrator-only revocation of an AWARDED contribution event with mandatory reason."""
    if admin.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only administrators can revoke contribution awards.",
            status_code=403,
            code="FORBIDDEN",
        )

    clean_reason = _validate_required_text(
        reason,
        "Reason",
        max_length=500,
        empty_message="A mandatory reason is required to revoke a contribution award.",
    )

    event = (
        ContributionEvent.query.filter_by(id=event_id).with_for_update().first()
    )
    if event is None:
        raise APIError("Contribution event not found.", status_code=404, code="NOT_FOUND")
    if event.status != ContributionStatus.AWARDED:
        raise APIError(
            "Only AWARDED contribution events can be revoked.",
            status_code=400,
            code="INVALID_STATE",
        )

    now = utcnow()
    event.status = ContributionStatus.REVOKED
    event.revoked_by_id = admin.id
    event.revocation_reason = clean_reason
    event.revoked_at = now

    record_audit_log(
        action="REPUTATION_EVENT_REVOKED",
        actor_user_id=admin.id,
        entity_type="contribution_event",
        entity_id=event.id,
        details={
            "user_id": event.user_id,
            "rule_code": event.rule_code,
            "points": event.points_awarded,
            "reason": clean_reason,
        },
    )
    create_notifications_for_users(
        [event.user_id],
        category=REPUTATION_NOTIFICATION_CATEGORY,
        title=f"Reputation Points Revoked (-{event.points_awarded})",
        message=f"{event.summary} — Reason: {clean_reason}"[:500],
        link_path=REPUTATION_LINK_PATH,
    )
    recalculate_user_badges(
        event.user_id,
        source_event_id=event.id,
        actor_user_id=admin.id,
        reason=f"Award revoked: {clean_reason}"[:500],
    )
    db.session.commit()
    return event


def reinstate_contribution_event(
    event_id: int,
    admin: User,
    reason: str,
) -> ContributionEvent:
    """Administrator-only reinstatement of a REVOKED contribution event with mandatory reason."""
    if admin.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only administrators can reinstate contribution awards.",
            status_code=403,
            code="FORBIDDEN",
        )

    clean_reason = _validate_required_text(
        reason,
        "Reason",
        max_length=500,
        empty_message="A mandatory reason is required to reinstate a contribution award.",
    )

    event = (
        ContributionEvent.query.filter_by(id=event_id).with_for_update().first()
    )
    if event is None:
        raise APIError("Contribution event not found.", status_code=404, code="NOT_FOUND")
    if event.status != ContributionStatus.REVOKED:
        raise APIError(
            "Only REVOKED contribution events can be reinstated.",
            status_code=400,
            code="INVALID_STATE",
        )

    recipient = db.session.get(User, event.user_id)
    if not is_eligible_student(recipient):
        raise APIError(
            "Cannot reinstate points for an inactive or non-student account.",
            status_code=400,
            code="INELIGIBLE_RECIPIENT",
        )

    now = utcnow()
    event.status = ContributionStatus.AWARDED
    event.reinstated_by_id = admin.id
    event.reinstatement_reason = clean_reason
    event.reinstated_at = now

    record_audit_log(
        action="REPUTATION_EVENT_REINSTATED",
        actor_user_id=admin.id,
        entity_type="contribution_event",
        entity_id=event.id,
        details={
            "user_id": event.user_id,
            "rule_code": event.rule_code,
            "points": event.points_awarded,
            "reason": clean_reason,
        },
    )
    create_notifications_for_users(
        [event.user_id],
        category=REPUTATION_NOTIFICATION_CATEGORY,
        title=f"Reputation Points Reinstated (+{event.points_awarded})",
        message=f"{event.summary} — Reason: {clean_reason}"[:500],
        link_path=REPUTATION_LINK_PATH,
    )
    recalculate_user_badges(
        event.user_id,
        source_event_id=event.id,
        actor_user_id=admin.id,
        reason=f"Award reinstated: {clean_reason}"[:500],
    )
    db.session.commit()
    return event


def get_student_reputation_summary(user: User) -> dict:
    """Return a student's points, badge states, badge history, and contribution ledger."""
    total_points, rule_counts, qualifying_modules = _get_student_metrics(user.id)
    badges = Badge.query.filter_by(is_active=True).order_by(Badge.sort_order.asc()).all()
    user_badges = {
        ub.badge_id: ub
        for ub in UserBadge.query.filter_by(user_id=user.id).all()
    }
    badge_progress = []
    for badge in badges:
        if badge.criteria_type == BadgeCriteriaType.TOTAL_POINTS:
            current_val = total_points
            target_val = badge.threshold
        elif badge.criteria_type == BadgeCriteriaType.RULE_COUNT:
            current_val = rule_counts.get(badge.criteria_rule_code or "", 0)
            target_val = badge.threshold
        else:
            current_val = len(qualifying_modules)
            target_val = 3

        ub = user_badges.get(badge.id)
        badge_progress.append(
            {
                "badge": badge.to_dict(),
                "is_earned": bool(ub and ub.is_active),
                "ever_earned": ub is not None,
                "first_awarded_at": ub.first_awarded_at.isoformat() if ub else None,
                "last_awarded_at": ub.last_awarded_at.isoformat() if ub else None,
                "last_revoked_at": ub.last_revoked_at.isoformat() if ub and ub.last_revoked_at else None,
                "current_progress": min(current_val, target_val),
                "target_progress": target_val,
            }
        )

    events = (
        ContributionEvent.query.filter_by(user_id=user.id)
        .order_by(ContributionEvent.created_at.desc(), ContributionEvent.id.desc())
        .all()
    )
    history = (
        UserBadgeHistory.query.filter_by(user_id=user.id)
        .order_by(UserBadgeHistory.created_at.desc(), UserBadgeHistory.id.desc())
        .all()
    )
    return {
        "eligible": is_eligible_student(user),
        "total_points": total_points,
        "qualifying_modules": sorted(qualifying_modules),
        "active_badge_count": sum(1 for item in badge_progress if item["is_earned"]),
        "badges": badge_progress,
        "contribution_events": [e.to_dict(include_admin_meta=False) for e in events],
        "badge_history": [h.to_dict() for h in history],
    }


ALLOWED_CONTRIBUTION_MODULES: tuple[str, ...] = (
    "RESOURCE_EXCHANGE",
    "LOST_FOUND",
    "ACADEMIC_RESOURCES",
    "ADMIN",
)


def serialize_reputation_outcome(rep_result: dict | None) -> dict:
    """Serialize a Resource Exchange reputation outcome safely for JSON responses."""
    if not rep_result:
        return {
            "awarded": False,
            "skipped_reason": None,
            "explanation": None,
            "points_events": [],
        }
    return {
        "awarded": bool(rep_result.get("awarded")),
        "skipped_reason": rep_result.get("skipped_reason"),
        "explanation": rep_result.get("explanation"),
        "points_events": [
            e.to_dict(include_admin_meta=False) for e in (rep_result.get("events") or [])
        ],
    }


def _normalize_pagination(page: int | None, per_page: int | None) -> tuple[int, int]:
    safe_page = page if isinstance(page, int) and not isinstance(page, bool) else 1
    safe_per_page = (
        per_page if isinstance(per_page, int) and not isinstance(per_page, bool) else 20
    )
    return max(1, safe_page), max(1, min(safe_per_page, 100))


def _pagination_meta(page: int, per_page: int, total: int) -> dict[str, int]:
    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": (total + per_page - 1) // per_page,
    }


def _parse_module_filter(raw: str) -> str | None:
    cleaned = (raw or "").strip().upper()
    if not cleaned:
        return None
    if cleaned not in ALLOWED_CONTRIBUTION_MODULES:
        allowed = ", ".join(ALLOWED_CONTRIBUTION_MODULES)
        raise APIError(
            f"Invalid module filter. Allowed values: {allowed}.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    return cleaned


def _parse_status_filter(raw: str) -> ContributionStatus | None:
    cleaned = (raw or "").strip().upper()
    if not cleaned:
        return None
    try:
        return ContributionStatus(cleaned)
    except ValueError as exc:
        raise APIError(
            "Invalid status filter. Allowed values: AWARDED, REVOKED.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_badge_action_filter(raw: str) -> BadgeHistoryAction | None:
    cleaned = (raw or "").strip().upper()
    if not cleaned:
        return None
    try:
        return BadgeHistoryAction(cleaned)
    except ValueError as exc:
        raise APIError(
            "Invalid action filter. Allowed values: EARNED, REVOKED, REINSTATED.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def _parse_iso_date(raw: str, field_name: str) -> date | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise APIError(
            f"Invalid {field_name}. Use YYYY-MM-DD format.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def get_student_reputation_summary_light(user: User) -> dict:
    """Return privacy-safe reputation summary (no leaderboard or rank data)."""
    if not is_eligible_student(user):
        return {
            "eligible": False,
            "total_points": 0,
            "qualifying_modules": [],
            "active_badge_count": 0,
            "next_milestone": None,
            "module_breakdown": {m: 0 for m in ALLOWED_CONTRIBUTION_MODULES},
        }

    total_points, _, qualifying_modules = _get_student_metrics(user.id)

    module_rows = (
        db.session.query(
            ContributionEvent.module,
            func.coalesce(func.sum(ContributionEvent.points_awarded), 0),
        )
        .filter(
            ContributionEvent.user_id == user.id,
            ContributionEvent.status == ContributionStatus.AWARDED,
        )
        .group_by(ContributionEvent.module)
        .all()
    )
    breakdown = {m: 0 for m in ALLOWED_CONTRIBUTION_MODULES}
    for mod, pts in module_rows:
        breakdown[mod] = int(pts)

    active_badge_count = UserBadge.query.filter_by(user_id=user.id, is_active=True).count()
    next_badge = (
        Badge.query.filter(
            Badge.is_active.is_(True),
            Badge.criteria_type == BadgeCriteriaType.TOTAL_POINTS,
            Badge.threshold > total_points,
        )
        .order_by(Badge.threshold.asc())
        .first()
    )
    next_milestone = (
        {
            "code": next_badge.code,
            "name": next_badge.name,
            "threshold": next_badge.threshold,
            "remaining_points": next_badge.threshold - total_points,
        }
        if next_badge is not None
        else None
    )

    return {
        "eligible": True,
        "total_points": total_points,
        "qualifying_modules": sorted(qualifying_modules),
        "active_badge_count": active_badge_count,
        "next_milestone": next_milestone,
        "module_breakdown": breakdown,
    }


def list_student_contributions(
    user: User,
    *,
    module: str = "",
    status: str = "",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Return paginated, privacy-safe contribution events for the authenticated user."""
    page, per_page = _normalize_pagination(page, per_page)
    parsed_module = _parse_module_filter(module)
    parsed_status = _parse_status_filter(status)

    if not is_eligible_student(user):
        return {
            "eligible": False,
            "contributions": [],
            "pagination": _pagination_meta(page, per_page, 0),
        }

    query = ContributionEvent.query.filter_by(user_id=user.id)
    if parsed_module is not None:
        query = query.filter(ContributionEvent.module == parsed_module)
    if parsed_status is not None:
        query = query.filter(ContributionEvent.status == parsed_status)

    total = query.count()
    items = (
        query.order_by(ContributionEvent.created_at.desc(), ContributionEvent.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return {
        "eligible": True,
        "contributions": [e.to_dict(include_admin_meta=False) for e in items],
        "pagination": _pagination_meta(page, per_page, total),
    }


def list_student_badges(user: User) -> dict:
    """Return all active catalog badges with earned state and progress for the user."""
    if not is_eligible_student(user):
        return {
            "eligible": False,
            "active_badge_count": 0,
            "badges": [],
        }

    total_points, rule_counts, qualifying_modules = _get_student_metrics(user.id)
    badges = Badge.query.filter_by(is_active=True).order_by(Badge.sort_order.asc()).all()
    user_badges = {
        ub.badge_id: ub
        for ub in UserBadge.query.filter_by(user_id=user.id).all()
    }
    items = []
    for badge in badges:
        if badge.criteria_type == BadgeCriteriaType.TOTAL_POINTS:
            current_val = total_points
            target_val = badge.threshold
        elif badge.criteria_type == BadgeCriteriaType.RULE_COUNT:
            current_val = rule_counts.get(badge.criteria_rule_code or "", 0)
            target_val = badge.threshold
        else:
            current_val = len(qualifying_modules)
            target_val = 3

        ub = user_badges.get(badge.id)
        items.append(
            {
                "badge": badge.to_dict(),
                "is_earned": bool(ub and ub.is_active),
                "ever_earned": ub is not None,
                "first_awarded_at": ub.first_awarded_at.isoformat() if ub else None,
                "last_awarded_at": ub.last_awarded_at.isoformat() if ub else None,
                "last_revoked_at": (
                    ub.last_revoked_at.isoformat() if ub and ub.last_revoked_at else None
                ),
                "current_progress": min(current_val, target_val),
                "target_progress": target_val,
            }
        )

    return {
        "eligible": True,
        "active_badge_count": sum(1 for i in items if i["is_earned"]),
        "badges": items,
    }


def list_student_badge_history(
    user: User,
    *,
    action: str = "",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Return paginated badge history for the student (stripping actor_user_id)."""
    page, per_page = _normalize_pagination(page, per_page)
    parsed_action = _parse_badge_action_filter(action)

    if not is_eligible_student(user):
        return {
            "eligible": False,
            "history": [],
            "pagination": _pagination_meta(page, per_page, 0),
        }

    query = UserBadgeHistory.query.filter_by(user_id=user.id)
    if parsed_action is not None:
        query = query.filter(UserBadgeHistory.action == parsed_action)

    total = query.count()
    items = (
        query.order_by(UserBadgeHistory.created_at.desc(), UserBadgeHistory.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    history = []
    for row in items:
        entry = row.to_dict()
        # Privacy rule: omit internal administrator actor_user_id from student responses.
        entry.pop("actor_user_id", None)
        history.append(entry)

    return {
        "eligible": True,
        "history": history,
        "pagination": _pagination_meta(page, per_page, total),
    }


def list_public_rules_and_badges() -> dict:
    """Expose active rules, badge definitions, and the cooldown policy (no admin metadata)."""
    rules = (
        ReputationRule.query.filter_by(is_active=True)
        .order_by(ReputationRule.id.asc())
        .all()
    )
    badges = (
        Badge.query.filter_by(is_active=True)
        .order_by(Badge.sort_order.asc())
        .all()
    )
    safe_rules = [
        {
            "code": r.code,
            "module": r.module,
            "name": r.name,
            "description": r.description,
            "points": r.points,
            "min_points": r.min_points,
            "max_points": r.max_points,
            "cooldown_days": r.cooldown_days,
        }
        for r in rules
    ]
    safe_badges = [
        {
            "code": b.code,
            "name": b.name,
            "description": b.description,
            "icon_key": b.icon_key,
            "category": b.category.value,
            "criteria_type": b.criteria_type.value,
            "criteria_rule_code": b.criteria_rule_code,
            "threshold": b.threshold,
            "sort_order": b.sort_order,
        }
        for b in badges
    ]
    return {
        "rules": safe_rules,
        "badges": safe_badges,
        "policy": {
            "eligible_role": "STUDENT",
            "resource_exchange_cooldown_days": RESOURCE_EXCHANGE_COOLDOWN_DAYS,
            "cooldown_scope": "Symmetric across all Resource Exchange types and both directions for the same student pair. Revoked awards do not count; reinstated awards count using their original award timestamp.",
            "manual_award_counts_toward_milestones": True,
            "manual_award_counts_toward_all_rounder": False,
        },
    }


def list_admin_contributions(
    *,
    user_id_raw: str = "",
    rule_code: str = "",
    module: str = "",
    status: str = "",
    source_entity_type: str = "",
    date_from_raw: str = "",
    date_to_raw: str = "",
    q: str = "",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Filter and paginate the full contribution ledger for administrators."""
    page, per_page = _normalize_pagination(page, per_page)
    query = ContributionEvent.query.outerjoin(
        User, ContributionEvent.user_id == User.id
    ).outerjoin(UserProfile, UserProfile.user_id == User.id)

    clean_user_id = (user_id_raw or "").strip()
    if clean_user_id:
        if not clean_user_id.isdigit() or int(clean_user_id) <= 0:
            raise APIError(
                "user_id filter must be a positive integer.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        query = query.filter(ContributionEvent.user_id == int(clean_user_id))

    clean_rule = (rule_code or "").strip().upper()
    if clean_rule:
        query = query.filter(ContributionEvent.rule_code == clean_rule)

    parsed_module = _parse_module_filter(module)
    if parsed_module is not None:
        query = query.filter(ContributionEvent.module == parsed_module)

    parsed_status = _parse_status_filter(status)
    if parsed_status is not None:
        query = query.filter(ContributionEvent.status == parsed_status)

    clean_source_type = (source_entity_type or "").strip()
    if clean_source_type:
        if clean_source_type not in CANONICAL_SOURCE_ENTITY_TYPES:
            allowed = ", ".join(CANONICAL_SOURCE_ENTITY_TYPES)
            raise APIError(
                f"Invalid source_entity_type filter. Allowed lowercase values: {allowed}.",
                status_code=422,
                code="VALIDATION_ERROR",
            )
        query = query.filter(ContributionEvent.source_entity_type == clean_source_type)

    date_from = _parse_iso_date(date_from_raw, "date_from")
    date_to = _parse_iso_date(date_to_raw, "date_to")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise APIError(
            "date_from cannot be after date_to.",
            status_code=422,
            code="VALIDATION_ERROR",
        )
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        query = query.filter(ContributionEvent.created_at >= start_dt)
    if date_to is not None:
        end_exclusive = datetime.combine(
            date_to + timedelta(days=1), time.min, tzinfo=timezone.utc
        )
        query = query.filter(ContributionEvent.created_at < end_exclusive)

    clean_q = (q or "").strip()
    if clean_q:
        pattern = f"%{clean_q.lower()}%"
        query = query.filter(
            or_(
                func.lower(ContributionEvent.summary).like(pattern),
                func.lower(func.coalesce(UserProfile.full_name, "")).like(pattern),
            )
        )

    total = query.count()
    items = (
        query.order_by(ContributionEvent.created_at.desc(), ContributionEvent.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return {
        "contributions": [e.to_dict(include_admin_meta=True) for e in items],
        "pagination": _pagination_meta(page, per_page, total),
    }
