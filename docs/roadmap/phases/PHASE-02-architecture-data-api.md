# Faz 02 — Mimari, veri modeli ve API sözleşmesi

**Amaç:** Çok işletmeli sistemi destekleyen güvenilir domain modeli, veri tabanı şeması ve API sözleşmesini oluşturmak.

- **Bağımlılıklar:** Faz 00–01
- **Bu fazın sınırı:** Modüler backend temel mimarisi, migration ve OpenAPI; iş akışları sonraki fazlarda tamamlanır.
- **Çıktılar:** ADR kayıtları; ER diagram; data dictionary; initial migrations; OpenAPI sözleşmesi

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Modüler monolit sınırlarını belirle: identity, shops, staff, catalog, scheduling, bookings, reviews, payments, notifications, loyalty, analytics, admin. (`ADR-0002`, `docs/architecture/MODULAR-MONOLITH.md`)
- [x] ER diyagramı ve veri sözlüğü hazırla; tablo ilişkileri, unique/check/foreign key ve silme politikalarını tanımla. (`docs/architecture/ER-DIAGRAM.md`, `docs/architecture/DATA-DICTIONARY.md`)
- [x] `users` ile `user_identities`, platform rolleri ve `shop_memberships` yapılarını ayır; çoklu rol/işletme üyeliğini destekle. (`backend/app/modules/identity/models.py`, `backend/app/modules/shops/models.py`)
- [x] İşletmeye ait verilerde `shop_id` kapsamını ve her sorguda tenant yetkilendirmesini tasarla. (`ADR-0002`, `backend/tests/test_schema_and_migrations.py`)
- [x] Önerilen tabloları değerlendir: shops, staff profiles, shop media, services, staff_services, working_hours, breaks, time_off, bookings, booking_items, reviews, moderation, notifications, payments, refunds, ledger, loyalty, audit_logs, consents. (`backend/alembic/versions/0001_initial_schema.py`)
- [x] Randevu ve ödeme için ayrı durum makineleri tasarla; fiyat/süre/komisyon için işlem anı snapshot alanlarını tanımla. (`docs/architecture/ER-DIAGRAM.md`, `bookings`/`booking_items`/`payments` modelleri)
- [x] Para değerlerinde numeric/decimal ve ISO para birimi kullan; floating point kullanma. (`NUMERIC(12,2)`, `MoneyAmount`, `test_money_columns_are_numeric_and_timestamps_are_timezone_aware`)
- [x] Tüm zamanları UTC sakla; işletmenin IANA timezone alanını tut ve kullanıcıya yerel saat göster. (`DateTime(timezone=True)`, `shops.timezone`, `bookings.shop_timezone`)
- [x] Konum sorguları için PostGIS, uygun geometry/geography türü ve mekânsal indeks kararını ADR ile yaz. (`ADR-0003`, `shops.location geography(Point, 4326)`, `ix_shops_location_gist`)
- [x] API hata zarfı, pagination, filtreleme, sıralama, versiyonlama, idempotency ve correlation ID standartlarını yaz. (`docs/architecture/API-STANDARDS.md`, `ADR-0004`, `backend/app/core/api_standards.py`)
- [x] OpenAPI sözleşmesini üret ve mobil/admin tip üretimi stratejisini belirle. (`docs/architecture/openapi.json`, `backend/scripts/export_openapi.py`, `ADR-0004`)
- [ ] Migration aracı kur; migration testlerini boş ve önceki sürümden yükseltilen test DB üzerinde çalıştır. (Alembic kuruldu ve offline PostgreSQL DDL testleri geçti; canlı PostgreSQL/PostGIS DB üzerinde çalıştırma Docker daemon kapalı olduğu için `NOT VERIFIED`.)
- [x] Append-only finansal hareketler ve önemli yönetici işlemleri için audit trail tasarla. (`ledger_entries`, `loyalty_transactions`, `audit_logs` + `prevent_append_only_mutation` trigger)
- [x] Kişisel verinin saklama amacı, erişim kapsamı ve silme/anonimleştirme yaşam döngüsünü veri sözlüğüne ekle. (`docs/architecture/DATA-DICTIONARY.md` Bölüm 3)

## Kabul kriterleri

- [x] ER diyagramı ve veri sözlüğü PRD ile tutarlı. (**PASS**)
- [x] tenant izolasyonu veri ve API tasarımında tanımlı. (**PASS**)
- [x] Para ve zaman tipleri doğru seçilmiş. (**PASS**)
- [ ] Migration boş veritabanında çalışıyor. (**NOT VERIFIED** — Offline SQL DDL doğrulandı; canlı PostgreSQL+PostGIS örneği lokalde çalışmadığı için `test_alembic_online_upgrade_downgrade_when_postgres_available` skip edildi.)
- [x] OpenAPI sözleşmesi ve API standartları mevcut. (**PASS**)

## Teslim edilecekler

- [x] ADR kayıtları (`ADR-0002`, `ADR-0003`, `ADR-0004`)
- [x] ER diagram (`docs/architecture/ER-DIAGRAM.md`)
- [x] data dictionary (`docs/architecture/DATA-DICTIONARY.md`)
- [x] initial migrations (`backend/alembic/versions/0001_initial_schema.py`)
- [x] OpenAPI sözleşmesi (`docs/architecture/openapi.json`)

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
