# Service Level Objectives (SLO) — Barber Platform

**Tarih:** 2026-12-22  
**Ölçüm Kaynağı:** `backend/app/core/observability.py` (`MetricsRegistry`), `ObservabilityMiddleware` (`X-Response-Time-Ms`), `infra/load/k6_booking_peak.js`

## 1. API ve Sistem SLO Hedefleri (Staging & Production)

| Metrik | Hedef (SLO) | Uyarı Eşiği (Alert) | Ölçüm Yöntemi |
|---|---|---|---|
| **API Okuma Gecikmesi (p95)** | `< 250 ms` | `> 200 ms` (5 dk) | `MetricsRegistry.snapshot()["latency_ms"]["p95"]` / OTel |
| **API Okuma/Yazma Gecikmesi (p99)** | `< 600 ms` | `> 500 ms` (5 dk) | `MetricsRegistry.snapshot()["latency_ms"]["p99"]` |
| **5xx Hata Oranı** | `< 0.5%` (`0.005`) | `> 1.0%` (2 dk) | `MetricsRegistry.snapshot()["error_rate_5xx"]` |
| **Throughput (Tek API Worker)** | `>= 150 req/s` | `< 100 req/s` (pik yükte) | `k6_booking_peak.js` / `load_test_runner.py` |
| **Booking Overlap / Duplicate Oranı** | `0` (Sıfır tolerans) | `>= 1` (Anında P1) | PostgreSQL constraint + ledger/booking audit |
| **Notification / Outbox Queue Lag** | `< 30 s` (p95) | `> 60 s` | `worker.py` döngü metriği |
| **DB Connection Pool Kullanımı** | `< 75%` | `> 85%` | PostgreSQL `pg_stat_activity` |
| **Redis Cache Hit Ratio** | `>= 90%` (oturum/rate-limit) | `< 80%` | Redis `INFO stats` |

## 2. Faz 15 Ölçülen Yerel Benchmark Özeti

- `backend/scripts/load_test_runner.py` (300 istek, 16 eşzamanlı iş parçacığı, bellek-içi ASGI):
  - **Throughput:** `180.38 req/s`
  - **p50:** `9.962 ms`
  - **p95:** `21.313 ms` (SLO `< 250 ms` -> **PASS**)
  - **p99:** `234.522 ms` (SLO `< 600 ms` -> **PASS**)
  - **5xx Hata Oranı:** `0.0` (SLO `< 0.5%` -> **PASS**)
