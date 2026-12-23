"""Comprehensive Phase 14 Step 3 tests for reputation seeding, engine, and module hooks."""

from datetime import date, timedelta
from io import BytesIO

import pytest

from app.data.reputation_seed import (
    DEFAULT_BADGES,
    DEFAULT_REPUTATION_RULES,
    seed_reputation_defaults,
)
from app.extensions import db
from app.models import (
    AcademicResource,
    AcademicResourceStatus,
    AcademicResourceType,
    AuditLog,
    Badge,
    BadgeHistoryAction,
    ContributionEvent,
    ContributionStatus,
    Department,
    ExchangePreference,
    FacultyDesignation,
    FacultyProfile,
    LostFoundCategory,
    LostFoundClaim,
    LostFoundItem,
    LostFoundItemStatus,
    LostFoundType,
    Notification,
    ReputationRule,
    ResourceCategory,
    ResourceCondition,
    ResourceListing,
    ResourceRequest,
    ResourceRequestStatus,
    ResourceStatus,
    StudentProfile,
    SystemRole,
    User,
    UserBadge,
    UserBadgeHistory,
    UserProfile,
)
from app.models.base import utcnow
from app.services.academic_resource_service import (
    remove_academic_resource,
    update_academic_resource,
    verify_academic_resource,
)
from app.services.lost_found_service import resolve_claim
from app.services.reputation_service import (
    award_automated_contribution,
    get_student_reputation_summary,
    grant_manual_award,
    recalculate_user_badges,
    reinstate_contribution_event,
    revoke_contribution_event,
)
from app.services.resource_service import (
    confirm_request_completion,
    mark_request_returned,
)
from app.utils.errors import APIError


def _create_dept(code: str = "CS") -> Department:
    dept = Department.query.filter_by(code=code).first()
    if dept is None:
        dept = Department(code=code, name=f"{code} Department")
        db.session.add(dept)
        db.session.flush()
    return dept


def _create_user(
    email: str,
    name: str,
    role: SystemRole = SystemRole.STUDENT,
    *,
    is_active: bool = True,
    designation: FacultyDesignation = FacultyDesignation.LECTURER,
    dept: Department | None = None,
    ident: str | None = None,
) -> User:
    user = User(
        email=email,
        password_hash="not-used-in-service-test",
        role=role,
        must_change_password=False,
        is_active=is_active,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserProfile(user_id=user.id, full_name=name))
    if role == SystemRole.STUDENT:
        d = dept or _create_dept()
        db.session.add(
            StudentProfile(
                user_id=user.id,
                student_id=ident or f"STU-{user.id}",
                department_id=d.id,
                semester=4,
                admission_year=2024,
            )
        )
    elif role == SystemRole.FACULTY:
        d = dept or _create_dept()
        db.session.add(
            FacultyProfile(
                user_id=user.id,
                faculty_id=ident or f"FAC-{user.id}",
                department_id=d.id,
                designation=designation,
            )
        )
    db.session.flush()
    return user


def _make_approved_request(
    owner: User,
    requester: User,
    preference: ExchangePreference,
    title: str = "Campus Item",
    *,
    listing_removed: bool = False,
) -> tuple[ResourceListing, ResourceRequest]:
    listing_status = (
        ResourceStatus.REMOVED
        if listing_removed
        else (
            ResourceStatus.LENT_OUT
            if preference == ExchangePreference.LEND
            else ResourceStatus.UNAVAILABLE
        )
    )
    listing = ResourceListing(
        owner_id=owner.id,
        title=title,
        description="Test description",
        category=ResourceCategory.BOOKS,
        condition=ResourceCondition.GOOD,
        preference=preference,
        status=listing_status,
    )
    db.session.add(listing)
    db.session.flush()
    req = ResourceRequest(
        listing_id=listing.id,
        requester_id=requester.id,
        message="Please share",
        status=ResourceRequestStatus.APPROVED,
        decided_at=utcnow(),
    )
    db.session.add(req)
    db.session.flush()
    return listing, req


