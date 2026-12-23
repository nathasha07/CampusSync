"""Business logic for Lost and Found reporting, claim verification, messaging, and moderation."""

from datetime import date

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
from app.models.lost_found import (
    ClaimStatus,
    LostFoundCategory,
    LostFoundClaim,
    LostFoundItem,
    LostFoundItemStatus,
    LostFoundMessage,
    LostFoundType,
)
from app.models.reputation import ContributionEvent
from app.models.user import SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.services.reputation_service import award_automated_contribution
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import delete_uploaded_file, save_uploaded_image


def _parse_enum(enum_cls, raw: str, label: str):
    try:
        return enum_cls((raw or "").strip().upper())
    except ValueError as exc:
        allowed = ", ".join(e.value for e in enum_cls)
        raise APIError(
            f"Invalid {label}. Allowed values: {allowed}.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def list_items(
    q: str = "",
    report_type: str = "",
    category: str = "",
    status: str = "",
    reporter_id: int | None = None,
    include_removed: bool = False,
) -> list[dict]:
    """Search and filter lost/found reports without exposing private contact fields."""
    query = LostFoundItem.query
    if not include_removed:
        query = query.filter(LostFoundItem.status != LostFoundItemStatus.REMOVED)

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(LostFoundItem.item_name).like(pattern),
                func.lower(LostFoundItem.description).like(pattern),
                func.lower(LostFoundItem.location_hint).like(pattern),
            )
        )
    if report_type:
        query = query.filter(
            LostFoundItem.report_type == _parse_enum(LostFoundType, report_type, "report_type")
        )
    if category:
        query = query.filter(
            LostFoundItem.category == _parse_enum(LostFoundCategory, category, "category")
        )
    if status:
        query = query.filter(
            LostFoundItem.status == _parse_enum(LostFoundItemStatus, status, "status")
        )
    if reporter_id is not None:
        query = query.filter(LostFoundItem.reporter_id == reporter_id)

    return [item.to_dict() for item in query.order_by(LostFoundItem.created_at.desc()).all()]


