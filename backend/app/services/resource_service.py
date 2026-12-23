"""Business logic for Resource Exchange listings, requests, returns, and moderation."""

from datetime import date

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
from app.models.reputation import ContributionEvent
from app.models.resource import (
    ExchangePreference,
    ReportStatus,
    ResourceCategory,
    ResourceCondition,
    ResourceListing,
    ResourceReport,
    ResourceRequest,
    ResourceRequestStatus,
    ResourceStatus,
)
from app.models.user import SystemRole, User
from app.services.notification_service import create_notifications_for_users
from app.services.reputation_service import record_resource_exchange_awards
from app.utils.audit import record_audit_log
from app.utils.errors import APIError
from app.utils.uploads import delete_uploaded_file, save_uploaded_image


def _parse_enum(enum_cls, raw_val: str, field_name: str):
    try:
        return enum_cls((raw_val or "").strip().upper())
    except ValueError as exc:
        allowed = ", ".join(e.value for e in enum_cls)
        raise APIError(
            f"Invalid {field_name}. Allowed values: {allowed}.",
            status_code=422,
            code="VALIDATION_ERROR",
        ) from exc


def list_resources(
    q: str = "",
    category: str = "",
    condition: str = "",
    preference: str = "",
    status: str = "",
    owner_id: int | None = None,
    include_removed: bool = False,
) -> list[dict]:
    """Search and filter resource listings."""
    query = ResourceListing.query
    if not include_removed:
        query = query.filter(ResourceListing.status != ResourceStatus.REMOVED)

    if q:
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(ResourceListing.title).like(pattern),
                func.lower(ResourceListing.description).like(pattern),
            )
        )
    if category:
        query = query.filter(
            ResourceListing.category == _parse_enum(ResourceCategory, category, "category")
        )
    if condition:
        query = query.filter(
            ResourceListing.condition == _parse_enum(ResourceCondition, condition, "condition")
        )
    if preference:
        query = query.filter(
            ResourceListing.preference == _parse_enum(ExchangePreference, preference, "preference")
        )
    if status:
        query = query.filter(
            ResourceListing.status == _parse_enum(ResourceStatus, status, "status")
        )
    if owner_id is not None:
        query = query.filter(ResourceListing.owner_id == owner_id)

    items = query.order_by(ResourceListing.created_at.desc()).all()
    return [item.to_dict() for item in items]


def create_listing(
    owner: User, data: dict, image_file: FileStorage | None = None
) -> ResourceListing:
    """Create a new resource listing with optional validated image upload."""
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        raise APIError(
            "Title and description are required.",
            status_code=400,
            code="VALIDATION_ERROR",
        )
    if len(title) > 150:
        raise APIError("Title must be 150 characters or fewer.", status_code=422, code="VALIDATION_ERROR")

    category = _parse_enum(ResourceCategory, data.get("category", ""), "category")
    condition = _parse_enum(ResourceCondition, data.get("condition", ""), "condition")
    preference = _parse_enum(ExchangePreference, data.get("preference", ""), "preference")
    pickup_location = (data.get("pickup_location") or "").strip()[:150] or None

    image_filename = None
    if image_file and image_file.filename:
        image_filename = save_uploaded_image(image_file, "resources")

    listing = ResourceListing(
        owner_id=owner.id,
        title=title,
        description=description,
        category=category,
        condition=condition,
        preference=preference,
        status=ResourceStatus.AVAILABLE,
        pickup_location=pickup_location,
        image_filename=image_filename,
    )
    db.session.add(listing)
    db.session.flush()
    record_audit_log(
        action="RESOURCE_LISTING_CREATED",
        actor_user_id=owner.id,
        entity_type="resource_listing",
        entity_id=listing.id,
    )
    db.session.commit()
    return listing


