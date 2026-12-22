"""add reputation and contribution tables

Revision ID: c4a7e29b1d05
Revises: f960e3ec2b85
Create Date: 2026-12-22 15:48:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c4a7e29b1d05'
down_revision = 'f960e3ec2b85'
branch_labels = None
depends_on = None


def _source_entity_type_check_expr() -> str:
    allowed = "'resource_request', 'lost_found_claim', 'academic_resource', 'admin_manual'"
    if op.get_context().dialect.name == "mysql":
        return f"source_entity_type COLLATE utf8mb4_bin IN ({allowed})"
    return f"source_entity_type IN ({allowed})"


def upgrade():
    # 1. Configurable reputation rules
    op.create_table(
        'reputation_rules',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=60), nullable=False),
        sa.Column('module', sa.String(length=30), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('points', sa.Integer(), nullable=False),
        sa.Column('min_points', sa.Integer(), nullable=True),
        sa.Column('max_points', sa.Integer(), nullable=True),
        sa.Column('cooldown_days', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('points >= 0', name='ck_reputation_rules_points_nonneg'),
        sa.CheckConstraint(
            'cooldown_days IS NULL OR cooldown_days >= 0',
            name='ck_reputation_rules_cooldown_nonneg',
        ),
        sa.CheckConstraint(
            '(min_points IS NULL AND max_points IS NULL) OR '
            '(min_points IS NOT NULL AND max_points IS NOT NULL '
            'AND min_points >= 0 AND max_points >= min_points)',
            name='ck_reputation_rules_points_range',
        ),
        sa.ForeignKeyConstraint(['updated_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('reputation_rules', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_reputation_rules_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_reputation_rules_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_reputation_rules_module'), ['module'], unique=False)

    # 2. Auditable contribution events ledger
    op.create_table(
        'contribution_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('rule_code', sa.String(length=60), nullable=False),
        sa.Column('module', sa.String(length=30), nullable=False),
        sa.Column('points_awarded', sa.Integer(), nullable=False),
        sa.Column('source_entity_type', sa.String(length=50), nullable=False),
        sa.Column('source_entity_id', sa.Integer(), nullable=True),
        sa.Column('counterparty_user_id', sa.Integer(), nullable=True),
        sa.Column('pair_key', sa.String(length=40), nullable=True),
        sa.Column('summary', sa.String(length=255), nullable=False),
        sa.Column(
            'status',
            sa.Enum('AWARDED', 'REVOKED', name='contributionstatus', native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('revoked_by_id', sa.Integer(), nullable=True),
        sa.Column('revocation_reason', sa.String(length=500), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reinstated_by_id', sa.Integer(), nullable=True),
        sa.Column('reinstatement_reason', sa.String(length=500), nullable=True),
        sa.Column('reinstated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('points_awarded > 0', name='ck_contrib_points_positive'),
        sa.CheckConstraint(
            "(source_entity_type = 'admin_manual' AND source_entity_id IS NULL) OR "
            "(source_entity_type <> 'admin_manual' AND source_entity_id IS NOT NULL)",
            name='ck_contrib_source_id_presence',
        ),
        sa.CheckConstraint(
            _source_entity_type_check_expr(),
            name='ck_contrib_source_entity_type',
        ),
        sa.ForeignKeyConstraint(['counterparty_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reinstated_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['revoked_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['rule_code'], ['reputation_rules.code'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'rule_code',
            'source_entity_type',
            'source_entity_id',
            'user_id',
            name='uq_contrib_rule_source_user',
        ),
    )
    with op.batch_alter_table('contribution_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_contribution_events_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_contribution_events_module'), ['module'], unique=False)
        batch_op.create_index(batch_op.f('ix_contribution_events_pair_key'), ['pair_key'], unique=False)
        batch_op.create_index(batch_op.f('ix_contribution_events_rule_code'), ['rule_code'], unique=False)
        batch_op.create_index(batch_op.f('ix_contribution_events_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_contribution_events_user_id'), ['user_id'], unique=False)
        batch_op.create_index(
            'ix_contrib_pair_module_status_created',
            ['pair_key', 'module', 'status', 'created_at'],
            unique=False,
        )
        batch_op.create_index('ix_contrib_user_status', ['user_id', 'status'], unique=False)
        batch_op.create_index(
            'ix_contrib_user_module_status',
            ['user_id', 'module', 'status'],
            unique=False,
        )

    # 3. Badge catalog
    op.create_table(
        'badges',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=60), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.String(length=300), nullable=False),
        sa.Column('icon_key', sa.String(length=40), nullable=False),
        sa.Column(
            'category',
            sa.Enum('MILESTONE', 'CONTRIBUTION', name='badgecategory', native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column(
            'criteria_type',
            sa.Enum(
                'TOTAL_POINTS',
                'RULE_COUNT',
                'ALL_MODULES',
                name='badgecriteriatype',
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column('criteria_rule_code', sa.String(length=60), nullable=True),
        sa.Column('threshold', sa.Integer(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('threshold > 0', name='ck_badges_threshold_positive'),
        sa.ForeignKeyConstraint(['criteria_rule_code'], ['reputation_rules.code'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )
    with op.batch_alter_table('badges', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_badges_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_badges_code'), ['code'], unique=True)
        batch_op.create_index(batch_op.f('ix_badges_is_active'), ['is_active'], unique=False)

    # 4. Student current badge assignments
    op.create_table(
        'user_badges',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('badge_id', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('first_awarded_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_awarded_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['badge_id'], ['badges.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'badge_id', name='uq_user_badge'),
    )
    with op.batch_alter_table('user_badges', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_badges_badge_id'), ['badge_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_badges_is_active'), ['is_active'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_badges_user_id'), ['user_id'], unique=False)

    # 5. Append-only student badge history
    op.create_table(
        'user_badge_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_badge_id', sa.Integer(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('badge_id', sa.Integer(), nullable=False),
        sa.Column(
            'action',
            sa.Enum(
                'EARNED',
                'REVOKED',
                'REINSTATED',
                name='badgehistoryaction',
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column('reason', sa.String(length=500), nullable=True),
        sa.Column('source_event_id', sa.Integer(), nullable=True),
        sa.Column('actor_user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['badge_id'], ['badges.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['source_event_id'], ['contribution_events.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_badge_id'], ['user_badges.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('user_badge_history', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_badge_history_badge_id'), ['badge_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_badge_history_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_badge_history_user_badge_id'), ['user_badge_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_badge_history_user_id'), ['user_id'], unique=False)
        batch_op.create_index(
            'ix_user_badge_hist_user_created',
            ['user_id', 'created_at'],
            unique=False,
        )

    # 6. Academic resource verification fields (no backfill, default False)
    with op.batch_alter_table('academic_resources', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'is_verified',
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(sa.Column('verified_by_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('verification_note', sa.String(length=500), nullable=True))
        batch_op.create_index(
            batch_op.f('ix_academic_resources_is_verified'),
            ['is_verified'],
            unique=False,
        )
        batch_op.create_foreign_key(
            'fk_academic_resources_verified_by_id_users',
            'users',
            ['verified_by_id'],
            ['id'],
            ondelete='SET NULL',
        )

    # 7. Resource request confirmation/completion fields (status is VARCHAR(20), no enum DDL needed)
    with op.batch_alter_table('resource_requests', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('owner_confirmed_at', sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column('requester_confirmed_at', sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True)
        )


def downgrade():
    # Reverse FK order for MySQL 8.0 safety (avoids error 1553 on FK-backed indexes).
    with op.batch_alter_table('resource_requests', schema=None) as batch_op:
        batch_op.drop_column('completed_at')
        batch_op.drop_column('requester_confirmed_at')
        batch_op.drop_column('owner_confirmed_at')

    with op.batch_alter_table('academic_resources', schema=None) as batch_op:
        batch_op.drop_constraint(
            'fk_academic_resources_verified_by_id_users',
            type_='foreignkey',
        )
        batch_op.drop_index(batch_op.f('ix_academic_resources_is_verified'))
        batch_op.drop_column('verification_note')
        batch_op.drop_column('verified_at')
        batch_op.drop_column('verified_by_id')
        batch_op.drop_column('is_verified')

    op.drop_table('user_badge_history')
    op.drop_table('user_badges')
    op.drop_table('badges')
    with op.batch_alter_table('contribution_events', schema=None) as batch_op:
        batch_op.drop_constraint('ck_contrib_source_entity_type', type_='check')
    op.drop_table('contribution_events')
    op.drop_table('reputation_rules')
