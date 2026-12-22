"""In-process ASGI peak-load benchmark runner for Phase 15 SLO verification."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.core.observability import get_metrics_registry
from app.core.security_middleware import get_global_api_limiter
from app.main import create_app


def run_benchmark(*, total_requests: int = 300, concurrency: int = 16) -> dict[str, object]:
    """Run concurrent HTTP requests against the FastAPI app and report SLO metrics."""
    limiter = get_global_api_limiter()
    limiter.reset()
    registry = get_metrics_registry()
    registry.reset()

    app = create_app()
    client = TestClient(app)

    routes = (
        "/health",
        "/ready",
        "/api/v1/meta/contract",
        "/api/v1/style-assistant/catalogue",
        "/api/v1/ar-try-on/assets",
    )

    def _worker(i: int) -> int:
        res = client.get(routes[i % len(routes)])
        return int(res.status_code)

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        statuses = list(pool.map(_worker, range(total_requests)))
    elapsed = time.perf_counter() - start

    snap = registry.snapshot()
    rps = round(total_requests / elapsed, 2) if elapsed > 0 else 0.0
    non_200 = sum(1 for s in statuses if s != 200)
    return {
        "total_requests": total_requests,
        "concurrency": concurrency,
        "elapsed_seconds": round(elapsed, 3),
        "throughput_rps": rps,
        "non_200_count": non_200,
        "metrics": snap,
    }


if __name__ == "__main__":
    result = run_benchmark()
    print(json.dumps(result, indent=2))
