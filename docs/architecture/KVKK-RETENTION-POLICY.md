# KVKK Veri Saklama, Hesap Silme ve Anonimleştirme Politikası

Bu doküman, Barber Platform'da kullanıcı hesap silme taleplerinde kişisel verilerin silinmesi/anonimleştirilmesi ile yasal saklama zorunluluğu bulunan finansal ve operasyonel kayıtların ayrıştırılması politikasını tanımlar.

## 1. Kapsam ve İlkeler

- **Veri minimizasyonu:** Telefon numaraları ve kimlik sağlayıcı tanımlayıcıları (`user_identities`) HMAC-SHA256 özet (`identifier_hash`) ve maskelenmiş gösterim (`masked_identifier`) olarak tutulur; açık metin telefon veya parola saklanmaz.
- **Talep üzerine silme / anonimleştirme:** Kullanıcı `POST /api/v1/auth/account/delete-request` ile silme talebi başlatır ve `POST /api/v1/auth/account/delete-confirm/{request_id}` ile onaylar.

## 2. Kişisel Profilden Ayrıştırılan ve Silinen Veriler

Hesap silme işlemi tamamlandığında (`IdentityService.execute_account_deletion`) aşağıdaki işlemler atomik olarak uygulanır:

| Tablo / Veri | İşlem | Gerekçe |
|---|---|---|
| `users.display_name` | `"Deleted User <uuid-prefix>"` ile değiştirilir | Kişisel ad/kimlik bağının koparılması |
| `users.avatar_url` | `NULL` yapılır | Profil görseli bağının kaldırılması |
| `users.status`, `is_anonymized`, `anonymized_at`, `deleted_at` | `'deleted'`, `true`, UTC zaman damgası | KVKK silme/anonimleştirme denetim izi |
| `user_identities` | Kalıcı olarak silinir (`DELETE`) | Telefon/Google/Apple kimlik eşleşmesinin kaldırılması |
| `user_credentials` | Kalıcı olarak silinir (`DELETE`) | Argon2id parola özetinin kaldırılması |
| `mfa_enrollments` | Kalıcı olarak silinir (`DELETE`) | TOTP sırrı ve kurtarma kodlarının kaldırılması |
| `user_sessions` | Tüm aktif oturumlar `revoked_at` + `'account_deleted'` ile iptal edilir | Yetkisiz erişimin anında kesilmesi |

## 3. Yasal Saklama Zorunluluğu Olan Kayıtlar

Aşağıdaki kayıtlar vergi mevzuatı (VUK), Türk Ticaret Kanunu (TTK) ve platform güvenlik/uyuşmazlık denetimi gereği **silinmez**; ancak yukarıdaki anonimleştirme sayesinde gerçek kişinin kimliğiyle doğrudan eşleştirilemez hale gelir:

- `bookings`, `booking_items`: Randevu zamanı, hizmet tutarları ve durum geçmişi (işletme muhasebe ve kapasite kayıtları).
- `payments`, `refunds`, `ledger_entries`: Append-only finansal defter, kapora, komisyon ve iade kayıtları (10 yıl yasal saklama).
- `audit_logs`: Append-only güvenlik ve yönetim denetim kayıtları.
- `account_deletion_requests`: Silme talebinin zaman damgası ve tamamlanma durumu.