def create_item(reporter: User, data: dict, image_file: FileStorage | None = None) -> LostFoundItem:
    """Create a lost or found item report with optional validated image."""
    report_type = _parse_enum(LostFoundType, data.get("report_type", ""), "report_type")
    category = _parse_enum(LostFoundCategory, data.get("category", ""), "category")
    item_name = (data.get("item_name") or "").strip()
    description = (data.get("description") or "").strip()
    location_hint = (data.get("location_hint") or "").strip()
    date_raw = (data.get("incident_date") or "").strip()
    verification_prompt = (data.get("verification_prompt") or "").strip()[:300] or None

    if not item_name or not description or not location_hint or not date_raw:
        raise APIError(
            "item_name, description, location_hint, and incident_date are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(item_name) > 150:
        raise APIError("item_name must be 150 characters or fewer.", status_code=422, code="VALIDATION_ERROR")

    try:
        incident_date = date.fromisoformat(date_raw)
    except ValueError as exc:
        raise APIError(
            "incident_date must be in YYYY-MM-DD format.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc

    image_filename = None
    if image_file and image_file.filename:
        image_filename = save_uploaded_image(image_file, "lost_found")

    item = LostFoundItem(
        reporter_id=reporter.id,
        report_type=report_type,
        item_name=item_name,
        description=description,
        category=category,
        incident_date=incident_date,
        location_hint=location_hint[:200],
        verification_prompt=verification_prompt,
        image_filename=image_filename,
        status=LostFoundItemStatus.OPEN,
    )
    db.session.add(item)
    db.session.flush()
    record_audit_log(
        action="LOST_FOUND_ITEM_CREATED",
        actor_user_id=reporter.id,
        entity_type="lost_found_item",
        entity_id=item.id,
        details={"report_type": report_type.value},
    )
    db.session.commit()
    return item


def delete_item(item_id: int, actor: User) -> None:
    """Delete a report (owner or administrator) only if no history exists."""
    item = LostFoundItem.query.filter_by(id=item_id).with_for_update().first()
    if item is None:
        raise APIError("Item report not found.", status_code=404, code="NOT_FOUND")
    if item.reporter_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError("You do not have permission to delete this report.", status_code=403, code="FORBIDDEN")

    claim_ids = [
        cid
        for (cid,) in db.session.query(LostFoundClaim.id)
        .filter(LostFoundClaim.item_id == item.id)
        .all()
    ]
    claims_count = len(claim_ids)
    messages_count = (
        LostFoundMessage.query.filter(LostFoundMessage.claim_id.in_(claim_ids)).count()
        if claim_ids
        else 0
    )
    contribution_count = (
        ContributionEvent.query.filter(
            ContributionEvent.source_entity_type == "lost_found_claim",
            ContributionEvent.source_entity_id.in_(claim_ids),
        ).count()
        if claim_ids
        else 0
    )

    blockers: list[str] = []
    details: dict[str, int] = {}
    if claims_count:
        blockers.append(f"{claims_count} claim(s)")
        details["claims"] = claims_count
    if messages_count:
        blockers.append(f"{messages_count} message(s)")
        details["messages"] = messages_count
    if item.status == LostFoundItemStatus.DISPUTED:
        blockers.append("an active dispute (DISPUTED)")
        details["disputed_item"] = 1
    if contribution_count:
        blockers.append(f"{contribution_count} historical contribution event(s)")
        details["contribution_events"] = contribution_count

    if blockers:
        raise APIError(
            "Cannot permanently delete this item because it has: "
            + ", ".join(blockers)
            + ". Use dispute resolution or soft-removal (status REMOVED) instead.",
            status_code=409,
            code="ITEM_IN_USE",
            details=details,
        )

    old_img = item.image_filename
    record_audit_log(
        action="LOST_FOUND_ITEM_DELETED",
        actor_user_id=actor.id,
        entity_type="lost_found_item",
        entity_id=item.id,
    )
    db.session.delete(item)
    db.session.commit()
    delete_uploaded_file("lost_found", old_img)


def submit_claim(item_id: int, claimant: User, verification_answer: str) -> LostFoundClaim:
    """Submit an ownership/finder claim with verification details."""
    item = LostFoundItem.query.filter_by(id=item_id).with_for_update().first()
    if item is None or item.status == LostFoundItemStatus.REMOVED:
        raise APIError("Item report not found.", status_code=404, code="NOT_FOUND")

    if item.reporter_id == claimant.id:
        raise APIError(
            "You cannot submit a claim on your own report.",
            status_code=400,
            code="SELF_CLAIM_NOT_ALLOWED",
        )

    if item.status in (LostFoundItemStatus.RESOLVED, LostFoundItemStatus.DISPUTED):
        raise APIError(
            f"Claims cannot be submitted while item status is {item.status.value}.",
            status_code=400,
            code="ITEM_CLOSED",
        )

    answer = (verification_answer or "").strip()
    if not answer:
        raise APIError(
            "Verification details are required to submit a claim.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    existing = LostFoundClaim.query.filter(
        LostFoundClaim.item_id == item.id,
        LostFoundClaim.claimant_id == claimant.id,
        LostFoundClaim.status.in_([ClaimStatus.PENDING, ClaimStatus.VERIFIED]),
    ).first()
    if existing is not None:
        raise APIError(
            "You already have an active claim for this item.",
            status_code=409,
            code="DUPLICATE_CLAIM",
        )

    claim = LostFoundClaim(
        item_id=item.id,
        claimant_id=claimant.id,
        verification_answer=answer,
        status=ClaimStatus.PENDING,
    )
    db.session.add(claim)
    if item.status == LostFoundItemStatus.OPEN:
        item.status = LostFoundItemStatus.CLAIM_PENDING
    if item.reporter_id != claimant.id:
        create_notifications_for_users(
            [item.reporter_id],
            category="LOST_FOUND",
            title=f"New Claim: {item.item_name}",
            message="A claim has been submitted for your Lost & Found report.",
            link_path="/lost-found",
        )
    db.session.commit()
    return claim


def _refresh_item_open_or_pending(item: LostFoundItem) -> None:
    active_count = LostFoundClaim.query.filter(
        LostFoundClaim.item_id == item.id,
        LostFoundClaim.status.in_([ClaimStatus.PENDING, ClaimStatus.VERIFIED]),
    ).count()
    if item.status not in (LostFoundItemStatus.RESOLVED, LostFoundItemStatus.REMOVED, LostFoundItemStatus.DISPUTED):
        item.status = LostFoundItemStatus.CLAIM_PENDING if active_count > 0 else LostFoundItemStatus.OPEN


def decide_claim(
    claim_id: int, reporter: User, action: str, decision_note: str = ""
) -> LostFoundClaim:
    """Item reporter verifies or rejects a pending claim."""
    claim = db.session.get(LostFoundClaim, claim_id)
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")
    if claim.item.reporter_id != reporter.id:
        raise APIError(
            "Only the item reporter can verify or reject claims.",
            status_code=403,
            code="FORBIDDEN",
        )
    if claim.status != ClaimStatus.PENDING:
        raise APIError("Only PENDING claims can be decided.", status_code=400, code="INVALID_STATE")

    normalized = (action or "").strip().upper()
    if normalized not in ("VERIFY", "REJECT"):
        raise APIError("Action must be VERIFY or REJECT.", status_code=400, code="VALIDATION_ERROR")

    claim.status = ClaimStatus.VERIFIED if normalized == "VERIFY" else ClaimStatus.REJECTED
    claim.decision_note = (decision_note or "").strip()[:500] or None
    claim.decided_at = utcnow()
    _refresh_item_open_or_pending(claim.item)
    if claim.claimant_id != reporter.id:
        decision_label = "Approved" if normalized == "VERIFY" else "Rejected"
        create_notifications_for_users(
            [claim.claimant_id],
            category="LOST_FOUND",
            title=f"Claim {decision_label}: {claim.item.item_name}",
            message=(
                claim.decision_note
                or f"Your claim was {decision_label.lower()} by the report owner."
            )[:240],
            link_path="/lost-found",
        )
    db.session.commit()
    return claim


def resolve_claim(claim_id: int, reporter: User) -> LostFoundClaim:
    """Mark a VERIFIED claim as resolved, close the item, and award eligible student helper."""
    claim = LostFoundClaim.query.filter_by(id=claim_id).with_for_update().first()
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")

    item = LostFoundItem.query.filter_by(id=claim.item_id).with_for_update().first()
    if item is None:
        raise APIError("Lost & Found item not found.", status_code=404, code="NOT_FOUND")

    if item.reporter_id != reporter.id:
        raise APIError(
            "Only the item reporter can mark this item resolved.",
            status_code=403,
            code="FORBIDDEN",
        )
    if claim.is_suspicious or item.status in (
        LostFoundItemStatus.DISPUTED,
        LostFoundItemStatus.REMOVED,
        LostFoundItemStatus.RESOLVED,
    ):
        raise APIError(
            "Cannot resolve a claim on a disputed, removed, or already resolved item.",
            status_code=400,
            code="INVALID_STATE",
        )
    if claim.status != ClaimStatus.VERIFIED:
        raise APIError(
            "Only VERIFIED claims can be marked resolved.",
            status_code=400,
            code="INVALID_STATE",
        )

    now = utcnow()
    claim.status = ClaimStatus.RESOLVED
    claim.decided_at = claim.decided_at or now
    item.status = LostFoundItemStatus.RESOLVED
    item.resolved_at = now

    competing = LostFoundClaim.query.filter(
        LostFoundClaim.item_id == claim.item_id,
        LostFoundClaim.id != claim.id,
        LostFoundClaim.status == ClaimStatus.PENDING,
    ).all()
    for other in competing:
        other.status = ClaimStatus.REJECTED
        other.decision_note = "Item was resolved with another verified participant."
        other.decided_at = now

    # Helper is the reporter for FOUND items, or the claimant for LOST items.
    if item.report_type == LostFoundType.FOUND:
        helper = item.reporter
        counterparty_id = claim.claimant_id
    else:
        helper = claim.claimant
        counterparty_id = item.reporter_id

    award_event = None
    if helper is not None and helper.id != counterparty_id:
        award_event = award_automated_contribution(
            rule_code="LOST_FOUND_HELPER_RESOLVED",
            recipient=helper,
            source_entity_type="lost_found_claim",
            source_entity_id=claim.id,
            counterparty_user_id=counterparty_id,
            summary=f"Resolved {item.report_type.value} item: {item.item_name}",
            actor_user_id=reporter.id,
        )

    record_audit_log(
        action="LOST_FOUND_CLAIM_RESOLVED",
        actor_user_id=reporter.id,
        entity_type="lost_found_claim",
        entity_id=claim.id,
        details={
            "item_id": item.id,
            "report_type": item.report_type.value,
            "helper_user_id": helper.id if helper else None,
            "reputation_awarded": award_event is not None,
        },
    )
    if claim.claimant_id != reporter.id:
        create_notifications_for_users(
            [claim.claimant_id],
            category="LOST_FOUND",
            title=f"Item Resolved: {item.item_name}",
            message="This Lost & Found case has been marked as resolved.",
            link_path="/lost-found",
        )
    competing_ids = [o.claimant_id for o in competing if o.claimant_id != reporter.id]
    if competing_ids:
        create_notifications_for_users(
            competing_ids,
            category="LOST_FOUND",
            title=f"Claim Closed: {item.item_name}",
            message="This item was resolved with another verified participant.",
            link_path="/lost-found",
        )
    db.session.commit()
    return claim


def flag_suspicious_claim(claim_id: int, actor: User, reason: str) -> LostFoundClaim:
    """Flag a suspicious claim for administrator review and dispute resolution."""
    claim = db.session.get(LostFoundClaim, claim_id)
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")

    if claim.item.reporter_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "Only the item reporter or an administrator can flag a suspicious claim.",
            status_code=403,
            code="FORBIDDEN",
        )

    cleaned = (reason or "").strip()
    if not cleaned:
        raise APIError("A reason is required to flag a suspicious claim.", status_code=400, code="VALIDATION_ERROR")

    newly_flagged = not (claim.is_suspicious or claim.status == ClaimStatus.DISPUTED)
    claim.is_suspicious = True
    claim.suspicious_reason = cleaned[:500]
    claim.status = ClaimStatus.DISPUTED
    claim.item.status = LostFoundItemStatus.DISPUTED
    record_audit_log(
        action="LOST_FOUND_CLAIM_FLAGGED",
        actor_user_id=actor.id,
        entity_type="lost_found_claim",
        entity_id=claim.id,
        details={"reason": claim.suspicious_reason},
    )
    if newly_flagged:
        admin_ids = [
            u.id
            for u in User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).all()
            if u.id != actor.id
        ]
        if admin_ids:
            create_notifications_for_users(
                admin_ids,
                category="LOST_FOUND",
                title=f"Suspicious Claim Flagged: {claim.item.item_name}",
                message="A claim has been flagged for administrator dispute review.",
                link_path="/lost-found",
            )
    db.session.commit()
    return claim


