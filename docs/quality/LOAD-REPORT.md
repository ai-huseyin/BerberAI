# Load & Query Performance Report (Faz 15)

**Tarih:** 2026-12-22

## 1. ASGI Pik Yük Testi (`backend/scripts/load_test_runner.py`)

- **Komut:** `.\.venv\Scripts\python.exe scripts\load_test_runner.py`
- **Parametreler:** `total_requests=300`, `concurrency=16`
- **Uç Noktalar:** `/health`, `/ready`, `/api/v1/meta/contract`, `/api/v1/style-assistant/catalogue`, `/api/v1/ar-try-on/assets`
- **Gerçek Ölçülen Sonuçlar:**
  - `elapsed_seconds`: `1.663 s`
  - `throughput_rps`: `180.38 req/s`
  - `non_200_count`: `0`
  - `errors_5xx`: `0` (`error_rate_5xx: 0.0`)
  - `latency_ms.p50`: `9.962 ms`
  - `latency_ms.p95`: `21.313 ms`
  - `latency_ms.p99`: `234.522 ms`

## 2. Staging / Pre-Prod k6 Senaryosu

- **Dosya:** `infra/load/k6_booking_peak.js`
- **Profil:** 50 -> 200 VU ramp-up, `p(95)<300ms`, `p(99)<700ms`, `http_req_failed<0.01`.
- **Durum:** Senaryo dosyası hazır; canlı staging ortamı üzerinde çalıştırılması **NOT VERIFIED** (Faz 16 öncesi staging smoke sırasında koşturulacak).

## 3. Veritabanı İndeks & Sorgu Planı İncelemesi (PostGIS, Booking, Dashboard)

Kod ve migration incelemesinde aşağıdaki indekslerin tanımlı olduğu doğrulanmıştır:
- **PostGIS & Mağaza Arama (`backend/app/modules/shops/models.py`):**
  - `ix_shops_location_gist` (`GIST (location)`) — `ST_DWithin` / yarıçap aramaları için.
  - `ix_shops_city_district_status` (`(city, district, approval_status)`) — şehir/ilçe filtreli listeleme için.
- **Randevu Çakışma & Müsaitlik (`backend/app/modules/bookings/models.py`):**
  - `ix_bookings_staff_status_start` (`(staff_profile_id, status, start_at)`) — çalışan takvimi ve slot uygunluk taraması için.
  - `ix_bookings_shop_start` (`(shop_id, start_at)`) — işletme günlük ajandası için.
  - `ix_bookings_customer_start` (`(customer_user_id, start_at)`) — müşteri randevu geçmişi için.
- **Not:** Yerel ortamda canlı PostgreSQL konteyneri ayağa kaldırılmadığı için canlı `EXPLAIN (ANALYZE, BUFFERS)` çıktısı alınmamıştır (**NOT VERIFIED**); staging PostgreSQL kurulumunda `EXPLAIN ANALYZE` ile indeks kullanımı doğrulanacaktır.
