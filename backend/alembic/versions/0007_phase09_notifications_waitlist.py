"""Phase 09 notifications, preferences, push tokens, outbox DLQ, and waitlist.

Revision ID: 0007_phase09_notifications_waitlist
Revises: 0006_phase08_reviews_nlp
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007_phase09_notifications_waitlist"
down_revision: str | Sequence[str] | None = "0006_phase08_reviews_nlp"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("outbox_events", sa.Column("last_error", sa.String(length=500), nullable=True))
    op.add_column(
        "outbox_events",
        sa.Column("dead_lettered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint("ck_outbox_events_outbox_event_status_valid", "outbox_events", type_="check")
    op.create_check_constraint(
        "outbox_event_status_valid",
        "outbox_events",
        "status IN ('pending', 'processing', 'dispatched', 'failed', 'dead_letter')",
    )

    op.add_column(
        "notifications",
        sa.Column("outbox_event_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column(
            "category",
            sa.String(length=16),
            server_default=sa.text("'transactional'"),
            nullable=False,
        ),
    )
    op.add_column(
        "notifications",
        sa.Column("provider_message_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column("retry_count", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column("notifications", sa.Column("last_error", sa.String(length=500), nullable=True))
    op.add_column(
        "notifications",
        sa.Column("dead_lettered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_notifications_outbox_event_id_outbox_events",
        "notifications",
        "outbox_events",
        ["outbox_event_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_constraint("ck_notifications_notification_status", "notifications", type_="check")
    op.create_check_constraint(
        "notification_status",
        "notifications",
        "status IN ('queued', 'sent', 'delivered', 'failed', 'dead_letter', 'skipped')",
    )
    op.create_check_constraint(
        "notification_category",
        "notifications",
        "category IN ('transactional', 'marketing')",
    )
    op.create_index(
        "ix_notifications_status_created", "notifications", ["status", "created_at"]
    )

    op.create_table(
        "device_push_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_id", sa.String(length=128), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidation_reason", sa.String(length=128), nullable=True),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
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
        sa.CheckConstraint(
            "platform IN ('ios', 'android', 'web')",
            name="ck_device_push_tokens_device_push_platform",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_device_push_tokens_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_device_push_tokens"),
        sa.UniqueConstraint("user_id", "device_id", name="uq_device_push_tokens_user_device"),
    )
    op.create_index(
        "ix_device_push_tokens_user_active", "device_push_tokens", ["user_id", "is_active"]
    )
    op.create_index("ix_device_push_tokens_token", "device_push_tokens", ["token"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "transactional_push_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "transactional_sms_fallback_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "marketing_push_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "marketing_sms_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("marketing_unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sms_phone_e164", sa.String(length=32), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_notification_preferences_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notification_preferences"),
        sa.UniqueConstraint("user_id", name="uq_notification_preferences_user_id"),
    )

    op.create_table(
        "waitlist_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("service_ids_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("window_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "offer_ttl_minutes",
            sa.SmallInteger(),
            server_default=sa.text("15"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'waiting'"),
            nullable=False,
        ),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_booking_id", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('waiting', 'offered', 'accepted', 'expired', 'cancelled')",
            name="ck_waitlist_entries_waitlist_entry_status_valid",
        ),
        sa.CheckConstraint(
            "window_end_at > window_start_at",
            name="ck_waitlist_entries_waitlist_window_valid",
        ),
        sa.CheckConstraint(
            "offer_ttl_minutes > 0",
            name="ck_waitlist_entries_waitlist_offer_ttl_positive",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_booking_id"],
            ["bookings.id"],
            name="fk_waitlist_entries_accepted_booking_id_bookings",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["customer_user_id"],
            ["users.id"],
            name="fk_waitlist_entries_customer_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shop_id"],
            ["shops.id"],
            name="fk_waitlist_entries_shop_id_shops",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_profile_id"],
            ["staff_profiles.id"],
            name="fk_waitlist_entries_staff_profile_id_staff_profiles",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_waitlist_entries"),
    )
    op.create_index(
        "ix_waitlist_entries_shop_status_created",
        "waitlist_entries",
        ["shop_id", "status", "created_at"],
    )
    op.create_index(
        "ix_waitlist_entries_customer_status",
        "waitlist_entries",
        ["customer_user_id", "status"],
    )

    op.create_table(
        "waitlist_offers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("waitlist_entry_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staff_profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slot_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("slot_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("active_slot_key", sa.String(length=160), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'expired', 'cancelled')",
            name="ck_waitlist_offers_waitlist_offer_status_valid",
        ),
        sa.CheckConstraint(
            "slot_end_at > slot_start_at",
            name="ck_waitlist_offers_waitlist_offer_slot_valid",
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_waitlist_offers_booking_id_bookings",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["customer_user_id"],
            ["users.id"],
            name="fk_waitlist_offers_customer_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shop_id"],
            ["shops.id"],
            name="fk_waitlist_offers_shop_id_shops",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_profile_id"],
            ["staff_profiles.id"],
            name="fk_waitlist_offers_staff_profile_id_staff_profiles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["waitlist_entry_id"],
            ["waitlist_entries.id"],
            name="fk_waitlist_offers_waitlist_entry_id_waitlist_entries",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_waitlist_offers"),
        sa.UniqueConstraint("active_slot_key", name="uq_waitlist_offers_active_slot_key"),
    )
    op.create_index(
        "ix_waitlist_offers_status_expires", "waitlist_offers", ["status", "expires_at"]
    )
    op.create_index(
        "ix_waitlist_offers_customer_status", "waitlist_offers", ["customer_user_id", "status"]
    )


def downgrade() -> None:
    op.drop_index("ix_waitlist_offers_customer_status", table_name="waitlist_offers")
    op.drop_index("ix_waitlist_offers_status_expires", table_name="waitlist_offers")
    op.drop_table("waitlist_offers")

    op.drop_index("ix_waitlist_entries_customer_status", table_name="waitlist_entries")
    op.drop_index("ix_waitlist_entries_shop_status_created", table_name="waitlist_entries")
    op.drop_table("waitlist_entries")

    op.drop_table("notification_preferences")

    op.drop_index("ix_device_push_tokens_token", table_name="device_push_tokens")
    op.drop_index("ix_device_push_tokens_user_active", table_name="device_push_tokens")
    op.drop_table("device_push_tokens")

    op.drop_index("ix_notifications_status_created", table_name="notifications")
    op.drop_constraint("ck_notifications_notification_category", "notifications", type_="check")
    op.drop_constraint("ck_notifications_notification_status", "notifications", type_="check")
    op.create_check_constraint(
        "notification_status",
        "notifications",
        "status IN ('queued', 'sent', 'delivered', 'failed')",
    )
    op.drop_constraint(
        "fk_notifications_outbox_event_id_outbox_events", "notifications", type_="foreignkey"
    )
    op.drop_column("notifications", "dead_lettered_at")
    op.drop_column("notifications", "last_error")
    op.drop_column("notifications", "retry_count")
    op.drop_column("notifications", "provider_message_id")
    op.drop_column("notifications", "category")
    op.drop_column("notifications", "outbox_event_id")

    op.drop_constraint(
        "ck_outbox_events_outbox_event_status_valid", "outbox_events", type_="check"
    )
    op.create_check_constraint(
        "outbox_event_status_valid",
        "outbox_events",
        "status IN ('pending', 'dispatched', 'failed')",
    )
    op.drop_column("outbox_events", "dead_lettered_at")
    op.drop_column("outbox_events", "last_error")
