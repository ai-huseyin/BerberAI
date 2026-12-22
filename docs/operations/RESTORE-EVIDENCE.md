# Backup, PITR & Restore Drill Evidence (Faz 15)

**Tarih:** 2026-12-22

## 1. RPO / RTO Hedefleri

| Ortam | Yedekleme Stratejisi | Şifreleme | RPO Hedefi | RTO Hedefi |
|---|---|---|---|---|
| **Staging** | Günlük `pg_dump --format=custom` + WAL arşivi | GPG AES-256 (`BACKUP_PASSPHRASE_FILE`) + SHA-256 | `<= 24 saat` | `<= 60 dakika` |
| **Production** | Yönetilen PostgreSQL otomatik snapshot + sürekli WAL (PITR) + günlük şifreli off-site `pg_dump` | KMS / AES-256 + SHA-256 bütünlük doğrulaması | `<= 5 dakika` (PITR) | `<= 30 dakika` |

## 2. Otomasyon Scriptleri

- **Yedek Alma:** `infra/scripts/backup_postgres.sh`
  - `pg_dump --format=custom` ile yedek alır, AES-256 GPG ile şifreler, ham `.dump` dosyasını siler ve `.sha256` üretir.
- **Geri Yükleme Tatbikatı:** `infra/scripts/restore_drill.sh`
  - `.sha256` bütünlük kontrolü yapar, izole hedef veritabanına (`TARGET_DATABASE_URL`, asla production değil) `pg_restore` uygular, ardından `PostGIS_Version()`, `alembic_version`, `users` ve `bookings` satır sayılarını doğrular.

## 3. Tatbikat Durumu & Tekrarlayan Takvim

- Scriptler oluşturuldu ve gözden geçirildi; `.github/workflows/ops-recurring-checks.yml` üzerinden günlük (`0 3 * * *`) `bash -n` sözdizimi, sentetik kontrol, mutabakat ve `pip-audit` çalıştırılması planlandı.
- Yerel Windows ortamında canlı PostgreSQL konteyneri çalıştırılmadığı için uçtan uca canlı `pg_dump` / `pg_restore` çalıştırması **NOT VERIFIED** olarak işaretlenmiştir; staging PostgreSQL ortamında ilk restore tatbikatı yapılarak çıktı bu dosyaya eklenecektir.
