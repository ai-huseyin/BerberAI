"""FastAPI router for Phase 11 trust policies, disputes, exemptions, and loyalty."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.api_standards import get_correlation_id
from app.db.session import get_db_session
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.trust_loyalty.schemas import (
    CustomerExemptionCreateRequest,
    CustomerExemptionListResponse,
    CustomerExemptionResponse,
    CustomerTrustSummaryResponse,
    DepositEvaluationResponse,
    LoyaltyAccountListResponse,
    LoyaltyRedeemRequest,
    LoyaltyRedemptionResponse,
    LoyaltyRewardCreateRequest,
    LoyaltyRewardResponse,
    LoyaltySummaryResponse,
    ShopTrustPolicyResponse,
    ShopTrustPolicyUpdateRequest,
    TrustDisputeCreateRequest,
    TrustDisputeListResponse,
    TrustDisputeResolveRequest,
    TrustDisputeResponse,
)
from app.modules.trust_loyalty.service import TrustLoyaltyService

trust_loyalty_router = APIRouter(tags=["trust_loyalty"])


def get_trust_loyalty_service(
    db: Annotated[Session, Depends(get_db_session)],
) -> TrustLoyaltyService:
    return TrustLoyaltyService(db)


@trust_loyalty_router.get(
    "/shops/{shop_id}/policies/trust",
    response_model=ShopTrustPolicyResponse,
    summary="Get configurable cancellation, no-show, deposit, and loyalty policy for a shop",
)
def get_shop_trust_policy(
    shop_id: UUID,
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> ShopTrustPolicyResponse:
    return service.get_shop_policy(shop_id)


@trust_loyalty_router.put(
    "/shops/{shop_id}/policies/trust",
    response_model=ShopTrustPolicyResponse,
    summary="Update shop cancellation, no-show, deposit, and loyalty policy",
)
def update_shop_trust_policy(
    shop_id: UUID,
    payload: ShopTrustPolicyUpdateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> ShopTrustPolicyResponse:
    return service.upsert_shop_policy(
        shop_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.get(
    "/shops/{shop_id}/trust/deposit-evaluation",
    response_model=DepositEvaluationResponse,
    summary="Evaluate pre-booking deposit requirement for the authenticated customer",
)
def evaluate_deposit_requirement(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
    subtotal_amount: Annotated[Decimal | None, Query(ge=0)] = None,
) -> DepositEvaluationResponse:
    return service.evaluate_deposit_requirement(
        shop_id,
        auth.user.id,
        subtotal_amount=subtotal_amount,
    )


@trust_loyalty_router.get(
    "/shops/{shop_id}/trust/me",
    response_model=CustomerTrustSummaryResponse,
    summary="Get customer trust standing, plain-language rules, and active risk events",
)
def get_my_trust_summary(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> CustomerTrustSummaryResponse:
    return service.get_customer_trust_summary(shop_id, auth.user.id)


@trust_loyalty_router.post(
    "/trust/bookings/{booking_id}/no-show-dispute",
    response_model=TrustDisputeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a customer dispute against a booking no-show/risk event",
)
def create_booking_dispute(
    booking_id: UUID,
    payload: TrustDisputeCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> TrustDisputeResponse:
    return service.create_dispute_for_booking(
        booking_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.post(
    "/trust/risk-events/{risk_event_id}/dispute",
    response_model=TrustDisputeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a customer dispute against a specific risk event",
)
def create_risk_event_dispute(
    risk_event_id: UUID,
    payload: TrustDisputeCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> TrustDisputeResponse:
    return service.create_dispute_for_risk_event(
        risk_event_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.get(
    "/trust/disputes/me",
    response_model=TrustDisputeListResponse,
    summary="List customer's own trust disputes",
)
def list_my_disputes(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> TrustDisputeListResponse:
    return service.list_customer_disputes(auth.user.id)


@trust_loyalty_router.get(
    "/shops/{shop_id}/trust/disputes",
    response_model=TrustDisputeListResponse,
    summary="List trust disputes for a shop (shop manager/owner)",
)
def list_shop_disputes(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> TrustDisputeListResponse:
    return service.list_shop_disputes(shop_id, auth.user.id)


@trust_loyalty_router.post(
    "/trust/disputes/{dispute_id}/resolve",
    response_model=TrustDisputeResponse,
    summary="Resolve a customer trust dispute (upheld or rejected)",
)
def resolve_dispute(
    dispute_id: UUID,
    payload: TrustDisputeResolveRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> TrustDisputeResponse:
    return service.resolve_dispute(
        dispute_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.get(
    "/shops/{shop_id}/trust/exemptions",
    response_model=CustomerExemptionListResponse,
    summary="List deposit exemptions for a shop",
)
def list_shop_exemptions(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> CustomerExemptionListResponse:
    return service.list_exemptions(shop_id, auth.user.id)


@trust_loyalty_router.post(
    "/shops/{shop_id}/trust/exemptions",
    response_model=CustomerExemptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Grant a loyal/VIP customer deposit exemption",
)
def grant_shop_exemption(
    shop_id: UUID,
    payload: CustomerExemptionCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> CustomerExemptionResponse:
    return service.grant_exemption(
        shop_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.delete(
    "/shops/{shop_id}/trust/exemptions/{exemption_id}",
    response_model=CustomerExemptionResponse,
    summary="Revoke a customer deposit exemption",
)
def revoke_shop_exemption(
    shop_id: UUID,
    exemption_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> CustomerExemptionResponse:
    return service.revoke_exemption(
        shop_id,
        exemption_id,
        auth.user.id,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.get(
    "/trust/loyalty/me",
    response_model=LoyaltyAccountListResponse,
    summary="List all loyalty accounts for the authenticated customer",
)
def list_my_loyalty_accounts(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> LoyaltyAccountListResponse:
    return service.list_customer_loyalty_accounts(auth.user.id)


@trust_loyalty_router.get(
    "/shops/{shop_id}/loyalty/me",
    response_model=LoyaltySummaryResponse,
    summary="Get customer loyalty balance, ledger history, and rewards at a shop",
)
def get_my_shop_loyalty(
    shop_id: UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> LoyaltySummaryResponse:
    return service.get_customer_loyalty_summary(shop_id, auth.user.id)


@trust_loyalty_router.get(
    "/shops/{shop_id}/loyalty/rewards",
    response_model=list[LoyaltyRewardResponse],
    summary="List active loyalty rewards for a shop",
)
def list_shop_rewards(
    shop_id: UUID,
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> list[LoyaltyRewardResponse]:
    return service.list_rewards(shop_id)


@trust_loyalty_router.post(
    "/shops/{shop_id}/loyalty/rewards",
    response_model=LoyaltyRewardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a shop loyalty reward",
)
def create_shop_reward(
    shop_id: UUID,
    payload: LoyaltyRewardCreateRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> LoyaltyRewardResponse:
    return service.create_reward(
        shop_id,
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )


@trust_loyalty_router.post(
    "/trust/loyalty/redeem",
    response_model=LoyaltyRedemptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Atomically redeem a loyalty reward onto an active booking",
)
def redeem_loyalty_reward(
    payload: LoyaltyRedeemRequest,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[TrustLoyaltyService, Depends(get_trust_loyalty_service)],
) -> LoyaltyRedemptionResponse:
    return service.redeem_reward_for_booking(
        auth.user.id,
        payload,
        correlation_id=get_correlation_id(request),
    )