def update_listing(
    listing_id: int, actor: User, data: dict, image_file: FileStorage | None = None
) -> ResourceListing:
    """Update a listing (owner only; enforces lifecycle, preference, and lock safety)."""
    listing = ResourceListing.query.filter_by(id=listing_id).with_for_update().first()
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id != actor.id:
        raise APIError(
            "Only the listing owner can edit this resource.",
            status_code=403,
            code="FORBIDDEN",
        )

    if listing.status == ResourceStatus.REMOVED:
        raise APIError(
            "Removed listings cannot be edited. Contact an administrator.",
            status_code=403,
            code="LISTING_REMOVED",
        )

    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title or len(title) > 150:
            raise APIError("Title must be 1 to 150 characters.", status_code=422, code="VALIDATION_ERROR")
        listing.title = title

    if "description" in data:
        desc = (data.get("description") or "").strip()
        if not desc:
            raise APIError("Description cannot be empty.", status_code=422, code="VALIDATION_ERROR")
        listing.description = desc

    if "category" in data and data["category"]:
        listing.category = _parse_enum(ResourceCategory, data["category"], "category")
    if "condition" in data and data["condition"]:
        listing.condition = _parse_enum(ResourceCondition, data["condition"], "condition")
    if "preference" in data and data["preference"]:
        new_preference = _parse_enum(ExchangePreference, data["preference"], "preference")
        if new_preference != listing.preference:
            has_any_request = (
                ResourceRequest.query.filter_by(listing_id=listing.id).first() is not None
            )
            if has_any_request:
                raise APIError(
                    "Cannot change listing preference after a request has been submitted for this listing.",
                    status_code=409,
                    code="PREFERENCE_LOCKED",
                )
            listing.preference = new_preference
    if "pickup_location" in data:
        listing.pickup_location = (data.get("pickup_location") or "").strip()[:150] or None

    if "status" in data and data["status"]:
        new_status = _parse_enum(ResourceStatus, data["status"], "status")
        if new_status == ResourceStatus.REMOVED:
            raise APIError("Use delete or admin moderation to remove listings.", status_code=403, code="FORBIDDEN")
        if new_status != listing.status:
            if new_status == ResourceStatus.LENT_OUT:
                raise APIError(
                    "LENT_OUT status is managed automatically by the request approval and return workflow.",
                    status_code=400,
                    code="INVALID_STATE",
                )
            has_approved_request = (
                ResourceRequest.query.filter_by(
                    listing_id=listing.id, status=ResourceRequestStatus.APPROVED
                ).first()
                is not None
            )
            if has_approved_request:
                raise APIError(
                    "Cannot change listing status while an approved request is active.",
                    status_code=409,
                    code="LISTING_IN_USE",
                )
            if (
                new_status == ResourceStatus.AVAILABLE
                and listing.preference in (ExchangePreference.EXCHANGE, ExchangePreference.GIVE_AWAY)
            ):
                has_completed_transfer = (
                    ResourceRequest.query.filter_by(
                        listing_id=listing.id, status=ResourceRequestStatus.COMPLETED
                    ).first()
                    is not None
                )
                if has_completed_transfer:
                    raise APIError(
                        "Completed EXCHANGE or GIVE_AWAY listings cannot be re-listed as AVAILABLE.",
                        status_code=409,
                        code="LISTING_COMPLETED",
                    )
            listing.status = new_status

    old_img = None
    new_img = None
    if image_file and image_file.filename:
        old_img = listing.image_filename
        new_img = save_uploaded_image(image_file, "resources")
        listing.image_filename = new_img

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        if new_img:
            delete_uploaded_file("resources", new_img)
        raise

    if old_img:
        delete_uploaded_file("resources", old_img)
    return listing


