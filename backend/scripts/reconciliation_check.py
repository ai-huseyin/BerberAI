"""Periodic financial reconciliation & ledger integrity check (Phase 17)."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.modules.admin.models import ReconciliationRun
from app.modules.admin.schemas import ReconciliationRunCreateRequest
from app.modules.admin.service import AdminAnalyticsService
from app.modules.identity.rate_limit import SlidingWindowRateLimiter


def run_reconciliation_audit(session: Session, *, psp_provider: str = "iyzico") -> dict[str, Any]:
    """Run a reconciliation check for the trailing 24 hours and return a structured summary."""
    now = datetime.now(UTC)
    payload = ReconciliationRunCreateRequest(
        psp_provider=psp_provider,
        period_start=now - timedelta(hours=24),
        period_end=now,
    )
    svc = AdminAnalyticsService(
        db=session,
        settings=get_settings(),
        rate_limiter=SlidingWindowRateLimiter(),
    )
    run: ReconciliationRun
    run, discrepancies = svc.run_reconciliation(
        payload=payload,
        actor_user_id=uuid4(),
        correlation_id=f"cron-recon-{now.strftime('%Y%m%d%H%M')}",
    )
    open_count = sum(1 for d in discrepancies if d.status == "open")
    return {
        "run_id": str(run.id),
        "psp_provider": run.psp_provider,
        "status": run.status,
        "psp_discrepancy_count": run.psp_discrepancy_count,
        "ledger_discrepancy_count": run.ledger_discrepancy_count,
        "open_discrepancies": open_count,
        "ok": open_count == 0,
    }


def main() -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url, future=True)
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with session_local() as session:
        summary = run_reconciliation_audit(session)
        session.commit()
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