def _assert_claim_participant(claim: LostFoundClaim, user: User) -> None:
    if (
        user.id not in (claim.claimant_id, claim.item.reporter_id)
        and user.role != SystemRole.ADMINISTRATOR
    ):
        raise APIError(
            "You are not authorized to access this claim conversation.",
            status_code=403,
            code="FORBIDDEN",
        )


def list_claim_messages(claim_id: int, actor: User) -> list[dict]:
    """Return protected messages for a claim (participants & admin only)."""
    claim = db.session.get(LostFoundClaim, claim_id)
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")
    _assert_claim_participant(claim, actor)
    return [m.to_dict() for m in claim.messages]


def post_claim_message(claim_id: int, actor: User, body: str) -> LostFoundMessage:
    """Send a protected in-app message between reporter and claimant."""
    claim = db.session.get(LostFoundClaim, claim_id)
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")
    # Lock parent item first to serialize against concurrent delete_item().
    item = LostFoundItem.query.filter_by(id=claim.item_id).with_for_update().first()
    if item is None:
        raise APIError("Item report not found.", status_code=404, code="NOT_FOUND")
    _assert_claim_participant(claim, actor)

    cleaned = (body or "").strip()
    if not cleaned:
        raise APIError("Message body cannot be empty.", status_code=400, code="VALIDATION_ERROR")

    msg = LostFoundMessage(claim_id=claim.id, sender_id=actor.id, body=cleaned)
    db.session.add(msg)
    # Never include private message body in notification content.
    if actor.id == claim.claimant_id:
        recipients = [claim.item.reporter_id]
    elif actor.id == claim.item.reporter_id:
        recipients = [claim.claimant_id]
    else:
        recipients = [claim.item.reporter_id, claim.claimant_id]
    recipients = [uid for uid in recipients if uid != actor.id]
    if recipients:
        create_notifications_for_users(
            recipients,
            category="LOST_FOUND",
            title=f"New Message: {claim.item.item_name}",
            message="You received a new message on your Lost & Found claim.",
            link_path="/lost-found",
        )
    db.session.commit()
    return msg