def delete_listing(listing_id: int, actor: User) -> None:
    """Delete a resource listing (owner or administrator) only if no history exists."""
    listing = ResourceListing.query.filter_by(id=listing_id).with_for_update().first()
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "You do not have permission to delete this listing.",
            status_code=403,
            code="FORBIDDEN",
        )

    request_ids = [
        rid
        for (rid,) in db.session.query(ResourceRequest.id)
        .filter(ResourceRequest.listing_id == listing.id)
        .all()
    ]
    requests_count = len(request_ids)
    reports_count = ResourceReport.query.filter(
        ResourceReport.listing_id == listing.id
    ).count()
    contribution_count = (
        ContributionEvent.query.filter(
            ContributionEvent.source_entity_type == "resource_request",
            ContributionEvent.source_entity_id.in_(request_ids),
        ).count()
        if request_ids
        else 0
    )

    blockers: list[str] = []
    details: dict[str, int] = {}
    if requests_count:
        blockers.append(f"{requests_count} resource request(s)")
        details["requests"] = requests_count
    if listing.status == ResourceStatus.LENT_OUT:
        blockers.append("an active loan (LENT_OUT)")
        details["active_loan"] = 1
    if reports_count:
        blockers.append(f"{reports_count} moderation report(s)")
        details["reports"] = reports_count
    if contribution_count:
        blockers.append(f"{contribution_count} historical contribution event(s)")
        details["contribution_events"] = contribution_count

    if blockers:
        raise APIError(
            "Cannot permanently delete this listing because it has: "
            + ", ".join(blockers)
            + ". Use soft-removal (status REMOVED via moderation) instead.",
            status_code=409,
            code="LISTING_IN_USE",
            details=details,
        )

    old_img = listing.image_filename
    record_audit_log(
        action="RESOURCE_LISTING_DELETED",
        actor_user_id=actor.id,
        entity_type="resource_listing",
        entity_id=listing.id,
    )
    db.session.delete(listing)
    db.session.commit()
    delete_uploaded_file("resources", old_img)


def create_resource_request(
    listing_id: int,
    requester: User,
    message: str,
    proposed_return_date_raw: str | None = None,
) -> ResourceRequest:
    """Submit a borrow/exchange request for an available listing."""
    listing = ResourceListing.query.filter_by(id=listing_id).with_for_update().first()
    if listing is None or listing.status == ResourceStatus.REMOVED:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id == requester.id:
        raise APIError(
            "You cannot request your own resource listing.",
            status_code=400,
            code="SELF_REQUEST_NOT_ALLOWED",
        )

    if listing.status != ResourceStatus.AVAILABLE:
        raise APIError(
            f"Resource is currently {listing.status.value} and cannot be requested.",
            status_code=400,
            code="RESOURCE_NOT_AVAILABLE",
        )

    cleaned_msg = (message or "").strip()
    if not cleaned_msg:
        raise APIError("A request message is required.", status_code=400, code="VALIDATION_ERROR")

    existing_active = ResourceRequest.query.filter(
        ResourceRequest.listing_id == listing.id,
        ResourceRequest.requester_id == requester.id,
        ResourceRequest.status.in_(
            [ResourceRequestStatus.PENDING, ResourceRequestStatus.APPROVED]
        ),
    ).first()
    if existing_active is not None:
        raise APIError(
            "You already have an active request for this resource.",
            status_code=409,
            code="DUPLICATE_REQUEST",
        )

    parsed_date = None
    if proposed_return_date_raw:
        try:
            parsed_date = date.fromisoformat(proposed_return_date_raw.strip())
        except ValueError as exc:
            raise APIError(
                "proposed_return_date must be in YYYY-MM-DD format.",
                status_code=422,
                code="VALIDATION_ERROR",
            ) from exc

    req = ResourceRequest(
        listing_id=listing.id,
        requester_id=requester.id,
        message=cleaned_msg,
        proposed_return_date=parsed_date,
        status=ResourceRequestStatus.PENDING,
    )
    db.session.add(req)
    if listing.owner_id != requester.id:
        create_notifications_for_users(
            [listing.owner_id],
            category="RESOURCE_EXCHANGE",
            title=f"New Resource Request: {listing.title}",
            message=f"You received a {listing.preference.value.replace('_', ' ').lower()} request.",
            link_path="/resources",
        )
    db.session.commit()
    return req


