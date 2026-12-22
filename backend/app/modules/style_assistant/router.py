"""FastAPI router for Phase 13 AI Style Assistant endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.feature_flags import require_feature_flag
from app.modules.identity.dependencies import AuthContext, get_auth_context
from app.modules.style_assistant.schemas import (
    StyleCatalogueResponse,
    StyleFeedbackRequest,
    StyleFeedbackResponse,
    StyleQualityMetricsResponse,
    StyleRecommendationRequest,
    StyleRecommendationResponse,
)
from app.modules.style_assistant.service import StyleAssistantService

style_assistant_router = APIRouter(
    prefix="/style-assistant",
    tags=["style-assistant"],
    dependencies=[Depends(require_feature_flag("ai_style_assistant"))],
)


def get_style_assistant_service() -> StyleAssistantService:
    return StyleAssistantService()


@style_assistant_router.get(
    "/catalogue",
    response_model=StyleCatalogueResponse,
    summary="List curated hair style catalogue with privacy and limitation notice",
)
def get_style_catalogue(
    service: Annotated[StyleAssistantService, Depends(get_style_assistant_service)],
) -> StyleCatalogueResponse:
    return service.get_catalogue()


@style_assistant_router.post(
    "/recommendations",
    response_model=StyleRecommendationResponse,
    summary="Compute stateless advisory hair style recommendations from manual preferences",
)
def recommend_styles(
    payload: StyleRecommendationRequest,
    service: Annotated[StyleAssistantService, Depends(get_style_assistant_service)],
) -> StyleRecommendationResponse:
    return service.recommend_manual(payload)


@style_assistant_router.post(
    "/feedback",
    status_code=status.HTTP_201_CREATED,
    response_model=StyleFeedbackResponse,
    summary="Record non-PII style recommendation quality feedback",
)
def record_style_feedback(
    payload: StyleFeedbackRequest,
    _auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[StyleAssistantService, Depends(get_style_assistant_service)],
) -> StyleFeedbackResponse:
    return service.record_feedback(payload)


@style_assistant_router.get(
    "/quality-metrics",
    response_model=StyleQualityMetricsResponse,
    summary="Return aggregate non-PII quality and error metrics for style recommendations",
)
def get_style_quality_metrics(
    service: Annotated[StyleAssistantService, Depends(get_style_assistant_service)],
) -> StyleQualityMetricsResponse:
    return service.get_quality_metrics()
