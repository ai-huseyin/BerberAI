# Yerel Geliştirme Kurulum Rehberi

Bu rehber yeni bir geliştiricinin Barber Platform çalışma alanını sıfırdan ayağa kaldırması için gereken adımları içerir.

## 1. Sabitlenmiş (Pinned) Araç Sürümleri

| Bileşen | Sürüm | Tanım Dosyası |
|---|---|---|
| Python | `3.12.8` | `.python-version`, `backend/pyproject.toml` |
| Node.js | `26.14.0` | `admin/.nvmrc`, `admin/package.json` |
| Flutter / Dart | Flutter `3.27.4` / Dart `>=3.6.0 <4.0.0` | `mobile/.fvmrc`, `mobile/pubspec.yaml` |
| PostgreSQL + PostGIS | `16` / `3.4` | `docker-compose.yml` |
| Redis | `7.4` | `docker-compose.yml` |

## 2. Ortam Değişkenlerini Hazırlama

Kök dizinde örnek dosyadan yerel `.env` oluşturun (`.env` Git'e girmez):

```powershell
Copy-Item .env.example .env
```

> **Uyarı:** `.env` içine asla gerçek üretim sırları veya canlı ödeme/SMS anahtarları yazmayın.

## 3. Yerel Altyapı Servislerini Başlatma (PostgreSQL/PostGIS & Redis)

Docker Desktop açıkken kök dizinde çalıştırın:

```powershell
docker compose up -d postgres redis
docker compose ps
```

Sağlık durumları `healthy` olduğunda PostgreSQL `localhost:5432`, Redis `localhost:6379` üzerinden erişilebilir olur. `infra/postgres/init.sql` ilk açılışta `postgis` eklentisini ve `barber_test` veritabanını hazırlar.

## 4. Backend Kurulumu ve Testler

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
pip install -e ".[dev]"
```

Yerel API sunucusunu başlatmak için:

```powershell
uvicorn app.main:app --reload --port 8000
```

Kalite kontrolleri ve unit testler:

```powershell
ruff format --check .
ruff check .
mypy app
pytest
```

Sentetik geliştirme verisi üretmek için (gerçek PII içermez):

```powershell
python scripts/seed_synthetic.py
```

## 5. Admin Paneli (Next.js) Kurulumu

```powershell
cd admin
npm install
npm run dev
```

Kalite kontrolleri:

```powershell
npm run lint
npm run typecheck
```

## 6. Mobil Uygulama (Flutter)

```powershell
cd mobile
flutter pub get
flutter test
```

## 7. Pre-commit Kurulumu

Kök dizinde pre-commit kancalarını etkinleştirin:

```powershell
pip install pre-commit
pre-commit install
pre-commit run --all-files
```