def decide_resource_request(
    request_id: int, owner: User, action: str, response_note: str = ""
) -> ResourceRequest:
    """Owner approves or rejects a pending resource request inside a transaction."""
    # Match mark_request_returned / confirm_request_completion lock order: req -> listing.
    req = ResourceRequest.query.filter_by(id=request_id).with_for_update().first()
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    listing = (
        ResourceListing.query.filter_by(id=req.listing_id).with_for_update().first()
    )
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")
    if listing.owner_id != owner.id:
        raise APIError(
            "Only the resource owner can approve or reject requests.",
            status_code=403,
            code="FORBIDDEN",
        )

    if req.status != ResourceRequestStatus.PENDING:
        raise APIError(
            "Only PENDING requests can be approved or rejected.",
            status_code=400,
            code="INVALID_STATE",
        )

    normalized = (action or "").strip().upper()
    if normalized not in ("APPROVE", "REJECT"):
        raise APIError("Action must be APPROVE or REJECT.", status_code=400, code="VALIDATION_ERROR")

    now = utcnow()
    note = (response_note or "").strip()[:500] or None

    if normalized == "REJECT":
        req.status = ResourceRequestStatus.REJECTED
        req.owner_response_note = note
        req.decided_at = now
        if req.requester_id != owner.id:
            create_notifications_for_users(
                [req.requester_id],
                category="RESOURCE_EXCHANGE",
                title=f"Request Rejected: {listing.title}",
                message=(note or "Your resource request was declined by the owner.")[:240],
                link_path="/resources",
            )
        db.session.commit()
        return req

    if listing.status != ResourceStatus.AVAILABLE:
        raise APIError(
            "This resource is no longer AVAILABLE for approval.",
            status_code=409,
            code="RESOURCE_NOT_AVAILABLE",
        )

    req.status = ResourceRequestStatus.APPROVED
    req.owner_response_note = note
    req.decided_at = now
    listing.status = (
        ResourceStatus.LENT_OUT
        if listing.preference == ExchangePreference.LEND
        else ResourceStatus.UNAVAILABLE
    )

    # Decline competing pending requests so the item is not double-allocated.
    competing = ResourceRequest.query.filter(
        ResourceRequest.listing_id == listing.id,
        ResourceRequest.id != req.id,
        ResourceRequest.status == ResourceRequestStatus.PENDING,
    ).all()
    for other in competing:
        other.status = ResourceRequestStatus.REJECTED
        other.owner_response_note = "Resource was allocated to another requester."
        other.decided_at = now

    if req.requester_id != owner.id:
        create_notifications_for_users(
            [req.requester_id],
            category="RESOURCE_EXCHANGE",
            title=f"Request Approved: {listing.title}",
            message=(note or "Your resource request was approved by the owner.")[:240],
            link_path="/resources",
        )
    competing_ids = [o.requester_id for o in competing if o.requester_id != owner.id]
    if competing_ids:
        create_notifications_for_users(
            competing_ids,
            category="RESOURCE_EXCHANGE",
            title=f"Request Declined: {listing.title}",
            message="This resource was allocated to another requester.",
            link_path="/resources",
        )

    db.session.commit()
    return req


