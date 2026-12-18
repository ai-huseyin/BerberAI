"""Phase 06 booking snapshots, idempotency keys, outbox events, and hold-expiry index.

Revision ID: 0005_phase06_booking_engine
Revises: 0004_phase05_services_scheduling
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_phase06_booking_engine"
down_revision: str | Sequence[str] | None = "0004_phase05_services_scheduling"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column("staff_display_name_snapshot", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column(
            "hair_model_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "bookings",
        sa.Column(
            "cancellation_policy_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_bookings_pending_expires",
        "bookings",
        ["pending_expires_at"],
        postgresql_where=sa.text("status = 'pending' AND pending_expires_at IS NOT NULL"),
    )

    op.create_table(
        "booking_idempotency_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "response_status_code",
            sa.SmallInteger(),
            server_default=sa.text("201"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_booking_idempotency_keys_booking_id_bookings",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["customer_user_id"],
            ["users.id"],
            name="fk_booking_idempotency_keys_customer_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shop_id"],
            ["shops.id"],
            name="fk_booking_idempotency_keys_shop_id_shops",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_booking_idempotency_keys"),
        sa.UniqueConstraint(
            "shop_id",
            "customer_user_id",
            "idempotency_key",
            name="uq_booking_idempotency_scope_key",
        ),
    )
    op.create_index(
        "ix_booking_idempotency_booking_id",
        "booking_idempotency_keys",
        ["booking_id"],
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("aggregate_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("correlation_id", sa.String(length=128), nullable=False),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "retry_count",
            sa.SmallInteger(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'dispatched', 'failed')",
            name="ck_outbox_events_outbox_event_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["shop_id"],
            ["shops.id"],
            name="fk_outbox_events_shop_id_shops",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_outbox_events"),
    )
    op.create_index(
        "ix_outbox_events_status_available",
        "outbox_events",
        ["status", "available_at"],
    )
    op.create_index(
        "ix_outbox_events_shop_created",
        "outbox_events",
        ["shop_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_outbox_events_shop_created", table_name="outbox_events")
    op.drop_index("ix_outbox_events_status_available", table_name="outbox_events")
    op.drop_table("outbox_events")

    op.drop_index("ix_booking_idempotency_booking_id", table_name="booking_idempotency_keys")
    op.drop_table("booking_idempotency_keys")

    op.drop_index("ix_bookings_pending_expires", table_name="bookings")
    op.drop_column("bookings", "cancellation_policy_snapshot")
    op.drop_column("bookings", "hair_model_snapshot")
    op.drop_column("bookings", "staff_display_name_snapshot")
