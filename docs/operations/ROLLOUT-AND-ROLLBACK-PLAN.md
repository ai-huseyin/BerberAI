# Beta Dağıtım, Phased Rollout ve Rollback Planı (Faz 16)

**Tarih:** 2026-12-22

## 1. Staging ve Operasyonel Ön Kontrol Listesi

| Kontrol | Durum | Referans |
|---|---|---|
| Staging ortam izolasyonu ve placeholder secret koruması | **PASS** | `backend/app/core/config.py`, `test_phase16_release_gates.py` |
| Canlı ödeme kill-switch (`PAYMENTS_LIVE_ENABLED=false`) | **PASS** | `test_phase16_release_gates.py` |
| Global API rate limit & PII log temizliği | **PASS** | `backend/app/core/security_middleware.py`, `observability.py` |
| Şifreli PostgreSQL yedek/restore tatbikatı | **NOT VERIFIED** | Scriptler hazır (`infra/scripts/restore_drill.sh`), canlı staging DB tatbikatı bekliyor |
| Mobil imzalı Beta APK CI iş akışı | **PASS (CI Tanımı)** | `.github/workflows/mobile-beta-apk.yml` (gerçek APK üretimi CI runner üzerinde çalışacak) |

## 2. Kontrollü Beta Dağıtım Akışı

1. `.github/workflows/mobile-beta-apk.yml` üzerinden `staging` API URL'i ile imzalı `.apk` ve `SHA256SUMS.txt` üretilir.
2. İç test ekibi ve pilot işletmelere yalnızca SHA-256 doğrulamalı beta kanalı üzerinden dağıtılır.
3. Geri bildirimler ve crash/5xx metrikleri `X-Correlation-ID` ile takip edilir.

## 3. Aşamalı Yaygınlaştırma (Phased Rollout)

| Aşama | Hedef Kitle | Süre | Geçiş Koşulu |
|---|---|---|---|
| **Aşama 1: İç QA** | 5–10 iç test kullanıcısı | 3 gün | Kritik/yüksek hata = 0, cihaz kurulum/upgrade PASS |
| **Aşama 2: Kapalı Beta** | 2–3 pilot berber dükkanı, ~50 müşteri | 7 gün | Booking overlap = 0, 5xx < %0.5, hukuk/KVKK onayı |
| **Aşama 3: Sınırlı Production** | Trafiğin %10 -> %50 -> %100'ü (insan onayıyla) | 7–14 gün | SLO hedefleri karşılanıyor |

## 4. Otomatik / Manuel Geri Alma (Rollback) Eşikleri

Aşağıdaki eşiklerden **herhangi biri** aşılırsa rollout derhal durdurulur ve `docs/operations/INCIDENT-AND-ROLLBACK-RUNBOOK.md` uygulanır:

- **HTTP 5xx oranı:** 5 dakikalık pencerede `> %1.0`
- **API p95 gecikme:** `> 500 ms` (sürekli 10 dakika)
- **Çift rezervasyon / overlap:** `>= 1` olay (P1 acil durdurma)
- **Mobil crash-free oranı:** `< %99.0`
- **Ödeme webhook / ledger mutabakat hatası:** `> %2.0` veya tutarsız bakiye -> `PAYMENTS_LIVE_ENABLED=false`
