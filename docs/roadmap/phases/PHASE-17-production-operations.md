# Faz 17 — Canlı işletim ve sürekli iyileştirme

**Amaç:** Canlı sistemin güvenli, izlenebilir ve maliyet açısından sürdürülebilir şekilde işletilmesini sağlamak.

- **Bağımlılıklar:** Faz 16 onaylı
- **Bu fazın sınırı:** Production operasyonu; canlı işlemler için yetkili insan onayı zorunlu.
- **Çıktılar:** Production runbooks; monitoring dashboards; incident reports; recurring restore/reconciliation schedule

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Production erişimlerini least privilege ve MFA ile sınırla; acil erişim ve erişim gözden geçirme prosedürü oluştur. (`docs/operations/PRODUCTION-RUNBOOK.md`, `backend/app/modules/admin/permissions.py`)
- [x] API p95/p99, hata oranı, booking conversion, booking conflict, no-show, ödeme başarısı, webhook lag, push/SMS teslimatı ve kuyruk gecikmesini izle. (`backend/app/core/observability.py`, `GET /api/v1/admin/ops/telemetry`, `infra/monitoring/production-dashboard.json`)
- [x] Kritik kullanıcı akışları için sentetik health check ve uptime alarmı kur. (`backend/scripts/synthetic_health_check.py`, `.github/workflows/ops-recurring-checks.yml`)
- [x] Incident severity, iletişim, eskalasyon, müşteri bilgilendirme ve postmortem şablonu hazırla. (`docs/operations/PRODUCTION-RUNBOOK.md`, `docs/operations/INCIDENT-DRILL-REPORT.md`)
- [ ] Yedek/restore ve felaket kurtarma tatbikatlarını düzenli yap; RPO/RTO kanıtlarını güncelle. (Takvim ve scriptler hazır; canlı PostgreSQL ortamında ilk restore tatbikatı **NOT VERIFIED**)
- [x] Ödeme sağlayıcısı reconciliation, refund, payout ve ledger farklarını periyodik denetle. (`backend/scripts/reconciliation_check.py`, `.github/workflows/ops-recurring-checks.yml`)
- [x] KVKK başvuruları, hesap silme, veri erişim talepleri ve saklama süresini tanımlı süreç/SLA ile yönet. (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [x] Güvenlik yamaları ve dependency güncellemelerini risk bazlı planla; staging testinden sonra yayınla. (`docs/operations/PRODUCTION-RUNBOOK.md`, `.github/workflows/ops-recurring-checks.yml`)
- [x] Feature flag ile yeni özellikleri kontrollü aç; hatalı özelliği kapatma provasını yap. (`backend/app/core/feature_flags.py`, `POST /api/v1/admin/ops/feature-flags/{flag_name}`, `test_phase17_production_ops.py`)
- [x] Kullanıcı ve işletme geri bildirimlerini sınıflandır; NLP yanlış pozitif/negatif ve moderasyon itirazlarını izle. (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [x] Altyapı, SMS, storage, PSP ve AI maliyetlerini kullanıcı/işlem başına ölç; kapasiteyi gerçek metriklerle büyüt. (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [x] Yeni özellikleri güvenlik, kullanıcı değeri, maliyet ve bakım yüküne göre sırala; yeni iş için yeni faz dosyası aç. (`docs/operations/PRODUCTION-RUNBOOK.md`)

## Kabul kriterleri

- [x] Runbook ve alarm sorumluları belirlenmiş. (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [ ] Incident tatbikatı ve restore tatbikatı yapılmış. (Kill-switch tatbikatı **PASS**; canlı PG restore tatbikatı **NOT VERIFIED**)
- [x] Finansal mutabakat düzenli raporlanıyor. (`backend/scripts/reconciliation_check.py`, `.github/workflows/ops-recurring-checks.yml`)
- [x] Gizlilik ve güvenlik talepleri izlenebilir süreçte yönetiliyor. (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [x] Kapasite ve maliyet kararları gerçek metriklere dayanıyor. (`docs/operations/PRODUCTION-RUNBOOK.md`, `GET /api/v1/admin/ops/telemetry`)

## Teslim edilecekler

- [x] Production runbooks (`docs/operations/PRODUCTION-RUNBOOK.md`)
- [x] monitoring dashboards (`infra/monitoring/production-dashboard.json`)
- [x] incident reports (`docs/operations/INCIDENT-DRILL-REPORT.md`)
- [x] recurring restore/reconciliation schedule (`.github/workflows/ops-recurring-checks.yml`)

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
