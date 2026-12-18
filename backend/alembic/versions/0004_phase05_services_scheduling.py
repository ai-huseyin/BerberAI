"""Phase 05 service combinations and schedule exceptions.

Revision ID: 0004_phase05_services_scheduling
Revises: 0003_phase04_shops_staff
Create Date: 2026-12-16
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_phase05_services_scheduling"
down_revision: str | Sequence[str] | None = "0003_phase04_shops_staff"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "service_combinations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_service_combinations_shop_active",
        "service_combinations",
        ["shop_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "service_combination_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("combination_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_order", sa.SmallInteger(), nullable=False),
        sa.Column("parallel_group", sa.SmallInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("sequence_order >= 0", name="ck_service_combo_item_seq_nonneg"),
        sa.CheckConstraint(
            "parallel_group IS NULL OR parallel_group >= 0",
            name="ck_service_combo_item_parallel_group_nonneg",
        ),
        sa.ForeignKeyConstraint(
            ["combination_id"], ["service_combinations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "combination_id",
            "service_id",
            name="uq_service_combo_items_combo_service",
        ),
    )
    op.create_index(
        "ix_service_combo_items_combo_seq",
        "service_combination_items",
        ["combination_id", "sequence_order"],
        unique=False,
    )
    op.create_index(
        "ix_service_combo_items_shop_id",
        "service_combination_items",
        ["shop_id"],
        unique=False,
    )

    op.create_table(
        "schedule_exceptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("exception_date", sa.Date(), nullable=False),
        sa.Column("exception_type", sa.String(length=24), nullable=False),
        sa.Column(
            "is_closed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "exception_type IN ('public_holiday', 'one_off_override', 'one_off_closed')",
            name="ck_schedule_exceptions_type",
        ),
        sa.CheckConstraint(
            "is_closed OR (start_time IS NOT NULL AND end_time IS NOT NULL AND end_time > start_time)",
            name="ck_schedule_exceptions_hours_valid",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_profile_id"], ["staff_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_schedule_exceptions_shop_staff_date",
        "schedule_exceptions",
        ["shop_id", "staff_profile_id", "exception_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_schedule_exceptions_shop_staff_date", table_name="schedule_exceptions")
    op.drop_table("schedule_exceptions")
    op.drop_index("ix_service_combo_items_shop_id", table_name="service_combo_items")
    op.drop_index("ix_service_combo_items_combo_seq", table_name="service_combination_items")
    op.drop_table("service_combination_items")
    op.drop_index("ix_service_combinations_shop_active", table_name="service_combinations")
    op.drop_table("service_combinations")