def _make_lf_claim(
    reporter: User,
    claimant: User,
    report_type: LostFoundType,
    item_name: str = "Calculator",
    *,
    claim_status=None,
    item_status: LostFoundItemStatus = LostFoundItemStatus.CLAIM_PENDING,
    is_suspicious: bool = False,
) -> tuple[LostFoundItem, LostFoundClaim]:
    from app.models import ClaimStatus

    item = LostFoundItem(
        reporter_id=reporter.id,
        report_type=report_type,
        item_name=item_name,
        description="Item desc",
        category=LostFoundCategory.ELECTRONICS,
        incident_date=date.today(),
        location_hint="Block A",
        status=item_status,
    )
    db.session.add(item)
    db.session.flush()
    claim = LostFoundClaim(
        item_id=item.id,
        claimant_id=claimant.id,
        verification_answer="Serial matches",
        status=claim_status or ClaimStatus.VERIFIED,
        is_suspicious=is_suspicious,
    )
    db.session.add(claim)
    db.session.flush()
    return item, claim


def _make_academic_resource(uploader: User, title: str = "OS Notes") -> AcademicResource:
    dept = _create_dept()
    res = AcademicResource(
        uploader_id=uploader.id,
        department_id=dept.id,
        semester=4,
        subject_code="CS401",
        subject_name="Operating Systems",
        title=title,
        description="Unit 1 notes",
        resource_type=AcademicResourceType.NOTES,
        file_filename=f"test_{title.replace(' ', '_')}_{utcnow().timestamp()}.pdf",
        original_filename="notes.pdf",
        file_extension=".pdf",
        file_size_bytes=1024,
        mime_type="application/pdf",
        status=AcademicResourceStatus.ACTIVE,
        is_verified=False,
    )
    db.session.add(res)
    db.session.flush()
    return res


def test_idempotent_seed_preserves_admin_edits_and_no_backfill(app):
    with app.app_context():
        s1 = _create_user("seed1@campus.edu", "S1")
        s2 = _create_user("seed2@campus.edu", "S2")
        # Pre-existing completed rows must NOT be backfilled by seeding
        listing = ResourceListing(
            owner_id=s1.id,
            title="Old Book",
            description="Old",
            category=ResourceCategory.BOOKS,
            condition=ResourceCondition.GOOD,
            preference=ExchangePreference.LEND,
            status=ResourceStatus.AVAILABLE,
        )
        db.session.add(listing)
        db.session.flush()
        db.session.add(
            ResourceRequest(
                listing_id=listing.id,
                requester_id=s2.id,
                message="Old loan",
                status=ResourceRequestStatus.RETURNED,
                returned_at=utcnow(),
            )
        )
        db.session.commit()

        first = seed_reputation_defaults(commit=True)
        assert first == {
            "rules_created": len(DEFAULT_REPUTATION_RULES) == 7 and 7,
            "rules_skipped": 0,
            "badges_created": len(DEFAULT_BADGES) == 9 and 9,
            "badges_skipped": 0,
        }
        assert ContributionEvent.query.count() == 0

        # Admin modifies a rule description & badge description; rerun must NOT overwrite
        rule = ReputationRule.query.filter_by(code="RESOURCE_LEND_OWNER").first()
        rule.description = "Custom admin wording"
        rule.points = 12
        badge = Badge.query.filter_by(code="GETTING_STARTED").first()
        badge.description = "Custom badge wording"
        db.session.commit()

        second = seed_reputation_defaults(commit=True)
        assert second == {
            "rules_created": 0,
            "rules_skipped": 7,
            "badges_created": 0,
            "badges_skipped": 9,
        }
        assert ReputationRule.query.filter_by(code="RESOURCE_LEND_OWNER").first().points == 12
        assert (
            ReputationRule.query.filter_by(code="RESOURCE_LEND_OWNER").first().description
            == "Custom admin wording"
        )
        assert Badge.query.filter_by(code="GETTING_STARTED").first().description == "Custom badge wording"


