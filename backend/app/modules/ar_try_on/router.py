"""FastAPI router for Phase 14 AR Hair Try-On endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.feature_flags import require_feature_flag
from app.modules.ar_try_on.schemas import (
    ArAssetCatalogueResponse,
    ArCompatibilityCheckRequest,
    ArCompatibilityCheckResponse,
    ArPerformanceReportResponse,
    ArTelemetryRequest,
    ArTelemetryResponse,
    SupportedDeviceMatrixResponse,
)
from app.modules.ar_try_on.service import ArTryOnService
from app.modules.identity.dependencies import AuthContext, get_auth_context

ar_try_on_router = APIRouter(
    prefix="/ar-try-on",
    tags=["ar-try-on"],
    dependencies=[Depends(require_feature_flag("ar_try_on"))],
)


def get_ar_try_on_service() -> ArTryOnService:
    return ArTryOnService()


@ar_try_on_router.get(
    "/assets",
    response_model=ArAssetCatalogueResponse,
    summary="List license-verified AR hair overlay assets linked to style catalogue",
)
def get_ar_assets(
    service: Annotated[ArTryOnService, Depends(get_ar_try_on_service)],
) -> ArAssetCatalogueResponse:
    return service.get_assets()


@ar_try_on_router.get(
    "/device-matrix",
    response_model=SupportedDeviceMatrixResponse,
    summary="Return supported-device matrix and AR privacy notice",
)
def get_supported_device_matrix(
    service: Annotated[ArTryOnService, Depends(get_ar_try_on_service)],
) -> SupportedDeviceMatrixResponse:
    return service.get_device_matrix()


@ar_try_on_router.post(
    "/compatibility",
    response_model=ArCompatibilityCheckResponse,
    summary="Evaluate device and runtime conditions for live AR vs static fallback",
)
def evaluate_ar_compatibility(
    payload: ArCompatibilityCheckRequest,
    service: Annotated[ArTryOnService, Depends(get_ar_try_on_service)],
) -> ArCompatibilityCheckResponse:
    return service.evaluate_compatibility(payload)


@ar_try_on_router.post(
    "/telemetry",
    status_code=status.HTTP_201_CREATED,
    response_model=ArTelemetryResponse,
    summary="Record non-PII AR FPS, latency, battery and fallback telemetry",
)
def record_ar_telemetry(
    payload: ArTelemetryRequest,
    _auth: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[ArTryOnService, Depends(get_ar_try_on_service)],
) -> ArTelemetryResponse:
    return service.record_telemetry(payload)


@ar_try_on_router.get(
    "/performance-report",
    response_model=ArPerformanceReportResponse,
    summary="Return aggregate AR FPS, latency, battery and fallback performance report",
)
def get_ar_performance_report(
    service: Annotated[ArTryOnService, Depends(get_ar_try_on_service)],
) -> ArPerformanceReportResponse:
    return service.get_performance_report()
