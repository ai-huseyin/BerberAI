# Ortam Stratejisi (Development, Test, Staging, Production)

Platformda dört izole çalışma ortamı tanımlıdır. Hiçbir ortam başka bir ortamın veritabanını, Redis örneğini, imzalama anahtarını veya üçüncü parti API anahtarını paylaşmaz.

## Ortam Matrisi

| Özellik | `development` | `test` | `staging` | `production` |
|---|---|---|---|---|
| Amaç | Yerel geliştirme | Otomatik CI/yerel testler | Canlı öncesi doğrulama | Canlı son kullanıcı trafiği |
| PostgreSQL DB | `barber_dev` | `barber_test` | `barber_staging` | `barber_prod` (yönetilen) |
| Redis DB / İzolasyon | Yerel Redis DB `0` | Yerel/CI Redis DB `1` | Ayrı staging Redis | Ayrı prod Redis (TLS) |
| Secret Yönetimi | Yerel `.env` (git dışı) | CI ephemeral / test env | Secret Manager (staging) | Secret Manager (prod) |
| SMS / Ödeme Sağlayıcı | Mock / Sandbox | Mock | Sandbox / Test modu | Canlı (yalnız insan onayı ile) |
| Veri Politikası | Yalnızca sentetik seed | Yalnızca test fixture | Sentetik / anonim | Gerçek kullanıcı verisi |

## Konfigürasyon Güvenlik Kuralları

1. `backend/app/core/config.py` içinde `APP_ENV` yalnızca `development`, `test`, `staging` veya `production` değerlerini kabul eder.
2. `staging` ve `production` ortamlarında:
   - Varsayılan geliştirme anahtarları (`dev-only-...`, `change-me-...`) kabul edilmez; uygulama açılışta hata verip durur.
   - `DEBUG=true` yasaktır.
3. Gerçek kullanıcı veya üretim verisi hiçbir koşulda `development` veya `test` ortamına kopyalanmaz.
4. `.env` ve `.env.*` dosyaları (`.env.example` hariç) `.gitignore` ile Git dışında tutulur.
