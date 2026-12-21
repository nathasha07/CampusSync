"""Business logic for Resource Exchange listings, requests, returns, and moderation."""

from datetime import date

from sqlalchemy import func, or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.base import utcnow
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
    """Update a listing (owner only; cannot override admin-removed status)."""
    listing = db.session.get(ResourceListing, listing_id)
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
        listing.preference = _parse_enum(ExchangePreference, data["preference"], "preference")
    if "pickup_location" in data:
        listing.pickup_location = (data.get("pickup_location") or "").strip()[:150] or None

    if "status" in data and data["status"]:
        new_status = _parse_enum(ResourceStatus, data["status"], "status")
        if new_status == ResourceStatus.REMOVED:
            raise APIError("Use delete or admin moderation to remove listings.", status_code=403, code="FORBIDDEN")
        listing.status = new_status

    if image_file and image_file.filename:
        old_img = listing.image_filename
        listing.image_filename = save_uploaded_image(image_file, "resources")
        delete_uploaded_file("resources", old_img)

    db.session.commit()
    return listing


def delete_listing(listing_id: int, actor: User) -> None:
    """Delete a resource listing (owner or administrator)."""
    listing = db.session.get(ResourceListing, listing_id)
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

    if listing.owner_id != actor.id and actor.role != SystemRole.ADMINISTRATOR:
        raise APIError(
            "You do not have permission to delete this listing.",
            status_code=403,
            code="FORBIDDEN",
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
    listing = db.session.get(ResourceListing, listing_id)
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
    db.session.commit()
    return req


def decide_resource_request(
    request_id: int, owner: User, action: str, response_note: str = ""
) -> ResourceRequest:
    """Owner approves or rejects a pending resource request inside a transaction."""
    req = db.session.get(ResourceRequest, request_id)
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    listing = req.listing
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

    db.session.commit()
    return req


def mark_request_returned(request_id: int, owner: User) -> ResourceRequest:
    """Mark an approved request as returned and restore listing availability."""
    req = db.session.get(ResourceRequest, request_id)
    if req is None:
        raise APIError("Resource request not found.", status_code=404, code="NOT_FOUND")

    if req.listing.owner_id != owner.id:
        raise APIError(
            "Only the resource owner can mark a resource as returned.",
            status_code=403,
            code="FORBIDDEN",
        )

    if req.status != ResourceRequestStatus.APPROVED:
        raise APIError(
            "Only APPROVED requests can be marked as returned.",
            status_code=400,
            code="INVALID_STATE",
        )

    req.status = ResourceRequestStatus.RETURNED
    req.returned_at = utcnow()
    if req.listing.status != ResourceStatus.REMOVED:
        req.listing.status = ResourceStatus.AVAILABLE
    db.session.commit()
    return req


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
    db.session.commit()
    return req


def report_listing(listing_id: int, reporter: User, reason: str) -> ResourceReport:
    """Flag an inappropriate listing for administrator review."""
    listing = db.session.get(ResourceListing, listing_id)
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
    db.session.commit()
    return report


def moderate_listing(
    listing_id: int, admin: User, status_raw: str, moderation_note: str = ""
) -> ResourceListing:
    """Administrator moderation to remove or restore a resource listing."""
    listing = db.session.get(ResourceListing, listing_id)
    if listing is None:
        raise APIError("Resource listing not found.", status_code=404, code="NOT_FOUND")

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
    db.session.commit()
    return listing


def resolve_report(
    report_id: int, admin: User, status_raw: str, resolution_note: str = "", remove_listing: bool = False
) -> ResourceReport:
    """Administrator resolves or dismisses a resource report (and optionally removes listing)."""
    report = db.session.get(ResourceReport, report_id)
    if report is None:
        raise APIError("Report not found.", status_code=404, code="NOT_FOUND")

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
    db.session.commit()
    return report
