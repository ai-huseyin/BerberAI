# Production Runbook: Erişim Yönetimi, Monitoring, Incident, KVKK & Sürekli İyileştirme (Faz 17)

**Tarih:** 2026-12-22  
**Durum:** Production Readiness Gate (Canlı işlemler için yetkili insan onayı zorunludur)

## 1. Production Erişim Yönetimi & Least Privilege
- **RBAC + MFA Zorunluluğu:** Tüm admin ve production erişimleri `backend/app/modules/admin/permissions.py` (`ADMIN_PERMISSION_MATRIX`) üzerinden least privilege ile sınırlandırılır; `MfaEnrollment.is_active` olmayan hesaplar reddedilir (`MFA_REQUIRED`).
- **Kısa Ömürlü Oturum & Step-Up:** Admin oturumları `ADMIN_SESSION_MAX_AGE_SECONDS` (3600 sn) ile sınırlıdır; kritik işlemler (`ops:flags:write`, `finance:reconciliation:write`, `finance:plans:write`) `STEP_UP_REQUIRED` (600 sn) gerektirir.
- **Acil Erişim (Break-Glass):**
  1. Yalnız iki yetkilinin (Primary On-Call + Engineering Lead) ortak onayıyla geçici break-glass erişimi açılır.
  2. Maksimum TTL 60 dakikadır; tüm komutlar `AuditLog` ve `X-Correlation-ID` ile kaydedilir.
  3. Olay sonrası 24 saat içinde şifre/token rotasyonu ve erişim iptali yapılır.
- **Periyodik Erişim Gözden Geçirme:** Her çeyrekte (90 gün) `platform_roles` ve bulut/DB IAM erişimleri gözden geçirilir; kullanılmayan yetkiler kaldırılır.

## 2. Monitoring, Sentetik Kontroller & Alarm Sorumluları
- **Telemetri Kaynağı:** `GET /api/v1/admin/ops/telemetry` (`MetricsRegistry.ops_snapshot()`) + `infra/monitoring/production-dashboard.json`.
- **İzlenen Metrikler:**
  - API `p95` (`< 250 ms`), `p99` (`< 600 ms`), `5xx` hata oranı (`< 0.5%`).
  - İş metrikleri: `booking_created`, `booking_conflict` (sıfır tolerans / P1), `booking_no_show`, `payment_success_rate`, `webhook_lag_p95_ms`, `notification_delivery_rate`, `queue_lag_seconds`.
- **Sentetik Health Check:** `backend/scripts/synthetic_health_check.py` (`/health`, `/ready`, `/api/v1/meta/contract`, `/api/v1/style-assistant/catalogue`, `/api/v1/ar-try-on/assets`) her 5 dakikada bir çalıştırılır.

| Alarm / Alan | Eşik | Birincil Sorumlu | Eskalasyon (15 dk) |
|---|---|---|---|
| API 5xx / Uptime / Latency | 5xx `> 1%` veya p95 `> 500 ms` | Backend On-Call | Platform Lead |
| Çift Rezervasyon (`booking_conflict >= 1`) | Anında SEV1 | Backend On-Call + DB Owner | CTO / Engineering Lead |
| Ödeme / Webhook / Mutabakat Farkı | `payment_success_rate < 98%` veya açık fark `> 0` | Finance Ops + Payments On-Call | Platform Owner (`PAYMENTS_LIVE_ENABLED=false`) |
| Bildirim / Kuyruk Gecikmesi | `queue_lag_seconds > 60` | Worker / Infra On-Call | Backend On-Call |
| SMS / API Abuse | `SmsAbuseMonitor` veya `429` spike | Security On-Call | Platform Owner |

## 3. Incident Severity, İletişim, Eskalasyon & Postmortem Şablonu
- **SEV1 (Kritik):** Çift rezervasyon, ödeme/ledger tutarsızlığı, tam kesinti, veri sızıntısı şüphesi -> İlk yanıt `< 10 dk`, 30 dk'da bir durum güncellemesi, müşteri bilgilendirmesi onaylı şablonla.
- **SEV2 (Yüksek):** Kısmi özellik bozulması (push/SMS gecikmesi, AI/AR hatası), p95 `> 500 ms` -> İlk yanıt `< 30 dk`, gerekirse feature flag kill-switch (`POST /api/v1/admin/ops/feature-flags/{flag_name}`).
- **SEV3 (Orta):** Tekil işletme/müşteri hatası, geçici yavaşlama -> İş saatleri içinde `< 4 saat`.
- **SEV4 (Düşük):** Kozmetik/raporlama hatası -> Planlı sprint.

### Blameless Postmortem Şablonu
1. **Olay Özeti & Etki:** Tarih, süre, SEV seviyesi, etkilenen kullanıcı/randevu sayısı.
2. **Zaman Çizelgesi (UTC):** Tespit -> Müdahale -> Kill-switch / Rollback -> Çözüm.
3. **Kök Neden (5-Whys):** Teknik ve süreç nedeni.
4. **Ne İyi Çalıştı / Nerede Zorlandık:** Gözlemlenebilirlik ve runbook değerlendirmesi.
5. **Aksiyon Maddeleri:** Sahip, hedef tarih ve doğrulama testi.

## 4. KVKK, Güvenlik Yamaları & Feature Flag Yönetimi
- **KVKK Süreci & SLA:** Hesap silme (`DELETE /api/v1/auth/me`) anında kuyruğa alınır, veri erişim (DSAR) ve düzeltme talepleri yasal azami 30 gün (iç hedef 7 iş günü) içinde `AuditLog` iziyle tamamlanır.
- **Güvenlik Yamaları & Dependency Güncelleme:** Haftalık `pip-audit` ve `npm audit`; Kritik CVSS `>= 9.0` yamaları 24 saat, Yüksek `7.0–8.9` 7 gün, Orta 30 gün içinde staging testinden sonra yayınlanır.
- **Feature Flag Kill-Switch:** Yeni/yüksek maliyetli özellikler (`ai_style_assistant`, `ar_try_on`, `waitlist_auto_offer`, `payments_live`) `FeatureFlagRegistry` ile kontrol edilir; hatalı özellik `503 FEATURE_DISABLED` ile anında kapatılır.

## 5. Geri Bildirim, Maliyet/Kapasite & Sürekli İyileştirme
- **Geri Bildirim & NLP İzleme:** `SupportTicket` ve `AbuseCase` itirazları haftalık etiketlenir; NLP yanlış pozitif/negatif oranı `> %5` olursa moderasyon eşiği gözden geçirilir.
- **Birim Maliyet & Kapasite:** İşlem başına SMS, PSP komisyonu (`%5` + `%2`), storage ve AI/AR maliyeti haftalık `PlatformAnalytics` üzerinden ölçülür; DB pool `> %75` veya p95 `> 200 ms` olduğunda kapasite artırılır.
- **Yeni İş Kuralı:** Her yeni özellik güvenlik, kullanıcı değeri, maliyet ve bakım yüküne göre puanlanır; uygulama için yeni `PHASE-XX-*.md` faz dosyası açılır.
