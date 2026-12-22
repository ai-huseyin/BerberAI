# Threat Model — Barber Platform (Faz 15)

**Kapsam:** FastAPI Modular Monolith (`backend`), Next.js Admin Panel (`admin`), Flutter Mobil Uygulama (`mobile`), PostgreSQL + PostGIS, Redis ve Worker.

## 1. Varlıklar ve Güven Sınırları

- **Kimlik ve Oturumlar:** Telefon (E.164), OTP challenge, Argon2id şifre hash'i, HS256 access JWT, opaque refresh token, TOTP MFA.
- **Tenant & Yetki:** `users`, `platform_roles`, `shop_memberships` (`owner`, `manager`, `staff`).
- **Randevu & Ödeme:** `bookings`, `payments`, `payment_webhook_events`, `ledger_entries` (append-only), `payouts`, `refunds`.
- **Hassas Medya & Biyometri:** Mağaza medya yüklemeleri, AR Try-On kamera kareleri (varsayılan cihaz içi geçici bellek).

## 2. Tehdit Matrisi ve Kontroller

| Tehdit Kategorisi | Saldırı Vektörü | Etki | Mevcut Kontrol / Azaltma | Kanıt |
|---|---|---|---|---|
| **Hesap Ele Geçirme (ATO)** | OTP brute force, SMS bombing, refresh token çalınması | Kritik | `otp_max_attempts=5` kilitleme, `SlidingWindowRateLimiter`, `SmsAbuseMonitor` maliyet alarmı, refresh token rotation + reuse detection | `backend/app/modules/identity/`, `test_phase15_security.py` |
| **BOLA / IDOR** | Başka müşterinin randevu, ödeme veya yorum kaydına UUID ile erişim | Kritik | Her korumalı endpoint'te `user_id` sahiplik kontrolü; admin/shop ayrımı | `test_rbac_and_idor.py` |
| **Tenant Kaçışı (Cross-Tenant)** | Bir işletme üyesinin başka `shop_id` üzerindeki hizmet, mesai veya hakedişe erişmesi | Kritik | `ShopMembership` sunucu tarafı doğrulaması; client `shop_id`/`role` güvenilmez | `backend/app/modules/shops/permissions.py`, `test_rbac_and_idor.py` |
| **Booking Race / Double-Booking** | Eşzamanlı pik trafikte aynı berber ve zaman dilimine çift randevu | Yüksek | PostgreSQL transaction/lock + `Idempotency-Key` + `blocked_end_at >= end_at` constraint | `backend/app/modules/bookings/`, `test_booking_engine.py` |
| **Ödeme Webhook Sahteciliği & Replay** | Sahte webhook isteği, eski imza tekrar oynatma (replay), out-of-order event | Kritik | HMAC-SHA256 imza doğrulama, `payment_webhook_tolerance_seconds=300` replay penceresi, `event_id` idempotency, append-only `ledger_entries` | `backend/app/modules/payments/`, `test_payments_ledger.py` |
| **Dosya Yükleme Saldırıları** | MIME spoofing, polyglot dosya, oversized payload, zararlı içerik | Yüksek | Magic-byte / MIME doğrulama, boyut sınırı (`5MB`/`10MB`), malware scanner hook, EXIF/metadata temizliği | `backend/app/modules/shops/media.py`, `test_shop_media.py` |
| **Insider / Operasyonel Risk** | Süper admin yetki istismarı, loglarda OTP/IBAN/PAN/token sızıntısı | Yüksek | Step-up MFA (`step_up_ttl_seconds=600`), audit log, `PiiRedactingFilter` log temizliği, non-dev insecure secret boot engeli | `backend/app/core/observability.py`, `backend/app/core/config.py` |

## 3. Uyumluluk Referansları

- **API:** OWASP ASVS v4.0 (L2) & OWASP API Security Top 10 (API1 BOLA, API2 Broken Auth, API3 BOPLA, API4 Unrestricted Resource Consumption, API5 BFLA).
- **Mobil:** OWASP MASVS / MSTG (`mobile/test/secure_token_storage_test.dart`, `api_client_and_security_test.dart`).
