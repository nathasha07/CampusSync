"""Reputation and Contributions ORM models: rules, ledger, badges, and badge history."""

from enum import Enum

from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import ColumnElement

from app.extensions import db
from app.models.base import TimestampMixin, utcnow

CANONICAL_SOURCE_ENTITY_TYPES: tuple[str, ...] = (
    "resource_request",
    "lost_found_claim",
    "academic_resource",
    "admin_manual",
)

_SOURCE_ENTITY_SQL_LIST = ", ".join(f"'{t}'" for t in CANONICAL_SOURCE_ENTITY_TYPES)


class _SourceEntityTypeCheckExpr(ColumnElement):
    """Dialect-aware case-sensitive CHECK expression for contribution source types."""

    type = db.Boolean()
    inherit_cache = True


@compiles(_SourceEntityTypeCheckExpr)
def _compile_source_entity_type_default(element, compiler, **kw) -> str:
    return f"source_entity_type IN ({_SOURCE_ENTITY_SQL_LIST})"


@compiles(_SourceEntityTypeCheckExpr, "mysql")
def _compile_source_entity_type_mysql(element, compiler, **kw) -> str:
    return f"source_entity_type COLLATE utf8mb4_bin IN ({_SOURCE_ENTITY_SQL_LIST})"


class ContributionStatus(str, Enum):
    AWARDED = "AWARDED"
    REVOKED = "REVOKED"


class BadgeCategory(str, Enum):
    MILESTONE = "MILESTONE"
    CONTRIBUTION = "CONTRIBUTION"


class BadgeCriteriaType(str, Enum):
    TOTAL_POINTS = "TOTAL_POINTS"
    RULE_COUNT = "RULE_COUNT"
    ALL_MODULES = "ALL_MODULES"


class BadgeHistoryAction(str, Enum):
    EARNED = "EARNED"
    REVOKED = "REVOKED"
    REINSTATED = "REINSTATED"