def test_resource_exchange_lend_exchange_giveaway_and_removed_listing(app):
    with app.app_context():
        seed_reputation_defaults(commit=True)
        s1 = _create_user("re1@campus.edu", "S1")
        s2 = _create_user("re2@campus.edu", "S2")
        s3 = _create_user("re3@campus.edu", "S3")
        s4 = _create_user("re4@campus.edu", "S4")
        fac = _create_user("fac@campus.edu", "Prof", role=SystemRole.FACULTY)
        outsider = _create_user("out@campus.edu", "Out")
        db.session.commit()

        # --- LEND (student owner + student borrower) ---
        lend_listing, lend_req = _make_approved_request(s1, s2, ExchangePreference.LEND, "Arduino")
        db.session.commit()

        # Wrong caller and wrong endpoint rejected
        with pytest.raises(APIError) as exc:
            mark_request_returned(lend_req.id, s2)
        assert exc.value.status_code == 403
        with pytest.raises(APIError) as exc:
            confirm_request_completion(lend_req.id, s1)
        assert exc.value.code == "INVALID_STATE"

        returned = mark_request_returned(lend_req.id, s1)
        assert returned.status == ResourceRequestStatus.RETURNED
        assert returned.completed_at is not None
        assert returned.owner_confirmed_at is not None
        assert db.session.get(ResourceListing, lend_listing.id).status == ResourceStatus.AVAILABLE
        assert returned._reputation_result["awarded"] is True

        # Duplicate return rejected
        with pytest.raises(APIError) as exc:
            mark_request_returned(lend_req.id, s1)
        assert exc.value.code == "INVALID_STATE"

        s1_pts = get_student_reputation_summary(s1)["total_points"]
        s2_pts = get_student_reputation_summary(s2)["total_points"]
        assert s1_pts == 10
        assert s2_pts == 5

        # --- EXCHANGE (dual confirmation required; listing stays UNAVAILABLE) ---
        ex_listing, ex_req = _make_approved_request(s1, s3, ExchangePreference.EXCHANGE, "Book Swap")
        db.session.commit()

        with pytest.raises(APIError) as exc:
            mark_request_returned(ex_req.id, s1)
        assert exc.value.code == "INVALID_STATE"
        with pytest.raises(APIError) as exc:
            confirm_request_completion(ex_req.id, outsider)
        assert exc.value.status_code == 403

        step1 = confirm_request_completion(ex_req.id, s1)
        assert step1["completed"] is False
        assert ex_req.status == ResourceRequestStatus.APPROVED
        assert get_student_reputation_summary(s3)["total_points"] == 0

        # Repeat same-side confirmation rejected
        with pytest.raises(APIError) as exc:
            confirm_request_completion(ex_req.id, s1)
        assert exc.value.code == "ALREADY_CONFIRMED"

        step2 = confirm_request_completion(ex_req.id, s3)
        assert step2["completed"] is True
        assert ex_req.status == ResourceRequestStatus.COMPLETED
        assert db.session.get(ResourceListing, ex_listing.id).status == ResourceStatus.UNAVAILABLE
        assert get_student_reputation_summary(s1)["total_points"] == 20
        assert get_student_reputation_summary(s3)["total_points"] == 10

        # --- GIVE_AWAY (recipient-only confirmation; giver +10, recipient 0) ---
        ga_listing, ga_req = _make_approved_request(s3, s4, ExchangePreference.GIVE_AWAY, "Drafting Kit")
        db.session.commit()

        with pytest.raises(APIError) as exc:
            confirm_request_completion(ga_req.id, s3)  # giver cannot confirm
        assert exc.value.status_code == 403
        with pytest.raises(APIError) as exc:
            confirm_request_completion(ga_req.id, outsider)
        assert exc.value.status_code == 403

        ga_res = confirm_request_completion(ga_req.id, s4)
        assert ga_res["completed"] is True
        assert ga_req.status == ResourceRequestStatus.COMPLETED
        assert db.session.get(ResourceListing, ga_listing.id).status == ResourceStatus.UNAVAILABLE
        assert get_student_reputation_summary(s3)["total_points"] == 20
        assert get_student_reputation_summary(s4)["total_points"] == 0

        # --- Non-student participant gets 0, student still earns ---
        _, fac_req = _make_approved_request(s4, fac, ExchangePreference.LEND, "Sensor")
        db.session.commit()
        mark_request_returned(fac_req.id, s4)
        assert get_student_reputation_summary(s4)["total_points"] == 10
        assert ContributionEvent.query.filter_by(user_id=fac.id).count() == 0

        # --- REMOVED listing completes, awards 0, logs audit, NO REPUTATION notification ---
        s5 = _create_user("re5@campus.edu", "S5")
        rem_listing, rem_req = _make_approved_request(
            s5, s4, ExchangePreference.GIVE_AWAY, "Removed Item", listing_removed=True
        )
        db.session.commit()
        notif_before = Notification.query.filter_by(category="REPUTATION").count()
        rem_res = confirm_request_completion(rem_req.id, s4)
        assert rem_res["completed"] is True
        assert rem_res["reputation"]["awarded"] is False
        assert rem_res["reputation"]["skipped_reason"] == "LISTING_REMOVED"
        assert db.session.get(ResourceListing, rem_listing.id).status == ResourceStatus.REMOVED
        assert Notification.query.filter_by(category="REPUTATION").count() == notif_before
        assert AuditLog.query.filter_by(action="REPUTATION_SKIPPED_REMOVED_LISTING").count() == 1


