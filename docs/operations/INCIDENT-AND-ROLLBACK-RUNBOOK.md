# Incident, Feature Flag & Rollback Runbook (Faz 15)

**Tarih:** 2026-12-22

## 1. Acil Durum Feature Flag / Kill-Switch Kontrolleri

`backend/app/core/config.py` üzerinden ortam değişkenleriyle anında kapatılabilen kritik anahtarlar:
- `PAYMENTS_LIVE_ENABLED=false`: Canlı ödeme tahsilatını durdurur (yalnız production'da onay token'ı ile açılır).
- `API_RATE_LIMIT_ENABLED=true` / `API_RATE_LIMIT_PER_MINUTE`: Trafik saldırısı altında global API hız sınırını sıkılaştırmak için kullanılır.
- `SMS_ABUSE_THRESHOLD_PER_HOUR`: OTP SMS maliyet anomalisi alarm eşiğini düşürmek için kullanılır.

## 2. Uygulama Rollback Prosedürü

1. **Trafik Kesme / Önceki İmaj:** Son çalışan container imaj tag'ine (`git rev-parse --short HEAD`) geri dön ve sağlık kontrolünü (`/health`, `/ready`) doğrula.
2. **Veritabanı Migration Kuralı (Expand / Contract):**
   - Yeni sütun/tablo eklemeleri her zaman geriye uyumlu (nullable veya default değerli) yapılır (**Expand**).
   - Eski uygulama sürümü kapatılmadan sütun/tablo silinmez (**Contract**).
   - Acil rollback sırasında veri kaybı riski varsa `alembic downgrade` yerine forward-fix tercih edilir; yıkıcı migration insan onayı olmadan çalıştırılmaz.
3. **Ödeme & Randevu Bütünlüğü:**
   - Rollback sonrası `ledger_entries` append-only mutabakatı ve `payment_webhook_events` kuyruğu kontrol edilir.

## 3. Olay Müdahale Akışı (Incident Response)

1. **Tespit & Sınıflandırma (P1/P2):** `MetricsRegistry` 5xx artışı (`>1%`), `SmsAbuseMonitor` alarmı veya booking overlap tespiti -> P1.
2. **İzolasyon:** İlgili IP/hesap/oturumun iptali, `API_RATE_LIMIT_PER_MINUTE` sıkılaştırması veya `PAYMENTS_LIVE_ENABLED=false`.
3. **Kök Neden & Postmortem:** `X-Correlation-ID` üzerinden PII-temiz (`PiiRedactingFilter`) logların incelenmesi ve bulgu kaydının güncellenmesi.

## 4. Tatbikat Durumu

- Runbook adımları ve konfigürasyon anahtarları doğrulandı; canlı staging rollback tatbikatı Faz 16 beta ortamında uygulanacaktır (**NOT VERIFIED**).