def mark_request_returned(request_id: int, owner: User) -> ResourceRequest:
    """Owner confirms return of an approved LEND request and triggers reputation logic."""
    req = ResourceRequest.query.filter_by(id=request_id).with_for_update().first()
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    listing = (
        ResourceListing.query.filter_by(id=req.listing_id).with_for_update().first()
    )
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id != owner.id:
        raise APIError(
            "Only the resource owner can mark a resource as returned.",
            status_code=403,
            code="FORBIDDEN",
        )

    if listing.preference != ExchangePreference.LEND:
        raise APIError(
            "Only LEND requests can be marked returned. Use completion confirmation for EXCHANGE or GIVE_AWAY.",
            status_code=400,
            code="INVALID_STATE",
        )

    if req.status != ResourceRequestStatus.APPROVED:
        raise APIError(
            "Only APPROVED requests can be marked as returned.",
            status_code=400,
            code="INVALID_STATE",
        )

    now = utcnow()
    listing_removed = listing.status == ResourceStatus.REMOVED
    req.status = ResourceRequestStatus.RETURNED
    req.owner_confirmed_at = now
    req.returned_at = now
    req.completed_at = now
    if not listing_removed:
        listing.status = ResourceStatus.AVAILABLE

    reputation_result = record_resource_exchange_awards(
        request_id=req.id,
        owner=listing.owner,
        requester=req.requester,
        preference=listing.preference.value,
        listing_title=listing.title,
        listing_removed=listing_removed,
        actor_user_id=owner.id,
    )
    record_audit_log(
        action="RESOURCE_REQUEST_RETURNED",
        actor_user_id=owner.id,
        entity_type="resource_request",
        entity_id=req.id,
        details={
            "listing_id": listing.id,
            "listing_removed": listing_removed,
            "reputation_awarded": reputation_result["awarded"],
            "reputation_skipped_reason": reputation_result["skipped_reason"],
        },
    )
    if req.requester_id != owner.id:
        create_notifications_for_users(
            [req.requester_id],
            category="RESOURCE_EXCHANGE",
            title=f"Return Confirmed: {listing.title}",
            message="The owner has confirmed the return of this item.",
            link_path="/resources",
        )
    db.session.commit()
    req._reputation_result = reputation_result
    return req


def confirm_request_completion(request_id: int, actor: User) -> dict:
    """Confirm completion for approved EXCHANGE (dual) or GIVE_AWAY (recipient-only) requests."""
    req = ResourceRequest.query.filter_by(id=request_id).with_for_update().first()
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    listing = (
        ResourceListing.query.filter_by(id=req.listing_id).with_for_update().first()
    )
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.preference == ExchangePreference.LEND:
        raise APIError(
            "Use mark-returned confirmation for LEND requests.",
            status_code=400,
            code="INVALID_STATE",
        )

    if req.status != ResourceRequestStatus.APPROVED:
        raise APIError(
            "Only APPROVED requests can be confirmed for completion.",
            status_code=400,
            code="INVALID_STATE",
        )

    now = utcnow()
    listing_removed = listing.status == ResourceStatus.REMOVED
    is_owner = listing.owner_id == actor.id
    is_requester = req.requester_id == actor.id

    if listing.preference == ExchangePreference.GIVE_AWAY:
        if not is_requester:
            raise APIError(
                "Only the recipient can confirm receipt of a GIVE_AWAY resource.",
                status_code=403,
                code="FORBIDDEN",
            )
        req.requester_confirmed_at = now
        req.completed_at = now
        req.status = ResourceRequestStatus.COMPLETED
        completed = True
        side = "requester"
    else:
        # EXCHANGE requires dual confirmation from both participants.
        if not is_owner and not is_requester:
            raise APIError(
                "Only transaction participants can confirm an EXCHANGE.",
                status_code=403,
                code="FORBIDDEN",
            )
        if is_owner:
            if req.owner_confirmed_at is not None:
                raise APIError(
                    "You have already confirmed this exchange.",
                    status_code=409,
                    code="ALREADY_CONFIRMED",
                )
            req.owner_confirmed_at = now
            side = "owner"
        else:
            if req.requester_confirmed_at is not None:
                raise APIError(
                    "You have already confirmed this exchange.",
                    status_code=409,
                    code="ALREADY_CONFIRMED",
                )
            req.requester_confirmed_at = now
            side = "requester"
        completed = req.owner_confirmed_at is not None and req.requester_confirmed_at is not None
        if completed:
            req.completed_at = now
            req.status = ResourceRequestStatus.COMPLETED

    if not completed:
        record_audit_log(
            action="RESOURCE_REQUEST_CONFIRMED",
            actor_user_id=actor.id,
            entity_type="resource_request",
            entity_id=req.id,
            details={
                "listing_id": listing.id,
                "preference": listing.preference.value,
                "side": side,
                "completed": False,
            },
        )
        counterparty_id = req.requester_id if is_owner else listing.owner_id
        if counterparty_id != actor.id:
            create_notifications_for_users(
                [counterparty_id],
                category="RESOURCE_EXCHANGE",
                title=f"Confirmation Needed: {listing.title}",
                message="The other participant confirmed the exchange. Please confirm to complete it.",
                link_path="/resources",
            )
        db.session.commit()
        return {
            "request": req,
            "completed": False,
            "reputation": {
                "awarded": False,
                "skipped_reason": "AWAITING_COUNTERPARTY_CONFIRMATION",
                "explanation": "Confirmation recorded. Waiting for the other participant to confirm.",
                "events": [],
            },
        }

    # Completed EXCHANGE or GIVE_AWAY keeps listing UNAVAILABLE (or REMOVED); never re-listed.
    reputation_result = record_resource_exchange_awards(
        request_id=req.id,
        owner=listing.owner,
        requester=req.requester,
        preference=listing.preference.value,
        listing_title=listing.title,
        listing_removed=listing_removed,
        actor_user_id=actor.id,
    )
    record_audit_log(
        action="RESOURCE_REQUEST_COMPLETED",
        actor_user_id=actor.id,
        entity_type="resource_request",
        entity_id=req.id,
        details={
            "listing_id": listing.id,
            "preference": listing.preference.value,
            "side": side,
            "listing_removed": listing_removed,
            "reputation_awarded": reputation_result["awarded"],
            "reputation_skipped_reason": reputation_result["skipped_reason"],
        },
    )
    counterparty_id = req.requester_id if is_owner else listing.owner_id
    if counterparty_id != actor.id:
        done_msg = (
            "The recipient confirmed receipt of your giveaway item."
            if listing.preference == ExchangePreference.GIVE_AWAY
            else "Both participants have confirmed the exchange. It is now completed."
        )
        create_notifications_for_users(
            [counterparty_id],
            category="RESOURCE_EXCHANGE",
            title=f"Completed: {listing.title}",
            message=done_msg,
            link_path="/resources",
        )
    db.session.commit()
    return {
        "request": req,
        "completed": True,
        "reputation": reputation_result,
    }


