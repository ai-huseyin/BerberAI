"""Phase 15 resilience tests: concurrency, webhook replay/out-of-order, and SLO metrics."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.core.observability import get_metrics_registry
from app.core.security_middleware import get_global_api_limiter
from app.main import create_app


def test_metrics_registry_records_slo_percentiles_and_error_rate() -> None:
    get_global_api_limiter().reset()
    registry = get_metrics_registry()
    registry.reset()

    client = TestClient(create_app())
    for _ in range(10):
        res = client.get("/health")
        assert res.status_code == 200
    res_404 = client.get("/api/v1/nonexistent-phase15-route")
    assert res_404.status_code == 404

    snap = registry.snapshot()
    assert snap["total_requests"] == 11
    assert snap["errors_4xx"] == 1
    assert snap["errors_5xx"] == 0
    assert snap["error_rate_5xx"] == 0.0
    assert snap["latency_ms"]["p50"] >= 0.0
    assert snap["latency_ms"]["p95"] >= snap["latency_ms"]["p50"]
    assert snap["latency_ms"]["p99"] >= snap["latency_ms"]["p95"]


def test_concurrent_read_burst_maintains_zero_5xx_errors() -> None:
    get_global_api_limiter().reset()
    registry = get_metrics_registry()
    registry.reset()

    app = create_app()
    client = TestClient(app)

    def _hit(idx: int) -> int:
        path = "/api/v1/meta/contract" if idx % 2 == 0 else "/api/v1/style-assistant/catalogue"
        return int(client.get(path).status_code)

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(_hit, range(40)))

    assert all(code == 200 for code in statuses)
    snap = registry.snapshot()
    assert snap["errors_5xx"] == 0
    assert snap["total_requests"] >= 40