class ReputationRule(TimestampMixin, db.Model):
    """Configurable, transparent point-awarding rule definition."""

    __tablename__ = "reputation_rules"
    __table_args__ = (
        db.CheckConstraint("points >= 0", name="ck_reputation_rules_points_nonneg"),
        db.CheckConstraint(
            "cooldown_days IS NULL OR cooldown_days >= 0",
            name="ck_reputation_rules_cooldown_nonneg",
        ),
        db.CheckConstraint(
            "(min_points IS NULL AND max_points IS NULL) OR "
            "(min_points IS NOT NULL AND max_points IS NOT NULL "
            "AND min_points >= 0 AND max_points >= min_points)",
            name="ck_reputation_rules_points_range",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False, index=True)
    module = db.Column(db.String(30), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    min_points = db.Column(db.Integer, nullable=True)
    max_points = db.Column(db.Integer, nullable=True)
    cooldown_days = db.Column(db.Integer, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    updated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    updated_by = db.relationship("User", foreign_keys=[updated_by_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "module": self.module,
            "name": self.name,
            "description": self.description,
            "points": self.points,
            "min_points": self.min_points,
            "max_points": self.max_points,
            "cooldown_days": self.cooldown_days,
            "is_active": self.is_active,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ContributionEvent(db.Model):
    """Auditable ledger of student reputation awards (never hard-deleted)."""

    __tablename__ = "contribution_events"
    __table_args__ = (
        db.UniqueConstraint(
            "rule_code",
            "source_entity_type",
            "source_entity_id",
            "user_id",
            name="uq_contrib_rule_source_user",
        ),
        db.CheckConstraint("points_awarded > 0", name="ck_contrib_points_positive"),
        db.CheckConstraint(
            "(source_entity_type = 'admin_manual' AND source_entity_id IS NULL) OR "
            "(source_entity_type <> 'admin_manual' AND source_entity_id IS NOT NULL)",
            name="ck_contrib_source_id_presence",
        ),
        db.CheckConstraint(
            _SourceEntityTypeCheckExpr(),
            name="ck_contrib_source_entity_type",
        ),
        db.Index(
            "ix_contrib_pair_module_status_created",
            "pair_key",
            "module",
            "status",
            "created_at",
        ),
        db.Index("ix_contrib_user_status", "user_id", "status"),
        db.Index("ix_contrib_user_module_status", "user_id", "module", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_code = db.Column(
        db.String(60),
        db.ForeignKey("reputation_rules.code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    module = db.Column(db.String(30), nullable=False, index=True)
    points_awarded = db.Column(db.Integer, nullable=False)
    source_entity_type = db.Column(db.String(50), nullable=False)
    source_entity_id = db.Column(db.Integer, nullable=True)
    counterparty_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    pair_key = db.Column(db.String(40), nullable=True, index=True)
    summary = db.Column(db.String(255), nullable=False)
    status = db.Column(
        db.Enum(ContributionStatus, native_enum=False, length=20),
        nullable=False,
        default=ContributionStatus.AWARDED,
        index=True,
    )
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    revoked_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    revocation_reason = db.Column(db.String(500), nullable=True)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    reinstated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reinstatement_reason = db.Column(db.String(500), nullable=True)
    reinstated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    user = db.relationship("User", foreign_keys=[user_id])
    rule = db.relationship("ReputationRule", foreign_keys=[rule_code])
    counterparty = db.relationship("User", foreign_keys=[counterparty_user_id])
    created_by = db.relationship("User", foreign_keys=[created_by_id])
    revoked_by = db.relationship("User", foreign_keys=[revoked_by_id])
    reinstated_by = db.relationship("User", foreign_keys=[reinstated_by_id])

    def to_dict(self, include_admin_meta: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "student_name": (
                self.user.profile.full_name if self.user and self.user.profile else None
            ),
            "rule_code": self.rule_code,
            "module": self.module,
            "points_awarded": self.points_awarded,
            "source_entity_type": self.source_entity_type,
            "source_entity_id": self.source_entity_id,
            "summary": self.summary,
            "status": self.status.value,
            "revocation_reason": self.revocation_reason,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "reinstatement_reason": self.reinstatement_reason,
            "reinstated_at": self.reinstated_at.isoformat() if self.reinstated_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_admin_meta:
            data["counterparty_user_id"] = self.counterparty_user_id
            data["pair_key"] = self.pair_key
            data["created_by_id"] = self.created_by_id
            data["revoked_by_id"] = self.revoked_by_id
            data["revoked_by_name"] = (
                self.revoked_by.profile.full_name
                if self.revoked_by and self.revoked_by.profile
                else None
            )
            data["reinstated_by_id"] = self.reinstated_by_id
            data["reinstated_by_name"] = (
                self.reinstated_by.profile.full_name
                if self.reinstated_by and self.reinstated_by.profile
                else None
            )
        return data


class Badge(TimestampMixin, db.Model):
    """Data-driven catalog of milestone and contribution badges."""

    __tablename__ = "badges"
    __table_args__ = (
        db.CheckConstraint("threshold > 0", name="ck_badges_threshold_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(300), nullable=False)
    icon_key = db.Column(db.String(40), nullable=False)
    category = db.Column(
        db.Enum(BadgeCategory, native_enum=False, length=20),
        nullable=False,
        index=True,
    )
    criteria_type = db.Column(
        db.Enum(BadgeCriteriaType, native_enum=False, length=20),
        nullable=False,
    )
    criteria_rule_code = db.Column(
        db.String(60),
        db.ForeignKey("reputation_rules.code", ondelete="SET NULL"),
        nullable=True,
    )
    threshold = db.Column(db.Integer, nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)

    criteria_rule = db.relationship("ReputationRule", foreign_keys=[criteria_rule_code])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "icon_key": self.icon_key,
            "category": self.category.value,
            "criteria_type": self.criteria_type.value,
            "criteria_rule_code": self.criteria_rule_code,
            "threshold": self.threshold,
            "sort_order": self.sort_order,
            "is_active": self.is_active,
        }


class UserBadge(db.Model):
    """Current-state assignment of a badge to a student (unique per user and badge)."""

    __tablename__ = "user_badges"
    __table_args__ = (
        db.UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    badge_id = db.Column(
        db.Integer,
        db.ForeignKey("badges.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    first_awarded_at = db.Column(db.DateTime(timezone=True), nullable=False)
    last_awarded_at = db.Column(db.DateTime(timezone=True), nullable=False)
    last_revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", foreign_keys=[user_id])
    badge = db.relationship("Badge", foreign_keys=[badge_id])
    history = db.relationship(
        "UserBadgeHistory",
        back_populates="user_badge",
        cascade="save-update, merge",
        order_by="UserBadgeHistory.created_at.asc()",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "badge": self.badge.to_dict() if self.badge else None,
            "is_active": self.is_active,
            "first_awarded_at": (
                self.first_awarded_at.isoformat() if self.first_awarded_at else None
            ),
            "last_awarded_at": (
                self.last_awarded_at.isoformat() if self.last_awarded_at else None
            ),
            "last_revoked_at": (
                self.last_revoked_at.isoformat() if self.last_revoked_at else None
            ),
        }


class UserBadgeHistory(db.Model):
    """Append-only history of student badge EARNED, REVOKED, and REINSTATED events."""

    __tablename__ = "user_badge_history"
    __table_args__ = (
        db.Index("ix_user_badge_hist_user_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_badge_id = db.Column(
        db.Integer,
        db.ForeignKey("user_badges.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    badge_id = db.Column(
        db.Integer,
        db.ForeignKey("badges.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    action = db.Column(
        db.Enum(BadgeHistoryAction, native_enum=False, length=20),
        nullable=False,
    )
    reason = db.Column(db.String(500), nullable=True)
    source_event_id = db.Column(
        db.Integer,
        db.ForeignKey("contribution_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    user_badge = db.relationship("UserBadge", back_populates="history")
    user = db.relationship("User", foreign_keys=[user_id])
    badge = db.relationship("Badge", foreign_keys=[badge_id])
    source_event = db.relationship("ContributionEvent", foreign_keys=[source_event_id])
    actor = db.relationship("User", foreign_keys=[actor_user_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_badge_id": self.user_badge_id,
            "user_id": self.user_id,
            "badge_id": self.badge_id,
            "badge_code": self.badge.code if self.badge else None,
            "badge_name": self.badge.name if self.badge else None,
            "action": self.action.value,
            "reason": self.reason,
            "source_event_id": self.source_event_id,
            "actor_user_id": self.actor_user_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