def admin_resolve_dispute(
    claim_id: int, admin: User, action: str, note: str = ""
) -> LostFoundClaim:
    """Administrator resolves a suspicious/disputed claim."""
    claim = db.session.get(LostFoundClaim, claim_id)
    if claim is None:
        raise APIError("Claim not found.", status_code=404, code="NOT_FOUND")

    normalized = (action or "").strip().upper()
    if normalized not in ("DISMISS_CLAIM", "RESTORE_OPEN", "REMOVE_ITEM"):
        raise APIError(
            "Action must be DISMISS_CLAIM, RESTORE_OPEN, or REMOVE_ITEM.",
            status_code=400,
            code="VALIDATION_ERROR",
        )

    was_disputed = claim.status == ClaimStatus.DISPUTED
    now = utcnow()
    claim.decision_note = (note or "").strip()[:500] or None
    claim.decided_at = now

    if normalized == "DISMISS_CLAIM":
        claim.status = ClaimStatus.REJECTED
        claim.is_suspicious = False
        claim.item.status = LostFoundItemStatus.OPEN
    elif normalized == "RESTORE_OPEN":
        claim.status = ClaimStatus.PENDING
        claim.is_suspicious = False
        claim.item.status = LostFoundItemStatus.CLAIM_PENDING
    else:
        claim.status = ClaimStatus.REJECTED
        claim.item.status = LostFoundItemStatus.REMOVED
        claim.item.moderation_note = claim.decision_note or "Removed by administrator."

    record_audit_log(
        action="LOST_FOUND_DISPUTE_RESOLVED",
        actor_user_id=admin.id,
        entity_type="lost_found_claim",
        entity_id=claim.id,
        details={"action": normalized},
    )
    participants = [
        uid for uid in {claim.item.reporter_id, claim.claimant_id} if uid != admin.id
    ]
    if was_disputed and participants:
        outcome_map = {
            "DISMISS_CLAIM": "Claim dismissed and item reopened.",
            "RESTORE_OPEN": "Dispute cleared and claim restored for review.",
            "REMOVE_ITEM": "Item removed by administrator moderation.",
        }
        create_notifications_for_users(
            participants,
            category="LOST_FOUND",
            title=f"Dispute Resolved: {claim.item.item_name}",
            message=(claim.decision_note or outcome_map[normalized])[:240],
            link_path="/lost-found",
        )
    db.session.commit()
    return claim
