"""Focused Phase 14 Step 2 unit tests for reputation schema and server-side validation."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    AcademicResource,
    Badge,
    BadgeCategory,
    BadgeCriteriaType,
    BadgeHistoryAction,
    ContributionEvent,
    ContributionStatus,
    ReputationRule,
    SystemRole,
    User,
    UserBadge,
    UserBadgeHistory,
    UserProfile,
)
from app.models.base import utcnow
from app.services.reputation_service import (
    build_contribution_event,
    build_pair_key,
    validate_contribution_event_fields,
)
from app.utils.errors import APIError


def _make_student(email: str, name: str) -> User:
    user = User(
        email=email,
        password_hash="not-used-in-unit-test",
        role=SystemRole.STUDENT,
        must_change_password=False,
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserProfile(user_id=user.id, full_name=name))
    return user


def _make_rules() -> tuple[ReputationRule, ReputationRule, ReputationRule]:
    lend_rule = ReputationRule(
        code="RESOURCE_LEND_OWNER",
        module="RESOURCE_EXCHANGE",
        name="Lend Resource (Owner)",
        description="Owner confirmed return of a lent item.",
        points=10,
        cooldown_days=30,
        is_active=True,
    )
    acad_rule = ReputationRule(
        code="ACADEMIC_RESOURCE_VERIFIED",
        module="ACADEMIC_RESOURCES",
        name="Verified Academic Resource",
        description="Admin-verified academic upload.",
        points=20,
        is_active=True,
    )
    manual_rule = ReputationRule(
        code="ADMIN_MANUAL_AWARD",
        module="ADMIN",
        name="Manual Contribution Award",
        description="Administrator-granted positive contribution award.",
        points=0,
        min_points=5,
        max_points=50,
        is_active=True,
    )
    db.session.add_all([lend_rule, acad_rule, manual_rule])
    db.session.flush()
    return lend_rule, acad_rule, manual_rule


def test_self_pair_validation_and_pair_key(app):
    with app.app_context():
        s1 = _make_student("p1@campus.edu", "Student One")
        s2 = _make_student("p2@campus.edu", "Student Two")
        lend_rule, _, _ = _make_rules()
        db.session.commit()

        # Self-pair must be rejected by both pair-key helper and event builder
        with pytest.raises(APIError) as exc_info:
            build_pair_key(s1.id, s1.id)
        assert exc_info.value.code == "SELF_PAIR_NOT_ALLOWED"

        with pytest.raises(APIError) as exc_info:
            build_contribution_event(
                user_id=s1.id,
                rule=lend_rule,
                source_entity_type="resource_request",
                source_entity_id=101,
                counterparty_user_id=s1.id,
                summary="Self lend attempt",
            )
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "SELF_PAIR_NOT_ALLOWED"

        # Distinct pair must produce identical symmetric key regardless of argument order
        assert build_pair_key(s1.id, s2.id) == build_pair_key(s2.id, s1.id)

        event = build_contribution_event(
            user_id=s1.id,
            rule=lend_rule,
            source_entity_type="resource_request",
            source_entity_id=101,
            counterparty_user_id=s2.id,
            summary="Lent Arduino kit",
        )
        db.session.add(event)
        db.session.commit()
        assert event.points_awarded == 10
        assert event.status == ContributionStatus.AWARDED
        assert event.pair_key == f"{min(s1.id, s2.id)}:{max(s1.id, s2.id)}"


def test_contribution_validation_rejects_bad_types_and_point_overrides(app):
    with app.app_context():
        s1 = _make_student("v1@campus.edu", "Student One")
        s2 = _make_student("v2@campus.edu", "Student Two")
        lend_rule, acad_rule, manual_rule = _make_rules()
        db.session.commit()

        # Uppercase or unknown source_entity_type rejected
        for bad_type in ("RESOURCE_REQUEST", "Admin_Manual", "admin_manual ", "other", ""):
            with pytest.raises(APIError) as exc_info:
                validate_contribution_event_fields(
                    user_id=s1.id,
                    rule=lend_rule,
                    source_entity_type=bad_type,
                    source_entity_id=1,
                    counterparty_user_id=s2.id,
                )
            assert exc_info.value.code == "VALIDATION_ERROR"

        # Automated rule must reject point overrides (never trusts caller-supplied points)
        with pytest.raises(APIError):
            validate_contribution_event_fields(
                user_id=s1.id,
                rule=acad_rule,
                source_entity_type="academic_resource",
                source_entity_id=7,
                points_override=500,
            )

        # Automated rule must require source_entity_id
        with pytest.raises(APIError):
            validate_contribution_event_fields(
                user_id=s1.id,
                rule=acad_rule,
                source_entity_type="academic_resource",
                source_entity_id=None,
            )

        # Manual award enforces NULL source_entity_id and 5..50 bounds
        with pytest.raises(APIError):
            validate_contribution_event_fields(
                user_id=s1.id,
                rule=manual_rule,
                source_entity_type="admin_manual",
                source_entity_id=9,
                points_override=15,
            )
        for bad_pts in (None, 0, -5, 4, 51, True):
            with pytest.raises(APIError):
                validate_contribution_event_fields(
                    user_id=s1.id,
                    rule=manual_rule,
                    source_entity_type="admin_manual",
                    source_entity_id=None,
                    points_override=bad_pts,
                )

        # Valid academic and manual awards succeed
        acad_event = build_contribution_event(
            user_id=s1.id,
            rule=acad_rule,
            source_entity_type="academic_resource",
            source_entity_id=7,
            summary="Verified OS Notes",
        )
        m1 = build_contribution_event(
            user_id=s1.id,
            rule=manual_rule,
            source_entity_type="admin_manual",
            source_entity_id=None,
            points_override=5,
            summary="Campus cleanup volunteer",
        )
        m2 = build_contribution_event(
            user_id=s1.id,
            rule=manual_rule,
            source_entity_type="admin_manual",
            source_entity_id=None,
            points_override=50,
            summary="Orientation mentoring",
        )
        db.session.add_all([acad_event, m1, m2])
        db.session.commit()
        assert acad_event.points_awarded == 20
        assert m1.points_awarded == 5
        assert m2.points_awarded == 50


def test_db_constraints_and_append_only_badge_history(app):
    with app.app_context():
        s1 = _make_student("d1@campus.edu", "Student One")
        lend_rule, _, _ = _make_rules()
        db.session.commit()

        # Verify AcademicResource.verification_note is String(500) and FK name matches migration
        vn_col = AcademicResource.__table__.c.verification_note
        assert str(vn_col.type) == "VARCHAR(500)" and vn_col.nullable is True
        fk_names = [fk.name for fk in AcademicResource.__table__.c.verified_by_id.foreign_keys]
        assert fk_names == ["fk_academic_resources_verified_by_id_users"]

        # Duplicate automated event blocked by unique constraint
        db.session.add(
            ContributionEvent(
                user_id=s1.id,
                rule_code=lend_rule.code,
                module=lend_rule.module,
                points_awarded=10,
                source_entity_type="resource_request",
                source_entity_id=55,
                summary="First award",
            )
        )
        db.session.commit()
        with pytest.raises(IntegrityError):
            with db.session.begin_nested():
                db.session.add(
                    ContributionEvent(
                        user_id=s1.id,
                        rule_code=lend_rule.code,
                        module=lend_rule.module,
                        points_awarded=10,
                        source_entity_type="resource_request",
                        source_entity_id=55,
                        summary="Duplicate award",
                    )
                )
                db.session.flush()

        # Uppercase source_entity_type rejected at DB level
        with pytest.raises(IntegrityError):
            with db.session.begin_nested():
                db.session.add(
                    ContributionEvent(
                        user_id=s1.id,
                        rule_code=lend_rule.code,
                        module=lend_rule.module,
                        points_awarded=10,
                        source_entity_type="RESOURCE_REQUEST",
                        source_entity_id=56,
                        summary="Bad case",
                    )
                )
                db.session.flush()

        # Deleting a UserBadge preserves UserBadgeHistory rows with user_badge_id = NULL
        badge = Badge(
            code="GETTING_STARTED",
            name="Getting Started",
            description="25 points",
            icon_key="star",
            category=BadgeCategory.MILESTONE,
            criteria_type=BadgeCriteriaType.TOTAL_POINTS,
            threshold=25,
        )
        db.session.add(badge)
        db.session.flush()
        now = utcnow()
        ub = UserBadge(
            user_id=s1.id,
            badge_id=badge.id,
            is_active=True,
            first_awarded_at=now,
            last_awarded_at=now,
        )
        db.session.add(ub)
        db.session.flush()
        h1 = UserBadgeHistory(
            user_badge_id=ub.id,
            user_id=s1.id,
            badge_id=badge.id,
            action=BadgeHistoryAction.EARNED,
            reason="Reached 25 points",
        )
        db.session.add(h1)
        db.session.commit()

        db.session.delete(ub)
        db.session.commit()
        saved = db.session.get(UserBadgeHistory, h1.id)
        assert saved is not None
        assert saved.user_badge_id is None
        assert saved.user_id == s1.id
        assert saved.badge_id == badge.id
        assert saved.action == BadgeHistoryAction.EARNED
