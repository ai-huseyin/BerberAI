"""Tests for SQLAlchemy schema invariants, tenant isolation, and Alembic migrations."""

from __future__ import annotations

import io
import os

import pytest
from alembic.config import Config
from sqlalchemy import DateTime, Float, Numeric, create_engine, text

import app.db.models  # noqa: F401
from alembic import command
from app.db.base import Base

EXPECTED_TABLES = {
    "users",
    "user_identities",
    "platform_roles",
    "consents",
    "shops",
    "shop_memberships",
    "staff_profiles",
    "shop_media",
    "staff_invitations",
    "shop_reports",
    "services",
    "service_combinations",
    "service_combination_items",
    "staff_services",
    "working_hours",
    "breaks",
    "time_off",
    "schedule_exceptions",
    "bookings",
    "booking_items",
    "booking_idempotency_keys",
    "outbox_events",
    "reviews",
    "review_moderations",
    "notifications",
    "payments",
    "cash_payments",
    "refunds",
    "chargebacks",
    "shop_psp_onboardings",
    "payouts",
    "payment_webhook_events",
    "ledger_entries",
    "loyalty_accounts",
    "loyalty_transactions",
    "audit_logs",
}

SHOP_SCOPED_TABLES = {
    "shop_memberships",
    "staff_profiles",
    "shop_media",
    "staff_invitations",
    "shop_reports",
    "services",
    "service_combinations",
    "service_combination_items",
    "staff_services",
    "working_hours",
    "breaks",
    "time_off",
    "schedule_exceptions",
    "bookings",
    "booking_items",
    "booking_idempotency_keys",
    "outbox_events",
    "reviews",
    "review_moderations",
    "payments",
    "cash_payments",
    "refunds",
    "chargebacks",
    "shop_psp_onboardings",
    "payouts",
    "ledger_entries",
    "loyalty_accounts",
    "loyalty_transactions",
}


def test_all_expected_tables_registered_in_metadata() -> None:
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))


def test_tenant_isolation_shop_id_required_on_shop_scoped_tables() -> None:
    for table_name in SHOP_SCOPED_TABLES:
        table = Base.metadata.tables[table_name]
        assert "shop_id" in table.c, f"{table_name} must define shop_id"
        assert table.c.shop_id.nullable is False, f"{table_name}.shop_id must be NOT NULL"


def test_money_columns_are_numeric_and_timestamps_are_timezone_aware() -> None:
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            assert not isinstance(col.type, Float), f"{table_name}.{col.name} must not use Float"
            if col.name.endswith("_amount") or col.name in {"amount", "unit_price_snapshot"}:
                assert isinstance(col.type, Numeric), f"{table_name}.{col.name} must be Numeric"
                assert col.type.precision == 12
                assert col.type.scale == 2
            if isinstance(col.type, DateTime):
                assert col.type.timezone is True, (
                    f"{table_name}.{col.name} DateTime must be timezone=True (UTC)"
                )


def test_alembic_offline_upgrade_and_downgrade_sql() -> None:
    buf_up = io.StringIO()
    cfg_up = Config("alembic.ini", stdout=buf_up)
    cfg_up.set_main_option(
        "sqlalchemy.url", "postgresql+psycopg://barber:barber@localhost:5432/barber_test"
    )
    command.upgrade(cfg_up, "head", sql=True)
    upgrade_sql = buf_up.getvalue()

    assert "CREATE EXTENSION IF NOT EXISTS postgis" in upgrade_sql
    assert "CREATE EXTENSION IF NOT EXISTS btree_gist" in upgrade_sql
    assert "CREATE TABLE bookings" in upgrade_sql
    assert "CREATE TABLE staff_invitations" in upgrade_sql
    assert "CREATE TABLE shop_reports" in upgrade_sql
    assert "CREATE TABLE service_combinations" in upgrade_sql
    assert "CREATE TABLE schedule_exceptions" in upgrade_sql
    assert "CREATE TABLE booking_idempotency_keys" in upgrade_sql
    assert "CREATE TABLE outbox_events" in upgrade_sql
    assert "CREATE TABLE cash_payments" in upgrade_sql
    assert "CREATE TABLE chargebacks" in upgrade_sql
    assert "CREATE TABLE payouts" in upgrade_sql
    assert "CREATE TABLE payment_webhook_events" in upgrade_sql
    assert "ix_bookings_pending_expires" in upgrade_sql
    assert "ex_bookings_no_overlap" in upgrade_sql
    assert "ix_shops_location_gist" in upgrade_sql
    assert "prevent_append_only_mutation" in upgrade_sql

    buf_down = io.StringIO()
    cfg_down = Config("alembic.ini", stdout=buf_down)
    cfg_down.set_main_option(
        "sqlalchemy.url", "postgresql+psycopg://barber:barber@localhost:5432/barber_test"
    )
    command.downgrade(cfg_down, "0001_initial_schema:base", sql=True)
    downgrade_sql = buf_down.getvalue()
    assert "DROP TABLE bookings" in downgrade_sql
    assert "DROP TABLE users" in downgrade_sql


def test_alembic_online_upgrade_downgrade_when_postgres_available() -> None:
    db_url = os.getenv("TEST_DATABASE_URL")
    if not db_url:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres migration test")

    engine = create_engine(db_url)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
