# Gizlilik, KVKK, Hizmet Koşulları ve İptal/İade Paketi (Faz 16)

**Sürüm:** 1.0-beta | **Tarih:** 2026-12-22  
**Durum:** Taslak teknik uyum doğrulandı; canlıya çıkış öncesi harici hukuk/KVKK uzman onayı bekleniyor.

## 1. Veri Sorumlusu ve İletişim

- **Destek Adresi:** `destek@barberplatform.app`
- **KVKK Başvuru Adresi:** `kvkk@barberplatform.app`
- **Uygulama İçi Erişim:** `Profil / Rol -> Gizlilik, İzinler ve Destek` (`LegalAndSupportScreen`)

## 2. KVKK Aydınlatma ve Veri Akışı Eşleşmesi

| Veri Kategorisi | Amaç | Saklama / Güvenlik | Gerçek Kod / Tablo Eşleşmesi |
|---|---|---|---|
| Telefon & Kimlik | OTP giriş, oturum, çoklu rol bağlamı | HMAC-SHA256 özet + maskeli gösterim | `user_identities`, `user_sessions` |
| Randevu & Hizmet | Çakışmasız randevu, hatırlatma | İşletme kapasite ve denetim kaydı | `bookings`, `booking_items` |
| Ödeme & Kapora | Kapora tahsilatı, komisyon, iade | Append-only defter (VUK/TTK 10 yıl) | `payments`, `refunds`, `ledger_entries` |
| Konum | Yakın berber keşfi | Yalnız izin verildiğinde anlık sorgu; reddedilirse ilçe seçimi | `PermissionType.location` |
| Kamera / Görsel | Dükkan fotoğrafı, Stil Asistanı, AR | Ham biyometrik veri sunucuda saklanmaz | `PermissionType.camera`, `AR-TRY-ON-PRIVACY-AND-PERFORMANCE.md` |
| Bildirim | Randevu ve sıra güncellemeleri | Push token; reddedilirse uygulama içi takip | `PermissionType.notifications` |

## 3. Hesap Silme ve Anonimleştirme (KVKK Madde 7 / 11)

- Kullanıcı uygulama içinden `Hesabımı Sil (KVKK)` akışı (`POST /api/v1/auth/account/delete-request` -> `POST /api/v1/auth/account/delete-confirm/{request_id}`) ile hesabını silebilir.
- `users.display_name` anonimleştirilir, `user_identities`, `user_credentials`, `mfa_enrollments` silinir ve tüm aktif `user_sessions` iptal edilir (`docs/architecture/KVKK-RETENTION-POLICY.md`).
- Yasal zorunluluk kapsamındaki finansal defter kayıtları (`ledger_entries`) kimlikten ayrıştırılarak saklanır.

## 4. Hizmet Koşulları, İptal ve İade Politikası

- **Ücretsiz İptal Penceresi:** İşletme tarafından tanımlanan ücretsiz iptal süresi içinde yapılan iptallerde kapora tam iade edilir.
- **Geç İptal / No-Show:** İşletme politikasına göre kapora kesintisi veya güven skoru etkisi uygulanır.
- **UGC (Yorum ve Puan):** Küfür/hakaret/spam filtrelemesi, kullanıcı raporlama, engelleme, moderasyon incelemesi ve itiraz (appeal) süreçleri `reviews` modülü üzerinden yürütülür.