def test_symmetric_cooldown_revocation_reinstatement_and_expiry(app):
    with app.app_context():
        seed_reputation_defaults(commit=True)
        admin = _create_user("cd_admin@campus.edu", "Admin", role=SystemRole.ADMINISTRATOR)
        a = _create_user("cd_a@campus.edu", "Alice")
        b = _create_user("cd_b@campus.edu", "Bob")
        db.session.commit()

        # Day 0: A -> B LEND awards both
        _, r1 = _make_approved_request(a, b, ExchangePreference.LEND, "First Loan")
        db.session.commit()
        mark_request_returned(r1.id, a)
        pair_events = ContributionEvent.query.filter_by(source_entity_id=r1.id).all()
        assert len(pair_events) == 2

        # Day 5 (reversed direction & different type): B -> A EXCHANGE blocked by cooldown
        _, r2 = _make_approved_request(b, a, ExchangePreference.EXCHANGE, "Swap During Cooldown")
        db.session.commit()
        notif_before = Notification.query.filter_by(category="REPUTATION").count()
        confirm_request_completion(r2.id, b)
        res2 = confirm_request_completion(r2.id, a)
        assert res2["completed"] is True
        assert res2["reputation"]["awarded"] is False
        assert res2["reputation"]["skipped_reason"] == "PAIR_COOLDOWN"
        assert "30-day" in res2["reputation"]["explanation"]
        # Must NOT send a REPUTATION notification for skipped cooldown points
        assert Notification.query.filter_by(category="REPUTATION").count() == notif_before
        assert AuditLog.query.filter_by(action="REPUTATION_SKIPPED_COOLDOWN").count() == 1

        # Revoke ONLY one event -> other AWARDED event still holds cooldown
        revoke_contribution_event(pair_events[0].id, admin, "First check revoke")
        _, r3 = _make_approved_request(a, b, ExchangePreference.GIVE_AWAY, "Still Cooldown")
        db.session.commit()
        assert confirm_request_completion(r3.id, b)["reputation"]["skipped_reason"] == "PAIR_COOLDOWN"

        # Revoke SECOND event -> cooldown lifted!
        revoke_contribution_event(pair_events[1].id, admin, "Second check revoke")
        _, r4 = _make_approved_request(a, b, ExchangePreference.GIVE_AWAY, "After Both Revoked")
        db.session.commit()
        res4 = confirm_request_completion(r4.id, b)
        assert res4["reputation"]["awarded"] is True

        # Revoke r4's event, then reinstate r1's event with original created_at 20 days ago -> cooldown active again
        r4_evt = res4["reputation"]["events"][0]
        revoke_contribution_event(r4_evt.id, admin, "Clear r4")
        twenty_days_ago = utcnow() - timedelta(days=20)
        pair_events[0].created_at = twenty_days_ago
        db.session.commit()
        reinstate_contribution_event(pair_events[0].id, admin, "Restored legitimate event")

        _, r5 = _make_approved_request(b, a, ExchangePreference.LEND, "Blocked By Reinstated")
        db.session.commit()
        assert mark_request_returned(r5.id, b)._reputation_result["skipped_reason"] == "PAIR_COOLDOWN"

        # Backdate reinstated event past 30 days -> cooldown expired, awards proceed
        pair_events[0].created_at = utcnow() - timedelta(days=31)
        db.session.commit()
        _, r6 = _make_approved_request(b, a, ExchangePreference.LEND, "After 31 Days")
        db.session.commit()
        assert mark_request_returned(r6.id, b)._reputation_result["awarded"] is True


