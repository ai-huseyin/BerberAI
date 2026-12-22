"""FastAPI routers for Phase 12 admin governance, finance, analytics, support, and exports."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_standards import AppAPIError
from app.core.config import Settings, get_settings
from app.core.feature_flags import get_feature_flag_registry
from app.core.observability import get_metrics_registry
from app.db.session import get_db_session
from app.modules.admin.models import ReconciliationDiscrepancy, ReconciliationRun
from app.modules.admin.permissions import (
    ADMIN_PERMISSION_MATRIX,
    get_effective_permissions,
    require_admin_permission,
)
from app.modules.admin.schemas import (
    AbuseCaseDecideRequest,
    AbuseCaseResponse,
    AdminSessionResponse,
    AuditLogEntryResponse,
    DiscrepancyResolveRequest,
    ExportCreateRequest,
    ExportJobResponse,
    PlanVersionCreateRequest,
    PlanVersionResponse,
    PlatformAnalyticsOverviewResponse,
    ReconciliationDiscrepancyResponse,
    ReconciliationRunCreateRequest,
    ReconciliationRunResponse,
    ShopDashboardResponse,
    ShopLoyaltyAnalyticsResponse,
    StaffPerformanceResponse,
    SupportTicketCreateRequest,
    SupportTicketResolveRequest,
    SupportTicketResponse,
)
from app.modules.admin.service import AdminAnalyticsService
from app.modules.identity.dependencies import (
    AuthContext,
    get_auth_context,
    get_rate_limiter,
    require_shop_membership,
)
from app.modules.identity.models import MfaEnrollment
from app.modules.identity.rate_limit import SlidingWindowRateLimiter
from app.modules.identity.service import _as_utc
from app.modules.shops.models import ShopMembership

admin_router = APIRouter(prefix="/admin", tags=["admin-analytics"])
support_router = APIRouter(prefix="/support", tags=["support"])
shop_analytics_router = APIRouter(prefix="/shops/{shop_id}/analytics", tags=["shop-analytics"])


def _cid(request: Request) -> str:
    return str(getattr(request.state, "correlation_id", "unknown"))


def get_admin_service(
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    rate_limiter: Annotated[SlidingWindowRateLimiter, Depends(get_rate_limiter)],
) -> AdminAnalyticsService:
    return AdminAnalyticsService(db=db, settings=settings, rate_limiter=rate_limiter)


def _to_discrepancy_response(d: ReconciliationDiscrepancy) -> ReconciliationDiscrepancyResponse:
    return ReconciliationDiscrepancyResponse(
        id=d.id,
        run_id=d.run_id,
        discrepancy_scope=d.discrepancy_scope,  # type: ignore[arg-type]
        discrepancy_type=d.discrepancy_type,
        reference_id=d.reference_id,
        expected_amount=d.expected_amount,
        actual_amount=d.actual_amount,
        delta_amount=d.delta_amount,
        currency=d.currency,
        details=d.details,
        status=d.status,  # type: ignore[arg-type]
        resolution_note=d.resolution_note,
        resolved_by_user_id=d.resolved_by_user_id,
        resolved_at=d.resolved_at,
    )


def _to_run_response(
    run: ReconciliationRun, discs: list[ReconciliationDiscrepancy]
) -> ReconciliationRunResponse:
    return ReconciliationRunResponse(
        id=run.id,
        psp_provider=run.psp_provider,
        shop_id=run.shop_id,
        period_start=run.period_start,
        period_end=run.period_end,
        psp_total_gross=run.psp_total_gross,
        internal_payment_total_gross=run.internal_payment_total_gross,
        internal_ledger_net_total=run.internal_ledger_net_total,
        psp_discrepancy_count=run.psp_discrepancy_count,
        ledger_discrepancy_count=run.ledger_discrepancy_count,
        status=run.status,
        triggered_by_user_id=run.triggered_by_user_id,
        created_at=run.created_at,
        psp_discrepancies=[
            _to_discrepancy_response(d)
            for d in discs
            if d.discrepancy_scope == "psp_reconciliation"
        ],
        ledger_discrepancies=[
            _to_discrepancy_response(d)
            for d in discs
            if d.discrepancy_scope == "internal_ledger"
        ],
    )


@admin_router.get("/session", response_model=AdminSessionResponse)
def get_admin_session(
    auth: Annotated[AuthContext, Depends(require_admin_permission("admin:session:read"))],
    db: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AdminSessionResponse:
    now = datetime.now(UTC)
    mfa = db.scalar(
        select(MfaEnrollment).where(
            MfaEnrollment.user_id == auth.user.id,
            MfaEnrollment.is_active.is_(True),
        )
    )
    step_up_valid = bool(
        auth.mfa_verified_at is not None
        and (now - auth.mfa_verified_at <= timedelta(seconds=settings.step_up_ttl_seconds))
    )
    session_expires_at = _as_utc(auth.session.created_at) + timedelta(
        seconds=settings.admin_session_max_age_seconds
    )
    return AdminSessionResponse(
        user_id=auth.user.id,
        display_name=auth.user.display_name,
        roles=sorted(auth.platform_roles),
        permissions=get_effective_permissions(auth.platform_roles),
        mfa_active=mfa is not None,
        step_up_valid=step_up_valid,
        session_expires_at=session_expires_at,
        permission_matrix={k: sorted(v) for k, v in ADMIN_PERMISSION_MATRIX.items()},
    )


@admin_router.get("/audit-logs", response_model=list[AuditLogEntryResponse])
def list_audit_logs(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("audit:read"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
    entity_type: str | None = None,
    action: str | None = None,
    actor_user_id: UUID | None = None,
    shop_id: UUID | None = None,
    correlation_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[AuditLogEntryResponse]:
    logs = svc.list_audit_logs(
        entity_type=entity_type,
        action=action,
        actor_user_id=actor_user_id,
        shop_id=shop_id,
        correlation_id=correlation_id,
        limit=limit,
    )
    return [
        AuditLogEntryResponse(
            id=log.id,
            actor_user_id=log.actor_user_id,
            shop_id=log.shop_id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            correlation_id=log.correlation_id,
            reason=log.reason,
            before_state=log.before_state,
            after_state=log.after_state,
            created_at=log.created_at,
        )
        for log in logs
    ]


@admin_router.get("/finance/plans", response_model=list[PlanVersionResponse])
def list_plan_versions(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("finance:plans:read"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
    plan_code: str | None = None,
) -> list[PlanVersionResponse]:
    plans = svc.list_plan_versions(plan_code=plan_code)
    return [
        PlanVersionResponse(
            id=p.id,
            plan_code=p.plan_code,
            version=p.version,
            commission_rate=p.commission_rate,
            monthly_subscription_fee=p.monthly_subscription_fee,
            currency=p.currency,
            effective_from=p.effective_from,
            effective_to=p.effective_to,
            is_active=p.is_active,
            change_reason=p.change_reason,
            created_by_user_id=p.created_by_user_id,
            created_at=p.created_at,
        )
        for p in plans
    ]


@admin_router.post(
    "/finance/plans",
    response_model=PlanVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_plan_version(
    payload: PlanVersionCreateRequest,
    request: Request,
    auth: Annotated[
        AuthContext,
        Depends(require_admin_permission("finance:plans:write", require_step_up_auth=True)),
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> PlanVersionResponse:
    p = svc.create_plan_version(
        payload=payload, actor_user_id=auth.user.id, correlation_id=_cid(request)
    )
    return PlanVersionResponse(
        id=p.id,
        plan_code=p.plan_code,
        version=p.version,
        commission_rate=p.commission_rate,
        monthly_subscription_fee=p.monthly_subscription_fee,
        currency=p.currency,
        effective_from=p.effective_from,
        effective_to=p.effective_to,
        is_active=p.is_active,
        change_reason=p.change_reason,
        created_by_user_id=p.created_by_user_id,
        created_at=p.created_at,
    )


@admin_router.post(
    "/finance/reconciliation/runs",
    response_model=ReconciliationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reconciliation_run(
    payload: ReconciliationRunCreateRequest,
    request: Request,
    auth: Annotated[
        AuthContext,
        Depends(
            require_admin_permission("finance:reconciliation:write", require_step_up_auth=True)
        ),
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ReconciliationRunResponse:
    run, discs = svc.run_reconciliation(
        payload=payload, actor_user_id=auth.user.id, correlation_id=_cid(request)
    )
    return _to_run_response(run, discs)


@admin_router.get("/finance/reconciliation/runs", response_model=list[ReconciliationRunResponse])
def list_reconciliation_runs(
    _auth: Annotated[
        AuthContext, Depends(require_admin_permission("finance:reconciliation:read"))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> list[ReconciliationRunResponse]:
    runs = svc.list_reconciliation_runs()
    return [_to_run_response(r, []) for r in runs]


@admin_router.get(
    "/finance/reconciliation/runs/{run_id}", response_model=ReconciliationRunResponse
)
def get_reconciliation_run(
    run_id: UUID,
    _auth: Annotated[
        AuthContext, Depends(require_admin_permission("finance:reconciliation:read"))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ReconciliationRunResponse:
    run, discs = svc.get_reconciliation_run(run_id=run_id)
    return _to_run_response(run, discs)


@admin_router.post(
    "/finance/reconciliation/runs/{run_id}/discrepancies/{discrepancy_id}/resolve",
    response_model=ReconciliationDiscrepancyResponse,
)
def resolve_reconciliation_discrepancy(
    run_id: UUID,
    discrepancy_id: UUID,
    payload: DiscrepancyResolveRequest,
    request: Request,
    auth: Annotated[
        AuthContext,
        Depends(
            require_admin_permission("finance:reconciliation:write", require_step_up_auth=True)
        ),
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ReconciliationDiscrepancyResponse:
    disc = svc.resolve_discrepancy(
        run_id=run_id,
        discrepancy_id=discrepancy_id,
        payload=payload,
        actor_user_id=auth.user.id,
        correlation_id=_cid(request),
    )
    return _to_discrepancy_response(disc)


@support_router.post(
    "/tickets",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_support_ticket(
    payload: SupportTicketCreateRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> SupportTicketResponse:
    t = svc.create_support_ticket(payload=payload, requester_user_id=auth.user.id)
    return SupportTicketResponse(
        id=t.id,
        requester_user_id=t.requester_user_id,
        shop_id=t.shop_id,
        category=t.category,
        subject=t.subject,
        description=t.description,
        status=t.status,
        assigned_to_user_id=t.assigned_to_user_id,
        resolution_note=t.resolution_note,
        resolved_by_user_id=t.resolved_by_user_id,
        resolved_at=t.resolved_at,
        created_at=t.created_at,
    )


@admin_router.get("/support/tickets", response_model=list[SupportTicketResponse])
def list_support_tickets(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("support:read"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[SupportTicketResponse]:
    tickets = svc.list_support_tickets(status_filter=status_filter)
    return [
        SupportTicketResponse(
            id=t.id,
            requester_user_id=t.requester_user_id,
            shop_id=t.shop_id,
            category=t.category,
            subject=t.subject,
            description=t.description,
            status=t.status,
            assigned_to_user_id=t.assigned_to_user_id,
            resolution_note=t.resolution_note,
            resolved_by_user_id=t.resolved_by_user_id,
            resolved_at=t.resolved_at,
            created_at=t.created_at,
        )
        for t in tickets
    ]


@admin_router.post(
    "/support/tickets/{ticket_id}/resolve", response_model=SupportTicketResponse
)
def resolve_support_ticket(
    ticket_id: UUID,
    payload: SupportTicketResolveRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_admin_permission("support:write"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> SupportTicketResponse:
    t = svc.resolve_support_ticket(
        ticket_id=ticket_id,
        payload=payload,
        actor_user_id=auth.user.id,
        correlation_id=_cid(request),
    )
    return SupportTicketResponse(
        id=t.id,
        requester_user_id=t.requester_user_id,
        shop_id=t.shop_id,
        category=t.category,
        subject=t.subject,
        description=t.description,
        status=t.status,
        assigned_to_user_id=t.assigned_to_user_id,
        resolution_note=t.resolution_note,
        resolved_by_user_id=t.resolved_by_user_id,
        resolved_at=t.resolved_at,
        created_at=t.created_at,
    )


@admin_router.get("/abuse-queue", response_model=list[AbuseCaseResponse])
def list_abuse_queue(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("abuse:read"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> list[AbuseCaseResponse]:
    cases = svc.scan_and_list_abuse_cases()
    return [
        AbuseCaseResponse(
            id=c.id,
            subject_type=c.subject_type,
            subject_id=c.subject_id,
            signal_type=c.signal_type,
            severity=c.severity,
            evidence=c.evidence,
            status=c.status,
            resolution_note=c.resolution_note,
            resolved_by_user_id=c.resolved_by_user_id,
            resolved_at=c.resolved_at,
            created_at=c.created_at,
        )
        for c in cases
    ]


@admin_router.post("/abuse-queue/{case_id}/decide", response_model=AbuseCaseResponse)
def decide_abuse_case(
    case_id: UUID,
    payload: AbuseCaseDecideRequest,
    request: Request,
    auth: Annotated[
        AuthContext,
        Depends(require_admin_permission("abuse:write", require_step_up_auth=True)),
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> AbuseCaseResponse:
    c = svc.decide_abuse_case(
        case_id=case_id,
        payload=payload,
        actor_user_id=auth.user.id,
        correlation_id=_cid(request),
    )
    return AbuseCaseResponse(
        id=c.id,
        subject_type=c.subject_type,
        subject_id=c.subject_id,
        signal_type=c.signal_type,
        severity=c.severity,
        evidence=c.evidence,
        status=c.status,
        resolution_note=c.resolution_note,
        resolved_by_user_id=c.resolved_by_user_id,
        resolved_at=c.resolved_at,
        created_at=c.created_at,
    )


@admin_router.get("/analytics/overview", response_model=PlatformAnalyticsOverviewResponse)
def get_platform_analytics_overview(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("analytics:platform:read"))],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> PlatformAnalyticsOverviewResponse:
    return svc.get_platform_overview()


@admin_router.post(
    "/exports",
    response_model=ExportJobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_admin_export(
    payload: ExportCreateRequest,
    request: Request,
    auth: Annotated[
        AuthContext,
        Depends(require_admin_permission("exports:create", require_step_up_auth=True)),
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ExportJobResponse:
    job, download_url = svc.create_export_job(
        payload=payload,
        actor_user_id=auth.user.id,
        correlation_id=_cid(request),
        is_shop_scoped=False,
    )
    return ExportJobResponse(
        id=job.id,
        export_type=job.export_type,
        shop_id=job.shop_id,
        row_count=job.row_count,
        expires_at=job.expires_at,
        download_url=download_url,
        created_at=job.created_at,
    )


@admin_router.get("/exports/{export_id}/download")
def download_export(
    export_id: UUID,
    expires: int,
    token: str,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> Response:
    job = svc.download_export_job(
        export_id=export_id,
        expires=expires,
        token=token,
        actor_user_id=auth.user.id,
        correlation_id=_cid(request),
    )
    return Response(
        content=job.csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{job.export_type}-{job.id}.csv"'
        },
    )


@shop_analytics_router.get("/dashboard", response_model=ShopDashboardResponse)
def get_shop_dashboard(
    shop_id: UUID,
    _membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager"}))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
    period_start: date | None = None,
    period_end: date | None = None,
) -> ShopDashboardResponse:
    return svc.get_shop_dashboard(
        shop_id=shop_id, period_start=period_start, period_end=period_end
    )


@shop_analytics_router.get("/staff-performance", response_model=StaffPerformanceResponse)
def get_staff_performance(
    shop_id: UUID,
    _membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager"}))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> StaffPerformanceResponse:
    return svc.get_staff_performance(shop_id=shop_id)


@shop_analytics_router.get("/loyalty", response_model=ShopLoyaltyAnalyticsResponse)
def get_shop_loyalty_analytics(
    shop_id: UUID,
    _membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager"}))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ShopLoyaltyAnalyticsResponse:
    return svc.get_shop_loyalty_analytics(shop_id=shop_id)


@shop_analytics_router.post(
    "/exports",
    response_model=ExportJobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_shop_export(
    shop_id: UUID,
    payload: ExportCreateRequest,
    request: Request,
    membership: Annotated[
        ShopMembership, Depends(require_shop_membership({"owner", "manager"}))
    ],
    svc: Annotated[AdminAnalyticsService, Depends(get_admin_service)],
) -> ExportJobResponse:
    scoped_payload = ExportCreateRequest(
        export_type="shop_analytics" if payload.export_type != "bookings" else "bookings",
        shop_id=shop_id,
        reason=payload.reason,
    )
    job, download_url = svc.create_export_job(
        payload=scoped_payload,
        actor_user_id=membership.user_id,
        correlation_id=_cid(request),
        is_shop_scoped=True,
    )
    return ExportJobResponse(
        id=job.id,
        export_type=job.export_type,
        shop_id=job.shop_id,
        row_count=job.row_count,
        expires_at=job.expires_at,
        download_url=download_url,
        created_at=job.created_at,
    )


class FeatureFlagToggleRequest(BaseModel):
    """Request payload for runtime feature flag / kill-switch toggle."""

    enabled: bool


@admin_router.get("/ops/telemetry")
def get_ops_telemetry(
    _auth: Annotated[AuthContext, Depends(require_admin_permission("analytics:platform:read"))],
) -> dict[str, Any]:
    """Return production SLO metrics, domain KPIs, and active feature flag states."""
    return {
        "telemetry": get_metrics_registry().ops_snapshot(),
        "feature_flags": get_feature_flag_registry().snapshot(),
    }


@admin_router.post("/ops/feature-flags/{flag_name}")
def toggle_feature_flag(
    flag_name: str,
    payload: FeatureFlagToggleRequest,
    _auth: Annotated[
        AuthContext,
        Depends(require_admin_permission("ops:flags:write", require_step_up_auth=True)),
    ],
) -> dict[str, Any]:
    """Toggle a runtime feature flag or emergency kill-switch (requires MFA step-up)."""
    registry = get_feature_flag_registry()
    if flag_name not in registry.SUPPORTED_FLAGS:
        raise AppAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="FEATURE_FLAG_NOT_FOUND",
            message=f"Unknown feature flag: {flag_name}",
        )
    updated = registry.set_override(flag_name, payload.enabled)
    return {"flag_name": flag_name, "enabled": payload.enabled, "feature_flags": updated}
