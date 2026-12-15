# ADR-0002: Modüler Monolit Alan Sınırları ve Tenant İzolasyonu

- Durum: Kabul
- Tarih: 2026-12-15
- Bağlam: Faz 02 kapsamında `identity, shops, staff, catalog, scheduling, bookings, reviews, payments, notifications, loyalty, analytics, admin` iş alanlarının kod tabanında net sınırlarla ayrılması ve çok işletmeli (multi-tenant) yapıda `shop_id` izolasyonunun garanti altına alınması gerekmektedir.
- Karar:
  - **12 İş Alanı ve `backend/app/modules/` Eşlemesi:**
    1. `identity`: Kullanıcılar (`users`), kimlik doğrulama yöntemleri (`user_identities`), platform rolleri (`platform_roles`), oturumlar, rıza kayıtları (`consents`).
    2. `shops` (+ `staff` alt alanı): İşletme profili (`shops`), işletme medyası (`shop_media`), işletme üyelikleri (`shop_memberships`), çalışan/berber profilleri (`staff_profiles`). `staff` iş alanı başlangıçta `shops` modülü içinde ayrı domain/servis sınırıyla yönetilir; büyüdüğünde ayrı modüle ayrıştırılabilir.
    3. `services` (`catalog` iş alanı): Hizmet kataloğu (`services`), çalışan-hizmet eşlemesi (`staff_services`), fiyat/süre/buffer kuralları.
    4. `scheduling`: Haftalık çalışma saatleri (`working_hours`), molalar (`breaks`), izin/tatil blokları (`time_off`) ve slot uygunluk motoru.
    5. `bookings`: Randevular (`bookings`), randevu hizmet kalemleri (`booking_items`), durum makinesi ve çakışmasız rezervasyon kilidi.
    6. `reviews`: Müşteri yorumları (`reviews`) ve moderasyon kayıtları (`review_moderations`).
    7. `notifications`: Bildirim kuyruğu/geçmişi (`notifications`) ve bekleme listesi (`waitlist_entries` — Faz 09).
    8. `payments`: Ödeme işlemleri (`payments`), iadeler (`refunds`) ve append-only çift kayıtlı defter (`ledger_entries`).
    9. `trust_loyalty` (`loyalty` iş alanı): Sadakat hesapları (`loyalty_accounts`), sadakat hareketleri (`loyalty_transactions`) ve no-show/güven kuralları.
    10. `admin` (+ `analytics` alt alanı): Süper admin işlemleri, denetim kayıtları (`audit_logs`) ve salt-okunur analitik projeksiyonlar (`analytics`).
  - **Modüller Arası İletişim Kuralı:** Modüller başka modüllerin SQLAlchemy modellerine/tablolarına doğrudan `JOIN` veya sorgu atmaz; yalnızca hedef modülün açık Python servis arayüzü (`service.py` / `contracts.py`) üzerinden veri alır. Yabancı anahtarlar (FK) veri bütünlüğü için veritabanı katmanında korunur.
  - **Tenant (`shop_id`) İzolasyonu:** İşletmeye ait tüm tablolarda (`shop_memberships`, `staff_profiles`, `shop_media`, `services`, `staff_services`, `working_hours`, `breaks`, `time_off`, `bookings`, `reviews`, `payments`, `ledger_entries`, `loyalty_accounts`) `shop_id` zorunlu sütundur. Her işletme-kapsamlı API isteği, sunucu tarafında `user_id` + aktif `shop_id` üzerinden `shop_memberships` yetkisini doğrulamadan veri döndürmez.
- Alternatifler:
  - *12 ayrı mikroservis:* Faz 02–09 aşamasında dağıtık transaction ve operasyonel yükü gereksiz artırır (ADR-0001).
  - *PostgreSQL Schema-per-tenant:* Binlerce berber salonu için migration ve bağlantı havuzu yönetimini zorlaştırır; paylaşımlı şemada `shop_id` + indeksleme + uygulama/RLS politikası daha ölçeklenebilirdir.
- Gerekçe:
  - Modüler monolit tek veritabanında ACID garantisi (özellikle randevu + ödeme + ledger) sağlarken domain sınırlarını temiz tutar.
- Sonuçlar:
  - **Bakım:** Yeni geliştiriciler her domain'in sorumluluğunu `backend/app/modules/*` altında doğrudan görür.
  - **Güvenlik:** İstemciden gelen `shop_id`, `role`, `price`, `duration` değerlerine asla güvenilmez; sunucu üyelik ve katalog üzerinden doğrular.
- Gözden geçirme tetikleyicisi:
  - `staff` veya `analytics` modüllerinin bağımsız ekip/ölçek gereksinimi doğduğunda `backend/app/modules/` altında ayrı paketlere bölünmesi.
