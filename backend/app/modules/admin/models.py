"""Admin, audit log, versioned plans, reconciliation, support, abuse, metrics, and exports."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import CURRENCY_TYPE, MONEY_TYPE, RATE_TYPE, Base, TimestampMixin, utc_now

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class AuditLog(Base):
    """Append-only security, moderation, and administrative audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_shop_created", "shop_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_correlation_id", "correlation_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    shop_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class PlatformPlanVersion(Base):
    """Append-only versioned commission, subscription, and plan configuration."""

    __tablename__ = "platform_plan_versions"
    __table_args__ = (
        UniqueConstraint("plan_code", "version", name="uq_platform_plan_code_version"),
        CheckConstraint("version >= 1", name="plan_version_positive"),
        CheckConstraint(
            "commission_rate >= 0 AND commission_rate <= 1",
            name="plan_commission_rate_range",
        ),
        CheckConstraint("monthly_subscription_fee >= 0", name="plan_subscription_fee_nonneg"),
        Index("ix_platform_plan_versions_code_active", "plan_code", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    plan_code: Mapped[str] = mapped_column(String(48), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_rate: Mapped[Decimal] = mapped_column(RATE_TYPE, nullable=False)
    monthly_subscription_fee: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    change_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ReconciliationRun(Base, TimestampMixin):
    """PSP vs internal payment and internal ledger consistency reconciliation run."""

    __tablename__ = "reconciliation_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'has_discrepancies', 'resolved')",
            name="reconciliation_run_status_valid",
        ),
        Index("ix_reconciliation_runs_period", "period_start", "period_end"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    psp_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    shop_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="SET NULL"), nullable=True
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    psp_total_gross: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    internal_payment_total_gross: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    internal_ledger_net_total: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    psp_discrepancy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ledger_discrepancy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    triggered_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ReconciliationDiscrepancy(Base, TimestampMixin):
    """Individual PSP or internal ledger discrepancy item."""

    __tablename__ = "reconciliation_discrepancies"
    __table_args__ = (
        CheckConstraint(
            "discrepancy_scope IN ('psp_reconciliation', 'internal_ledger')",
            name="reconciliation_scope_valid",
        ),
        CheckConstraint(
            "status IN ('open', 'resolved', 'dismissed')",
            name="reconciliation_discrepancy_status_valid",
        ),
        Index("ix_reconciliation_discrepancies_run", "run_id", "discrepancy_scope"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    discrepancy_scope: Mapped[str] = mapped_column(String(32), nullable=False)
    discrepancy_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(128), nullable=False)
    expected_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    actual_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    delta_amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    details: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", server_default=text("'open'")
    )
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SupportTicket(Base, TimestampMixin):
    """Customer/shop support and appeal ticket managed by support/owner admins."""

    __tablename__ = "support_tickets"
    __table_args__ = (
        CheckConstraint(
            "category IN ("
            "'booking_issue', 'payment_issue', 'account_appeal', 'shop_support', 'other'"
            ")",
            name="support_ticket_category_valid",
        ),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'resolved', 'rejected')",
            name="support_ticket_status_valid",
        ),
        Index("ix_support_tickets_status_created", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    requester_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    shop_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", server_default=text("'open'")
    )
    assigned_to_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AbuseCase(Base, TimestampMixin):
    """Platform-level suspicious shop/user and abuse review queue item."""

    __tablename__ = "abuse_cases"
    __table_args__ = (
        CheckConstraint("subject_type IN ('shop', 'user')", name="abuse_subject_type_valid"),
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="abuse_severity_valid",
        ),
        CheckConstraint(
            "status IN ('open', 'under_review', 'action_taken', 'dismissed')",
            name="abuse_status_valid",
        ),
        Index("ix_abuse_cases_status_severity", "status", "severity"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    subject_type: Mapped[str] = mapped_column(String(16), nullable=False)
    subject_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", server_default=text("'open'")
    )
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShopDailyMetric(Base):
    """Pre-aggregated daily shop metrics to avoid locking operational booking tables."""

    __tablename__ = "shop_daily_metrics"
    __table_args__ = (
        UniqueConstraint("shop_id", "metric_date", name="uq_shop_daily_metric"),
        Index("ix_shop_daily_metrics_shop_date", "shop_id", "metric_date"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    shop_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="CASCADE"), nullable=False
    )
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    completed_bookings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cancelled_bookings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_show_bookings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_revenue: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00")
    )
    currency: Mapped[str] = mapped_column(
        CURRENCY_TYPE, nullable=False, default="TRY", server_default=text("'TRY'")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ExportJob(Base):
    """Audited, rate-limited, masked CSV export with time-limited signed download."""

    __tablename__ = "export_jobs"
    __table_args__ = (
        CheckConstraint(
            "export_type IN ('bookings', 'reconciliation', 'audit_logs', 'shop_analytics')",
            name="export_job_type_valid",
        ),
        Index("ix_export_jobs_requester_created", "requested_by_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    requested_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    shop_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("shops.id", ondelete="SET NULL"), nullable=True
    )
    export_type: Mapped[str] = mapped_column(String(32), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    csv_content: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=text("CURRENT_TIMESTAMP"),
    )
