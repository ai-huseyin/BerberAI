"""Phase 04 shop extensions, staff invitations, and shop moderation reports.

Revision ID: 0003_phase04_shops_staff
Revises: 0002_phase03_identity_access
Create Date: 2026-12-16
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_phase04_shops_staff"
down_revision: str | Sequence[str] | None = "0002_phase03_identity_access"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("shops", sa.Column("contact_phone", sa.String(length=32), nullable=True))
    op.add_column("shops", sa.Column("contact_email", sa.String(length=254), nullable=True))
    op.add_column("shops", sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True))
    op.add_column("shops", sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True))
    op.add_column(
        "shops",
        sa.Column(
            "location_source",
            sa.String(length=24),
            server_default=sa.text("'manual_address'"),
            nullable=False,
        ),
    )

    op.drop_constraint("ck_shops_shop_approval_status", "shops", type_="check")
    op.create_check_constraint(
        "ck_shops_shop_approval_status",
        "shops",
        "approval_status IN ('draft', 'pending_review', 'approved', 'rejected', 'suspended', 'closed')",
    )
    op.create_check_constraint(
        "ck_shops_shop_location_source",
        "shops",
        "location_source IN ('gps', 'manual_pin', 'manual_address')",
    )
    op.alter_column("shops", "approval_status", server_default=sa.text("'draft'"))

    op.create_table(
        "staff_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invited_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("target_phone_hash", sa.String(length=128), nullable=True),
        sa.Column("masked_phone", sa.String(length=64), nullable=True),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('manager', 'staff')", name="ck_staff_invitations_staff_invitation_role"
        ),
        sa.ForeignKeyConstraint(["accepted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invited_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_staff_invitations_token_hash"),
    )
    op.create_index(
        "ix_staff_invitations_shop_created",
        "staff_invitations",
        ["shop_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "shop_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reporter_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'open'"),
            nullable=False,
        ),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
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
            "reason IN ('fake_shop', 'wrong_address', 'wrong_contact', 'inappropriate_content', 'other')",
            name="ck_shop_reports_shop_report_reason",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'under_review', 'resolved_action_taken', 'dismissed')",
            name="ck_shop_reports_shop_report_status",
        ),
        sa.ForeignKeyConstraint(["reporter_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_shop_reports_shop_status",
        "shop_reports",
        ["shop_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_shop_reports_shop_status", table_name="shop_reports")
    op.drop_table("shop_reports")

    op.drop_index("ix_staff_invitations_shop_created", table_name="staff_invitations")
    op.drop_table("staff_invitations")

    op.alter_column("shops", "approval_status", server_default=sa.text("'pending_review'"))
    op.drop_constraint("ck_shops_shop_location_source", "shops", type_="check")
    op.drop_constraint("ck_shops_shop_approval_status", "shops", type_="check")
    op.create_check_constraint(
        "ck_shops_shop_approval_status",
        "shops",
        "approval_status IN ('pending_review', 'approved', 'rejected', 'suspended')",
    )

    op.drop_column("shops", "location_source")
    op.drop_column("shops", "longitude")
    op.drop_column("shops", "latitude")
    op.drop_column("shops", "contact_email")
    op.drop_column("shops", "contact_phone")