def test_lost_found_verified_only_and_helper_role_selection(app):
    from app.models import ClaimStatus

    with app.app_context():
        seed_reputation_defaults(commit=True)
        finder = _create_user("lf1@campus.edu", "Finder")
        owner = _create_user("lf2@campus.edu", "Owner")
        fac = _create_user("lf_fac@campus.edu", "Faculty", role=SystemRole.FACULTY)
        db.session.commit()

        # PENDING claim cannot be resolved directly
        _, pending_claim = _make_lf_claim(finder, owner, LostFoundType.FOUND, claim_status=ClaimStatus.PENDING)
        db.session.commit()
        with pytest.raises(APIError) as exc:
            resolve_claim(pending_claim.id, finder)
        assert exc.value.code == "INVALID_STATE"

        # Suspicious/disputed/removed items cannot be resolved
        _, susp_claim = _make_lf_claim(finder, owner, LostFoundType.FOUND, is_suspicious=True)
        _, rem_claim = _make_lf_claim(
            finder, owner, LostFoundType.FOUND, item_status=LostFoundItemStatus.REMOVED
        )
        db.session.commit()
        with pytest.raises(APIError):
            resolve_claim(susp_claim.id, finder)
        with pytest.raises(APIError):
            resolve_claim(rem_claim.id, finder)

        # FOUND item: helper is reporter (+15), claimant gets 0
        _, found_claim = _make_lf_claim(finder, owner, LostFoundType.FOUND, "Wallet")
        db.session.commit()
        resolve_claim(found_claim.id, finder)
        assert get_student_reputation_summary(finder)["total_points"] == 15
        assert get_student_reputation_summary(owner)["total_points"] == 0
        assert AuditLog.query.filter_by(action="LOST_FOUND_CLAIM_RESOLVED").count() == 1

        # LOST item: helper is claimant (+15), reporter gets 0
        _, lost_claim = _make_lf_claim(owner, finder, LostFoundType.LOST, "Keys")
        db.session.commit()
        resolve_claim(lost_claim.id, owner)
        assert get_student_reputation_summary(finder)["total_points"] == 30
        assert get_student_reputation_summary(owner)["total_points"] == 0

        # Non-student helper receives 0
        _, fac_claim = _make_lf_claim(fac, owner, LostFoundType.FOUND, "ID Card")
        db.session.commit()
        resolve_claim(fac_claim.id, fac)
        assert ContributionEvent.query.filter_by(user_id=fac.id).count() == 0


