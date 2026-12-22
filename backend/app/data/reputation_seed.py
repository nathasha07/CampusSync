"""Idempotent seed data and loader for Phase 14 reputation rules and badges."""

from app.extensions import db
from app.models.reputation import (
    Badge,
    BadgeCategory,
    BadgeCriteriaType,
    ReputationRule,
)

# Exactly seven approved reputation rules.
# Tuple format: (code, module, name, description, points, min_points, max_points, cooldown_days)
DEFAULT_REPUTATION_RULES: tuple[tuple, ...] = (
    (
        "RESOURCE_LEND_BORROWER",
        "RESOURCE_EXCHANGE",
        "Borrowed Resource Returned",
        "Awarded to an eligible student borrower when the owner confirms return of a LEND item.",
        5,
        None,
        None,
        30,
    ),
    (
        "RESOURCE_LEND_OWNER",
        "RESOURCE_EXCHANGE",
        "Lent Resource Returned",
        "Awarded to an eligible student owner upon confirming return of a LEND item.",
        10,
        None,
        None,
        30,
    ),
    (
        "RESOURCE_EXCHANGE_PARTICIPANT",
        "RESOURCE_EXCHANGE",
        "Completed Resource Exchange",
        "Awarded to each eligible student participant after dual confirmation of an EXCHANGE.",
        10,
        None,
        None,
        30,
    ),
    (
        "RESOURCE_GIVE_AWAY_GIVER",
        "RESOURCE_EXCHANGE",
        "Completed Resource Give-Away",
        "Awarded to an eligible student giver once the recipient confirms receipt of a GIVE_AWAY item.",
        10,
        None,
        None,
        30,
    ),
    (
        "LOST_FOUND_HELPER_RESOLVED",
        "LOST_FOUND",
        "Verified Lost & Found Resolution",
        "Awarded to the eligible student helper when a verified Lost & Found claim is resolved.",
        15,
        None,
        None,
        None,
    ),
    (
        "ACADEMIC_RESOURCE_VERIFIED",
        "ACADEMIC_RESOURCES",
        "Verified Academic Resource",
        "Awarded to an eligible student uploader when an administrator verifies an active academic resource.",
        20,
        None,
        None,
        None,
    ),
    (
        "ADMIN_MANUAL_AWARD",
        "ADMIN",
        "Administrator Manual Award",
        "Positive contribution points (+5 to +50) manually granted by an administrator with a mandatory reason.",
        0,
        5,
        50,
        None,
    ),
)

# Exactly nine approved badges.
# Tuple format: (code, name, description, icon_key, category, criteria_type, criteria_rule_code, threshold, sort_order)
DEFAULT_BADGES: tuple[tuple, ...] = (
    (
        "GETTING_STARTED",
        "Getting Started",
        "Reach 25 reputation points from verified contributions.",
        "sparkles",
        BadgeCategory.MILESTONE,
        BadgeCriteriaType.TOTAL_POINTS,
        None,
        25,
        10,
    ),
    (
        "ACTIVE_CONTRIBUTOR",
        "Active Contributor",
        "Reach 75 reputation points from verified contributions.",
        "trending-up",
        BadgeCategory.MILESTONE,
        BadgeCriteriaType.TOTAL_POINTS,
        None,
        75,
        20,
    ),
    (
        "COMMUNITY_BUILDER",
        "Community Builder",
        "Reach 150 reputation points from verified contributions.",
        "users",
        BadgeCategory.MILESTONE,
        BadgeCriteriaType.TOTAL_POINTS,
        None,
        150,
        30,
    ),
    (
        "CAMPUS_CHAMPION",
        "Campus Champion",
        "Reach 300 reputation points from verified contributions.",
        "trophy",
        BadgeCategory.MILESTONE,
        BadgeCriteriaType.TOTAL_POINTS,
        None,
        300,
        40,
    ),
    (
        "LENDING_HAND",
        "Lending Hand",
        "Complete 3 LEND transactions as the resource owner.",
        "hand-helping",
        BadgeCategory.CONTRIBUTION,
        BadgeCriteriaType.RULE_COUNT,
        "RESOURCE_LEND_OWNER",
        3,
        50,
    ),
    (
        "RESPONSIBLE_BORROWER",
        "Responsible Borrower",
        "Complete 5 LEND returns as the borrower.",
        "check-circle",
        BadgeCategory.CONTRIBUTION,
        BadgeCriteriaType.RULE_COUNT,
        "RESOURCE_LEND_BORROWER",
        5,
        60,
    ),
    (
        "HELPING_HAND",
        "Helping Hand",
        "Help complete 3 verified Lost & Found resolutions.",
        "search-check",
        BadgeCategory.CONTRIBUTION,
        BadgeCriteriaType.RULE_COUNT,
        "LOST_FOUND_HELPER_RESOLVED",
        3,
        70,
    ),
    (
        "KNOWLEDGE_SHARER",
        "Knowledge Sharer",
        "Contribute 3 administrator-verified academic resources.",
        "book-open-check",
        BadgeCategory.CONTRIBUTION,
        BadgeCriteriaType.RULE_COUNT,
        "ACADEMIC_RESOURCE_VERIFIED",
        3,
        80,
    ),
    (
        "ALL_ROUNDER",
        "All-Rounder",
        "Earn at least one qualifying contribution in Resource Exchange, Lost & Found, and Academic Resources.",
        "award",
        BadgeCategory.CONTRIBUTION,
        BadgeCriteriaType.ALL_MODULES,
        None,
        1,
        90,
    ),
)


def seed_reputation_defaults(commit: bool = True) -> dict[str, int]:
    """Idempotently insert missing default reputation rules and badges.

    Never overwrites existing records (preserving administrator edits) and never
    backfills historical contribution events.
    """
    rules_created = 0
    rules_skipped = 0
    badges_created = 0
    badges_skipped = 0

    existing_rules = {r.code for r in db.session.query(ReputationRule.code).all()}
    for code, module, name, description, points, min_pts, max_pts, cooldown_days in DEFAULT_REPUTATION_RULES:
        if code in existing_rules:
            rules_skipped += 1
            continue
        db.session.add(
            ReputationRule(
                code=code,
                module=module,
                name=name,
                description=description,
                points=points,
                min_points=min_pts,
                max_points=max_pts,
                cooldown_days=cooldown_days,
                is_active=True,
            )
        )
        existing_rules.add(code)
        rules_created += 1

    # Flush rules first so badge foreign keys (criteria_rule_code) resolve cleanly.
    db.session.flush()

    existing_badges = {b.code for b in db.session.query(Badge.code).all()}
    for (
        code,
        name,
        description,
        icon_key,
        category,
        criteria_type,
        criteria_rule_code,
        threshold,
        sort_order,
    ) in DEFAULT_BADGES:
        if code in existing_badges:
            badges_skipped += 1
            continue
        db.session.add(
            Badge(
                code=code,
                name=name,
                description=description,
                icon_key=icon_key,
                category=category,
                criteria_type=criteria_type,
                criteria_rule_code=criteria_rule_code,
                threshold=threshold,
                sort_order=sort_order,
                is_active=True,
            )
        )
        existing_badges.add(code)
        badges_created += 1

    if commit:
        db.session.commit()
    else:
        db.session.flush()

    return {
        "rules_created": rules_created,
        "rules_skipped": rules_skipped,
        "badges_created": badges_created,
        "badges_skipped": badges_skipped,
    }