def cancel_resource_request(request_id: int, requester: User) -> ResourceRequest:
    """Allow the requester to cancel their own pending request."""
    req = db.session.get(ResourceRequest, request_id)
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    if req.requester_id != requester.id:
        raise APIError("You can only cancel your own requests.", status_code=403, code="FORBIDDEN")

    if req.status != ResourceRequestStatus.PENDING:
        raise APIError("Only PENDING requests can be cancelled.", status_code=400, code="INVALID_STATE")

    req.status = ResourceRequestStatus.CANCELLED
    if req.listing and req.listing.owner_id != requester.id:
        create_notifications_for_users(
            [req.listing.owner_id],
            category="RESOURCE_EXCHANGE",
            title=f"Request Cancelled: {req.listing.title}",
            message="A requester cancelled their pending request for your listing.",
            link_path="/resources",
        )
    db.session.commit()
    return req


def report_listing(listing_id: int, reporter: User, reason: str) -> ResourceReport:
    """Flag an inappropriate listing for administrator review."""
    listing = ResourceListing.query.filter_by(id=listing_id).with_for_update().first()
    if listing is None or listing.status == ResourceStatus.REMOVED:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id == reporter.id:
        raise APIError("You cannot report your own listing.", status_code=400, code="VALIDATION_ERROR")

    cleaned = (reason or "").strip()
    if not cleaned:
        raise APIError("A reason is required when reporting a listing.", status_code=400, code="VALIDATION_ERROR")

    existing = ResourceReport.query.filter_by(
        listing_id=listing.id, reporter_id=reporter.id, status=ReportStatus.OPEN
    ).first()
    if existing is not None:
        raise APIError(
            "You already have an open report for this listing.",
            status_code=409,
            code="DUPLICATE_REPORT",
        )

    report = ResourceReport(
        listing_id=listing.id,
        reporter_id=reporter.id,
        reason=cleaned[:500],
        status=ReportStatus.OPEN,
    )
    db.session.add(report)
    admin_ids = [
        u.id
        for u in User.query.filter_by(role=SystemRole.ADMINISTRATOR, is_active=True).all()
        if u.id != reporter.id
    ]
    if admin_ids:
        create_notifications_for_users(
            admin_ids,
            category="RESOURCE_EXCHANGE",
            title=f"Resource Reported: {listing.title}",
            message="A resource listing has been reported for administrator review.",
            link_path="/resources",
        )
    db.session.commit()
    return report