def test_academic_verification_edit_reset_reverify_and_removal(app):
    with app.app_context():
        seed_reputation_defaults(commit=True)
        admin = _create_user("ac_admin@campus.edu", "Admin", role=SystemRole.ADMINISTRATOR)
        hod = _create_user(
            "ac_hod@campus.edu", "HOD", role=SystemRole.FACULTY, designation=FacultyDesignation.HOD
        )
        student = _create_user("ac_stu@campus.edu", "Student")
        db.session.commit()

        res = _make_academic_resource(student, "Algorithms Notes")
        fac_res = _make_academic_resource(hod, "HOD Slides")
        admin_res = _make_academic_resource(admin, "Admin Guide")
        db.session.commit()

        # Upload alone gives 0 points
        assert res.is_verified is False
        assert get_student_reputation_summary(student)["total_points"] == 0

        # HOD cannot verify; Admin cannot self-verify
        with pytest.raises(APIError) as exc:
            verify_academic_resource(res.id, hod, "Attempt")
        assert exc.value.status_code == 403
        with pytest.raises(APIError) as exc:
            verify_academic_resource(admin_res.id, admin, "Self")
        assert exc.value.code == "SELF_VERIFICATION_BLOCKED"

        # Faculty upload CAN be verified, awards 0 points
        fac_out = verify_academic_resource(fac_res.id, admin, "Good slides")
        assert fac_out["resource"].is_verified is True
        assert fac_out["reputation_awarded"] is False
        assert ContributionEvent.query.filter_by(user_id=hod.id).count() == 0

        # Student upload verified -> +20
        out = verify_academic_resource(res.id, admin, "Well formatted notes")
        assert out["resource"].is_verified is True
        assert out["reputation_awarded"] is True
        assert get_student_reputation_summary(student)["total_points"] == 20

        # Edit resets verification fields WITHOUT revoking +20
        updated = update_academic_resource(res.id, student, {"title": "Algorithms Notes v2"})
        assert updated.is_verified is False
        assert updated.verified_by_id is None
        assert updated.verified_at is None
        assert updated.verification_note is None
        assert get_student_reputation_summary(student)["total_points"] == 20

        # Re-verification succeeds, does NOT award another +20
        re_out = verify_academic_resource(res.id, admin, "Re-checked v2")
        assert re_out["resource"].is_verified is True
        assert re_out["reputation_awarded"] is False
        assert ContributionEvent.query.filter_by(user_id=student.id).count() == 1
        assert get_student_reputation_summary(student)["total_points"] == 20

        # Revoke award explicitly -> edit -> re-verify must NOT auto-reinstate!
        evt = ContributionEvent.query.filter_by(user_id=student.id).first()
        revoke_contribution_event(evt.id, admin, "Found copied content")
        assert get_student_reputation_summary(student)["total_points"] == 0
        update_academic_resource(res.id, student, {"description": "Rewritten originally"})
        re_out2 = verify_academic_resource(res.id, admin, "Clean now")
        assert re_out2["resource"].is_verified is True
        assert re_out2["reputation_awarded"] is False
        assert db.session.get(ContributionEvent, evt.id).status == ContributionStatus.REVOKED

        # Reinstate explicitly -> +20 restored; removing resource must NOT auto-revoke
        reinstate_contribution_event(evt.id, admin, "Originality verified")
        assert get_student_reputation_summary(student)["total_points"] == 20
        remove_academic_resource(res.id, admin, note="Archived old syllabus")
        assert db.session.get(ContributionEvent, evt.id).status == ContributionStatus.AWARDED
        assert get_student_reputation_summary(student)["total_points"] == 20


