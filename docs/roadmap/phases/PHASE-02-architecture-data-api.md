# Faz 02 — Mimari, veri modeli ve API sözleşmesi

**Amaç:** Çok işletmeli sistemi destekleyen güvenilir domain modeli, veri tabanı şeması ve API sözleşmesini oluşturmak.

- **Bağımlılıklar:** Faz 00–01
- **Bu fazın sınırı:** Modüler backend temel mimarisi, migration ve OpenAPI; iş akışları sonraki fazlarda tamamlanır.
- **Çıktılar:** ADR kayıtları; ER diagram; data dictionary; initial migrations; OpenAPI sözleşmesi

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Modüler monolit sınırlarını belirle: identity, shops, staff, catalog, scheduling, bookings, reviews, payments, notifications, loyalty, analytics, admin.
- [ ] ER diyagramı ve veri sözlüğü hazırla; tablo ilişkileri, unique/check/foreign key ve silme politikalarını tanımla.
- [ ] `users` ile `user_identities`, platform rolleri ve `shop_memberships` yapılarını ayır; çoklu rol/işletme üyeliğini destekle.
- [ ] İşletmeye ait verilerde `shop_id` kapsamını ve her sorguda tenant yetkilendirmesini tasarla.
- [ ] Önerilen tabloları değerlendir: shops, staff profiles, shop media, services, staff_services, working_hours, breaks, time_off, bookings, booking_items, reviews, moderation, notifications, payments, refunds, ledger, loyalty, audit_logs, consents.
- [ ] Randevu ve ödeme için ayrı durum makineleri tasarla; fiyat/süre/komisyon için işlem anı snapshot alanlarını tanımla.
- [ ] Para değerlerinde numeric/decimal ve ISO para birimi kullan; floating point kullanma.
- [ ] Tüm zamanları UTC sakla; işletmenin IANA timezone alanını tut ve kullanıcıya yerel saat göster.
- [ ] Konum sorguları için PostGIS, uygun geometry/geography türü ve mekânsal indeks kararını ADR ile yaz.
- [ ] API hata zarfı, pagination, filtreleme, sıralama, versiyonlama, idempotency ve correlation ID standartlarını yaz.
- [ ] OpenAPI sözleşmesini üret ve mobil/admin tip üretimi stratejisini belirle.
- [ ] Migration aracı kur; migration testlerini boş ve önceki sürümden yükseltilen test DB üzerinde çalıştır.
- [ ] Append-only finansal hareketler ve önemli yönetici işlemleri için audit trail tasarla.
- [ ] Kişisel verinin saklama amacı, erişim kapsamı ve silme/anonimleştirme yaşam döngüsünü veri sözlüğüne ekle.

## Kabul kriterleri

- [ ] ER diyagramı ve veri sözlüğü PRD ile tutarlı.
- [ ] tenant izolasyonu veri ve API tasarımında tanımlı.
- [ ] Para ve zaman tipleri doğru seçilmiş.
- [ ] Migration boş veritabanında çalışıyor.
- [ ] OpenAPI sözleşmesi ve API standartları mevcut.

## Teslim edilecekler

- [ ] ADR kayıtları
- [ ] ER diagram
- [ ] data dictionary
- [ ] initial migrations
- [ ] OpenAPI sözleşmesi

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