def moderate_listing(
    listing_id: int, admin: User, status_raw: str, moderation_note: str = ""
) -> ResourceListing:
    """Administrator moderation to remove or restore a resource listing."""
    listing = db.session.get(ResourceListing, listing_id)
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    old_status = listing.status
    new_status = _parse_enum(ResourceStatus, status_raw, "status")
    listing.status = new_status
    listing.moderation_note = (moderation_note or "").strip()[:500] or None

    record_audit_log(
        action="RESOURCE_LISTING_MODERATED",
        actor_user_id=admin.id,
        entity_type="resource_listing",
        entity_id=listing.id,
        details={"status": new_status.value, "note": listing.moderation_note},
    )
    if old_status != new_status and listing.owner_id != admin.id:
        create_notifications_for_users(
            [listing.owner_id],
            category="RESOURCE_EXCHANGE",
            title=f"Listing {new_status.value.title()}: {listing.title}",
            message=(listing.moderation_note or f"Listing status updated to {new_status.value}.")[:240],
            link_path="/resources",
        )
    db.session.commit()
    return listing


def resolve_report(
    report_id: int, admin: User, status_raw: str, resolution_note: str = "", remove_listing: bool = False
) -> ResourceReport:
    """Administrator resolves or dismisses a resource report (and optionally removes listing)."""
    report = db.session.get(ResourceReport, report_id)
    if report is None:
        raise APIError("Report not found.", status_code=404, code="NOT_FOUND")

    old_report_status = report.status
    old_listing_status = report.listing.status if report.listing else None
    new_status = _parse_enum(ReportStatus, status_raw, "status")
    report.status = new_status
    report.reviewed_by_id = admin.id
    report.resolution_note = (resolution_note or "").strip()[:500] or None

    if remove_listing and report.listing:
        report.listing.status = ResourceStatus.REMOVED
        report.listing.moderation_note = report.resolution_note or "Removed due to policy violation."

    record_audit_log(
        action="RESOURCE_REPORT_REVIEWED",
        actor_user_id=admin.id,
        entity_type="resource_report",
        entity_id=report.id,
        details={"status": new_status.value, "removed_listing": remove_listing},
    )
    listing_title = report.listing.title if report.listing else "Resource Listing"
    if old_report_status != new_status and report.reporter_id != admin.id:
        create_notifications_for_users(
            [report.reporter_id],
            category="RESOURCE_EXCHANGE",
            title=f"Report {new_status.value.title()}: {listing_title}",
            message=(report.resolution_note or f"Your report was marked {new_status.value}.")[:240],
            link_path="/resources",
        )
    if (
        remove_listing
        and report.listing is not None
        and old_listing_status != ResourceStatus.REMOVED
        and report.listing.owner_id != admin.id
        and report.listing.owner_id != report.reporter_id
    ):
        create_notifications_for_users(
            [report.listing.owner_id],
            category="RESOURCE_EXCHANGE",
            title=f"Listing Removed: {listing_title}",
            message=(report.listing.moderation_note or "Removed by administrator moderation.")[:240],
            link_path="/resources",
        )
    db.session.commit()
    return report
