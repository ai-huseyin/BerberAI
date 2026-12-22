"""Synthetic health & critical-flow readiness check for Barber Platform (Phase 17)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from fastapi.testclient import TestClient

from app.main import app


def run_synthetic_checks(*, max_p95_ms: float = 250.0) -> dict[str, Any]:
    """Execute synthetic checks against /health, /ready, and /api/v1/meta/contract."""
    checks: list[dict[str, Any]] = []
    endpoints = [
        ("/health", 200),
        ("/ready", 200),
        ("/api/v1/meta/contract", 200),
        ("/api/v1/style-assistant/catalogue", 200),
        ("/api/v1/ar-try-on/assets", 200),
    ]
    all_ok = True
    with TestClient(app) as client:
        # Warm up ASGI lifespan/router before measuring per-endpoint latency
        client.get("/health")
        for path, expected_status in endpoints:
            start = time.perf_counter()
            resp = client.get(path)
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            ok = resp.status_code == expected_status and elapsed_ms <= max_p95_ms
            if not ok:
                all_ok = False
            checks.append(
                {
                    "path": path,
                    "status_code": resp.status_code,
                    "expected_status": expected_status,
                    "elapsed_ms": elapsed_ms,
                    "ok": ok,
                }
            )
    return {"overall_ok": all_ok, "max_p95_ms": max_p95_ms, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run synthetic health checks")
    parser.add_argument("--max-p95-ms", type=float, default=250.0)
    args = parser.parse_args()
    report = run_synthetic_checks(max_p95_ms=args.max_p95_ms)
    print(json.dumps(report, indent=2))
    return 0 if report["overall_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
