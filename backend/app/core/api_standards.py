"""Shared API standards: correlation ID, error envelope, pagination, and money types."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_serializer
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

CORRELATION_ID_HEADER = "X-Correlation-ID"
IDEMPOTENCY_KEY_HEADER = "Idempotency-Key"


class ErrorDetail(BaseModel):
    """Single field or domain validation error detail."""

    field: str | None = None
    reason: str


class ErrorBody(BaseModel):
    """Structured error payload."""

    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ResponseMeta(BaseModel):
    """Standard metadata attached to API error envelopes."""

    request_id: str
    timestamp: datetime


class ErrorEnvelope(BaseModel):
    """Standardized error envelope returned for all 4xx/5xx responses."""

    error: ErrorBody
    meta: ResponseMeta


class PaginationMeta(BaseModel):
    """Page-based pagination metadata."""

    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    has_next: bool


class PaginatedResponse[T](BaseModel):
    """Standard paginated collection wrapper."""

    items: list[T]
    pagination: PaginationMeta


class MoneyAmount(BaseModel):
    """Exact decimal monetary representation with ISO-4217 currency."""

    model_config = ConfigDict(frozen=True)

    amount: Annotated[Decimal, Field(ge=Decimal("0.00"), decimal_places=2)]
    currency: str = Field(default="TRY", min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal) -> str:
        """Serialize money as fixed 2-decimal string to prevent float precision loss."""
        return f"{value:.2f}"


class AppAPIError(Exception):
    """Domain/API exception rendered via the standard ErrorEnvelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[ErrorDetail] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def get_correlation_id(request: Request) -> str:
    """Return the active correlation ID from request state."""
    cid = getattr(request.state, "correlation_id", None)
    if isinstance(cid, str) and cid:
        return cid
    return str(uuid4())


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Propagate or generate X-Correlation-ID on every HTTP request and response."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        raw_cid = request.headers.get(CORRELATION_ID_HEADER, "").strip()
        correlation_id = raw_cid[:128] if raw_cid else str(uuid4())
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers[CORRELATION_ID_HEADER] = correlation_id
        return response


def _build_error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    correlation_id = get_correlation_id(request)
    envelope = ErrorEnvelope(
        error=ErrorBody(code=code, message=message, details=details or []),
        meta=ResponseMeta(request_id=correlation_id, timestamp=datetime.now(UTC)),
    )
    response = JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
    )
    response.headers[CORRELATION_ID_HEADER] = correlation_id
    return response


def register_api_standards(app: FastAPI) -> None:
    """Attach correlation ID middleware and standard exception handlers to FastAPI."""
    app.add_middleware(CorrelationIdMiddleware)

    @app.exception_handler(AppAPIError)
    async def handle_app_api_error(request: Request, exc: AppAPIError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in err.get("loc", ())),
                reason=str(err.get("msg", "Invalid input")),
            )
            for err in exc.errors()
        ]
        return _build_error_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            429: "RATE_LIMIT_EXCEEDED",
            501: "NOT_IMPLEMENTED",
        }
        return _build_error_response(
            request=request,
            status_code=exc.status_code,
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
        )