def test_manual_awards_all_nine_badges_history_and_rollback(app):
    with app.app_context():
        seed_reputation_defaults(commit=True)
        admin = _create_user("mb_admin@campus.edu", "Admin", role=SystemRole.ADMINISTRATOR)
        hod = _create_user(
            "mb_hod@campus.edu", "HOD", role=SystemRole.FACULTY, designation=FacultyDesignation.HOD
        )
        champ = _create_user("mb_champ@campus.edu", "Champ")
        borrower = _create_user("mb_bor@campus.edu", "Borrower")
        db.session.commit()

        # Non-admin blocked; non-student blocked; bad bounds / blank reason blocked
        with pytest.raises(APIError) as exc:
            grant_manual_award(admin=hod, target_user_id=champ.id, points=10, summary="s", reason="r")
        assert exc.value.status_code == 403
        with pytest.raises(APIError) as exc:
            grant_manual_award(admin=admin, target_user_id=hod.id, points=10, summary="s", reason="r")
        assert exc.value.code == "INELIGIBLE_RECIPIENT"
        with pytest.raises(APIError):
            grant_manual_award(admin=admin, target_user_id=champ.id, points=10, summary="s", reason="  ")
        with pytest.raises(APIError):
            grant_manual_award(admin=admin, target_user_id=champ.id, points=4, summary="s", reason="low")
        with pytest.raises(APIError):
            grant_manual_award(admin=admin, target_user_id=champ.id, points=51, summary="s", reason="high")

        # Manual award counts toward milestone badges, NOT All-Rounder
        m1 = grant_manual_award(
            admin=admin, target_user_id=champ.id, points=50, summary="Event lead", reason="Approved volunteering"
        )
        earned_codes = {
            ub.badge.code for ub in UserBadge.query.filter_by(user_id=champ.id, is_active=True).all()
        }
        assert earned_codes == {"GETTING_STARTED"}

        # Idempotent recalculation creates zero duplicate history rows
        hist_count = UserBadgeHistory.query.filter_by(user_id=champ.id).count()
        recalculate_user_badges(champ.id)
        db.session.commit()
        assert UserBadgeHistory.query.filter_by(user_id=champ.id).count() == hist_count

        # Revoke -> badge revoked & history appended; reinstate -> badge reinstated & history appended
        revoke_contribution_event(m1.id, admin, "Entered in error")
        assert UserBadge.query.filter_by(user_id=champ.id, is_active=True).count() == 0
        reinstate_contribution_event(m1.id, admin, "Confirmed valid")
        assert UserBadge.query.filter_by(user_id=champ.id, is_active=True).count() == 1
        actions = [
            h.action
            for h in UserBadgeHistory.query.filter_by(user_id=champ.id).order_by(UserBadgeHistory.id.asc()).all()
        ]
        assert actions == [
            BadgeHistoryAction.EARNED,
            BadgeHistoryAction.REVOKED,
            BadgeHistoryAction.REINSTATED,
        ]

        # Reach 300+ points + Lending Hand (3) + Helping Hand (3) + Knowledge Sharer (3) + All-Rounder
        for i in range(3):
            p = _create_user(f"partner_l_{i}@campus.edu", f"PartnerL{i}")
            _, req = _make_approved_request(champ, p, ExchangePreference.LEND, f"Loan {i}")
            db.session.commit()
            mark_request_returned(req.id, champ)

            _, lf_c = _make_lf_claim(champ, p, LostFoundType.FOUND, f"Found {i}")
            db.session.commit()
            resolve_claim(lf_c.id, champ)

            ar = _make_academic_resource(champ, f"Notes {i}")
            db.session.commit()
            verify_academic_resource(ar.id, admin, "Verified")

        # Grant remaining manual points to cross 300 (3*10 + 3*15 + 3*20 + 50 = 185 -> +150 via 3x50 = 335)
        for i in range(3):
            grant_manual_award(
                admin=admin, target_user_id=champ.id, points=50, summary=f"Community {i}", reason="Approved"
            )

        # Borrower earns Responsible Borrower (5 distinct lenders to respect cooldown)
        for i in range(5):
            lender = _create_user(f"lender_{i}@campus.edu", f"Lender{i}")
            _, req = _make_approved_request(lender, borrower, ExchangePreference.LEND, f"Borrow {i}")
            db.session.commit()
            mark_request_returned(req.id, lender)

        champ_badges = {
            ub.badge.code for ub in UserBadge.query.filter_by(user_id=champ.id, is_active=True).all()
        }
        assert champ_badges == {
            "GETTING_STARTED",
            "ACTIVE_CONTRIBUTOR",
            "COMMUNITY_BUILDER",
            "CAMPUS_CHAMPION",
            "LENDING_HAND",
            "HELPING_HAND",
            "KNOWLEDGE_SHARER",
            "ALL_ROUNDER",
        }
        bor_badges = {
            ub.badge.code for ub in UserBadge.query.filter_by(user_id=borrower.id, is_active=True).all()
        }
        assert "RESPONSIBLE_BORROWER" in bor_badges
        assert "GETTING_STARTED" in bor_badges

        # Duplicate automated award returns None safely via pre-check/savepoint
        acad_rule = ReputationRule.query.filter_by(code="ACADEMIC_RESOURCE_VERIFIED").first()
        dup_test_res = _make_academic_resource(borrower, "Dup Test")
        db.session.commit()
        first_evt = award_automated_contribution(
            rule_code=acad_rule.code,
            recipient=borrower,
            source_entity_type="academic_resource",
            source_entity_id=dup_test_res.id,
            summary="First",
            actor_user_id=admin.id,
        )
        second_evt = award_automated_contribution(
            rule_code=acad_rule.code,
            recipient=borrower,
            source_entity_type="academic_resource",
            source_entity_id=dup_test_res.id,
            summary="Second",
            actor_user_id=admin.id,
        )
        assert first_evt is not None
        assert second_evt is None
        db.session.rollback()
        # Rollback leaves zero persisted rows from aborted transaction
        assert (
            ContributionEvent.query.filter_by(
                source_entity_type="academic_resource", source_entity_id=dup_test_res.id
            ).count()
            == 0
        )
