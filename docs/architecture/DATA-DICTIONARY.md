# Barber Platform — Veri Sözlüğü (Data Dictionary)

Bu doküman Faz 02 kapsamında tanımlanan tüm PostgreSQL/PostGIS tablolarını, sütun tiplerini, kısıtları, silme politikalarını, finansal/denetim değişmezlik kurallarını ve KVKK/kişisel veri yaşam döngüsünü içerir.

## 1. Genel Veri İlkeleri

- **Birincil Anahtarlar:** Tüm tablolarda `UUID` (`uuid_generate_v4()` / uygulama üretimi UUIDv4) kullanılır; tahmin edilebilir artan ID'ler dışa açılmaz.
- **Zaman Damgaları:** Tüm tarih/saat sütunları `TIMESTAMPTZ` (UTC) olarak saklanır. İşletmenin yerel saat dilimi `shops.timezone` (IANA, ör. `Europe/Istanbul`) alanında tutulur ve `bookings.shop_timezone` ile işlem anında kopyalanır.
- **Para Değerleri:** Tüm parasal alanlar `NUMERIC(12, 2)` ve `currency CHAR(3)` (ISO-4217, varsayılan `TRY`) olarak tanımlanır; `FLOAT`/`DOUBLE` kesinlikle kullanılmaz.
- **Tenant İzolasyonu:** İşletmeye ait her tabloda `shop_id UUID NOT NULL REFERENCES shops(id)` bulunur.
- **Append-Only Tablolar:** `ledger_entries`, `loyalty_transactions` ve `audit_logs` tablolarında `UPDATE` ve `DELETE` yasaktır (hem uygulama katmanında hem PostgreSQL trigger'ı ile engellenir).

---

## 2. Tablo Tanımları

### 2.1 Kimlik ve Rıza (`identity`)

| Tablo | Sütun | Tip | Kısıt / Varsayılan | Açıklama |
|---|---|---|---|---|
| `users` | `id` | `UUID` | `PK` | Tekil kullanıcı hesabı |
| `users` | `display_name` | `VARCHAR(120)` | `NOT NULL` | Kullanıcının görünen adı |
| `users` | `avatar_url` | `VARCHAR(512)` | `NULL` | Profil görseli anahtarı/URL |
| `users` | `status` | `VARCHAR(24)` | `NOT NULL DEFAULT 'active'` | `active`, `suspended`, `deleted` |
| `users` | `is_anonymized` | `BOOLEAN` | `NOT NULL DEFAULT false` | KVKK anonimleştirme bayrağı |
| `users` | `anonymized_at` | `TIMESTAMPTZ` | `NULL` | Anonimleştirme zamanı (UTC) |
| `users` | `created_at`, `updated_at`, `deleted_at` | `TIMESTAMPTZ` | `NOT NULL` / `NULL` | Yaşam döngüsü zaman damgaları |
| `user_identities` | `id` | `UUID` | `PK` | Giriş yöntemi kaydı |
| `user_identities` | `user_id` | `UUID` | `FK -> users(id) ON DELETE CASCADE` | Bağlı kullanıcı |
| `user_identities` | `provider` | `VARCHAR(32)` | `NOT NULL` | `phone_otp`, `apple`, `google` |
| `user_identities` | `identifier_hash` | `VARCHAR(128)` | `NOT NULL` | HMAC-SHA256 hashlenmiş telefon/kimlik (`UNIQUE(provider, identifier_hash)`) |
| `user_identities` | `masked_identifier` | `VARCHAR(64)` | `NOT NULL` | Maskeli gösterim (ör. `+90555***1234`) |
| `user_identities` | `verified_at` | `TIMESTAMPTZ` | `NULL` | Doğrulama zamanı |
| `platform_roles` | `id` | `UUID` | `PK` | Platform geneli yetki kaydı |
| `platform_roles` | `user_id` | `UUID` | `FK -> users(id) ON DELETE CASCADE` | Kullanıcı |
| `platform_roles` | `role` | `VARCHAR(32)` | `NOT NULL` | `platform_admin`, `moderator`, `support` |
| `platform_roles` | `granted_by` | `UUID` | `FK -> users(id) ON DELETE SET NULL` | Yetkiyi veren admin |
| `platform_roles` | `created_at`, `revoked_at` | `TIMESTAMPTZ` | `NOT NULL` / `NULL` | Geçerlilik aralığı |
| `consents` | `id` | `UUID` | `PK` | KVKK / sözleşme rıza kaydı |
| `consents` | `user_id` | `UUID` | `FK -> users(id) ON DELETE CASCADE` | Kullanıcı |
| `consents` | `consent_type` | `VARCHAR(48)` | `NOT NULL` | `kvkk_privacy`, `terms_of_service`, `marketing_sms`, `marketing_push` |
| `consents` | `version` | `VARCHAR(32)` | `NOT NULL` | Metin sürümü (ör. `v1.0`) |
| `consents` | `granted` | `BOOLEAN` | `NOT NULL` | Onay durumu |
| `consents` | `ip_hash` | `VARCHAR(128)` | `NULL` | Hashlenmiş istemci IP |
| `consents` | `granted_at`, `revoked_at` | `TIMESTAMPTZ` | `NOT NULL` / `NULL` | Rıza zamanı |

### 2.2 İşletme ve Personel (`shops` / `staff`)

| Tablo | Sütun | Tip | Kısıt / Varsayılan | Açıklama |
|---|---|---|---|---|
| `shops` | `id` | `UUID` | `PK` | İşletme / salon kimliği |
| `shops` | `owner_user_id` | `UUID` | `FK -> users(id) ON DELETE RESTRICT` | İşletme sahibi |
| `shops` | `name` | `VARCHAR(160)` | `NOT NULL` | Salon adı |
| `shops` | `slug` | `VARCHAR(180)` | `NOT NULL UNIQUE` | URL kısa adı |
| `shops` | `business_model` | `VARCHAR(24)` | `NOT NULL DEFAULT 'single_cashier'` | `single_cashier`, `chair_rental` |
| `shops` | `approval_status` | `VARCHAR(24)` | `NOT NULL DEFAULT 'pending_review'` | `pending_review`, `approved`, `rejected`, `suspended` |
| `shops` | `booking_approval_mode` | `VARCHAR(16)` | `NOT NULL DEFAULT 'auto'` | `auto`, `manual` |
| `shops` | `timezone` | `VARCHAR(64)` | `NOT NULL DEFAULT 'Europe/Istanbul'` | IANA saat dilimi |
| `shops` | `currency` | `CHAR(3)` | `NOT NULL DEFAULT 'TRY'` | ISO-4217 para birimi |
| `shops` | `address_line`, `city`, `district` | `VARCHAR` | `NOT NULL` | Adres ve il/ilçe (`INDEX(city, district, approval_status)`) |
| `shops` | `location` | `geography(Point, 4326)` | `NULL`, `GiST INDEX` | PostGIS WGS84 konum |
| `shops` | `default_buffer_minutes` | `SMALLINT` | `NOT NULL DEFAULT 5 CHECK (>= 0)` | Varsayılan temizlik/hazırlık payı |
| `shops` | `is_active` | `BOOLEAN` | `NOT NULL DEFAULT true` | Aktiflik bayrağı |
| `shop_memberships` | `id` | `UUID` | `PK` | İşletme içi üyelik (`UNIQUE(shop_id, user_id)`) |
| `shop_memberships` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE CASCADE` | Tenant kimliği |
| `shop_memberships` | `user_id` | `UUID` | `FK -> users(id) ON DELETE CASCADE` | Kullanıcı |
| `shop_memberships` | `role` | `VARCHAR(24)` | `NOT NULL` | `owner`, `manager`, `staff` |
| `shop_memberships` | `status` | `VARCHAR(24)` | `NOT NULL DEFAULT 'invited'` | `invited`, `active`, `suspended`, `left` |
| `staff_profiles` | `id` | `UUID` | `PK` | Berber/çalışan profili (`UNIQUE(shop_id, user_id)`) |
| `staff_profiles` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE CASCADE` | Tenant kimliği |
| `staff_profiles` | `membership_id` | `UUID` | `FK -> shop_memberships(id) ON DELETE CASCADE UNIQUE` | Bağlı üyelik |
| `staff_profiles` | `user_id` | `UUID` | `FK -> users(id) ON DELETE CASCADE` | Kullanıcı |
| `staff_profiles` | `display_name` | `VARCHAR(120)` | `NOT NULL` | Takvimde görünen ad |
| `staff_profiles` | `is_bookable` | `BOOLEAN` | `NOT NULL DEFAULT true` | Randevuya açık mı |
| `staff_profiles` | `can_auto_approve` | `BOOLEAN` | `NOT NULL DEFAULT true` | Kendi randevusunu onaylama yetkisi |
| `staff_profiles` | `commission_rate` | `NUMERIC(5, 4)` | `NULL CHECK (0 <= x <= 1)` | Koltuk kiralama komisyon oranı |
| `shop_media` | `id` | `UUID` | `PK` | Salon görselleri ve doğrulama belgeleri |
| `shop_media` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE CASCADE` | Tenant kimliği |
| `shop_media` | `media_type` | `VARCHAR(32)` | `NOT NULL` | `cover`, `gallery`, `verification_doc` |
| `shop_media` | `storage_key` | `VARCHAR(512)` | `NOT NULL` | Object storage anahtarı |
| `shop_media` | `is_public` | `BOOLEAN` | `NOT NULL DEFAULT true` | Doğrulama belgeleri `false` tutulur |

### 2.3 Hizmet Kataloğu ve Planlama (`services` / `scheduling`)

| Tablo | Sütun | Tip | Kısıt / Varsayılan | Açıklama |
|---|---|---|---|---|
| `services` | `id` | `UUID` | `PK` | Hizmet kalemi |
| `services` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE CASCADE` | Tenant kimliği |
| `services` | `name` | `VARCHAR(120)` | `NOT NULL` | Hizmet adı |
| `services` | `duration_minutes` | `SMALLINT` | `NOT NULL CHECK (> 0)` | Süre (dakika) |
| `services` | `buffer_minutes` | `SMALLINT` | `NOT NULL DEFAULT 5 CHECK (>= 0)` | Hizmet sonu hazırlık süresi |
| `services` | `price_amount` | `NUMERIC(12, 2)` | `NOT NULL CHECK (>= 0)` | Birim fiyat |
| `services` | `currency` | `CHAR(3)` | `NOT NULL DEFAULT 'TRY'` | ISO-4217 para birimi |
| `staff_services` | `id` | `UUID` | `PK` | Çalışan-hizmet yetkinliği (`UNIQUE(staff_profile_id, service_id)`) |
| `staff_services` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE CASCADE` | Tenant kimliği |
| `staff_services` | `staff_profile_id`, `service_id` | `UUID` | `FK -> staff_profiles / services` | Eşleşen çalışan ve hizmet |
| `staff_services` | `custom_duration_minutes`, `custom_price_amount` | `SMALLINT` / `NUMERIC(12,2)` | `NULL` | Koltuk kiralama modelinde özel süre/fiyat |
| `working_hours` | `id`, `shop_id`, `staff_profile_id` | `UUID` | `staff_profile_id NULL` | `NULL` ise işletme geneli mesai |
| `working_hours` | `day_of_week`, `start_time`, `end_time`, `is_closed` | `SMALLINT` / `TIME` | `0..6`, `end_time > start_time` | Haftalık çalışma saatleri |
| `breaks` | `id`, `shop_id`, `staff_profile_id` | `UUID` | `FK NOT NULL` | Günlük sabit molalar (`end_time > start_time`) |
| `time_off` | `id`, `shop_id`, `staff_profile_id` | `UUID` | `staff_profile_id NULL` | Tatil / izin blokları (`start_at`, `end_at` UTC, `end_at > start_at`) |

### 2.4 Randevular (`bookings`)

| Tablo | Sütun | Tip | Kısıt / Varsayılan | Açıklama |
|---|---|---|---|---|
| `bookings` | `id` | `UUID` | `PK` | Randevu kaydı |
| `bookings` | `shop_id` | `UUID` | `FK -> shops(id) ON DELETE RESTRICT` | Tenant kimliği |
| `bookings` | `customer_user_id` | `UUID` | `FK -> users(id) ON DELETE RESTRICT` | Müşteri |
| `bookings` | `staff_profile_id` | `UUID` | `FK -> staff_profiles(id) ON DELETE RESTRICT` | Atanan berber |
| `bookings` | `status` | `VARCHAR(32)` | `NOT NULL` | `pending`, `confirmed`, `rejected`, `expired`, `cancelled_by_customer`, `cancelled_by_shop`, `completed`, `no_show` |
| `bookings` | `start_at`, `end_at`, `blocked_end_at` | `TIMESTAMPTZ` | `NOT NULL`, `blocked_end_at >= end_at > start_at` | UTC slot ve buffer dahil blok sonu (`GiST EXCLUDE` ile çakışma korumalı) |
| `bookings` | `total_service_minutes`, `buffer_minutes` | `SMALLINT` | `NOT NULL` | İşlem anı süre snapshot'ı |
| `bookings` | `subtotal_amount`, `currency` | `NUMERIC(12, 2)`, `CHAR(3)` | `NOT NULL` | İşlem anı toplam fiyat snapshot'ı |
| `bookings` | `shop_timezone` | `VARCHAR(64)` | `NOT NULL` | İşlem anı salon saat dilimi |
| `bookings` | `pending_expires_at` | `TIMESTAMPTZ` | `NULL` | `pending` TTL son zamanı |
| `bookings` | `reschedule_count` | `SMALLINT` | `NOT NULL DEFAULT 0 CHECK (<= 1)` | En fazla 1 kez erteleme |
| `booking_items` | `id`, `shop_id`, `booking_id`, `service_id` | `UUID` | `FK -> bookings(id) ON DELETE CASCADE` | Randevu hizmet kalemleri |
| `booking_items` | `service_name_snapshot`, `duration_minutes_snapshot`, `unit_price_snapshot`, `currency` | `VARCHAR`, `SMALLINT`, `NUMERIC(12,2)`, `CHAR(3)` | `NOT NULL` | Katalog değişse bile değişmeyen fatura/işlem snapshot'ı |

### 2.5 Yorumlar, Bildirimler, Ödeme, Sadakat ve Denetim

| Tablo | Önemli Sütunlar | Kısıt / Silme Politikası | Açıklama |
|---|---|---|---|
| `reviews` | `id`, `shop_id`, `booking_id (UNIQUE)`, `customer_user_id`, `staff_profile_id`, `rating (1..5)`, `comment_text`, `author_pseudonym`, `status` | `ON DELETE RESTRICT` | Yalnızca `completed` randevuya 1 yorum |
| `review_moderations` | `id`, `shop_id`, `review_id`, `decision`, `reason_code`, `nlp_score`, `moderator_user_id`, `decided_at` | `ON DELETE CASCADE (review)` | NLP ve insan moderasyon karar geçmişi |
| `notifications` | `id`, `user_id`, `shop_id (NULL)`, `booking_id (NULL)`, `channel`, `template_key`, `status`, `idempotency_key (UNIQUE)`, `payload_json` | `ON DELETE CASCADE (user)` | Push/SMS/uygulama içi bildirim kayıtları |
| `payments` | `id`, `shop_id`, `booking_id`, `customer_user_id`, `psp_provider`, `psp_payment_id`, `idempotency_key (UNIQUE)`, `status`, `gross_amount`, `platform_commission_amount`, `commission_rate_snapshot`, `shop_net_amount`, `currency` | `ON DELETE RESTRICT` | Randevudan ayrı ödeme durum makinesi ve komisyon snapshot'ı |
| `refunds` | `id`, `shop_id`, `payment_id`, `idempotency_key (UNIQUE)`, `amount (>0)`, `currency`, `status`, `reason`, `initiated_by` | `ON DELETE RESTRICT` | İade kayıtları |
| `ledger_entries` | `id`, `shop_id`, `payment_id`, `refund_id`, `booking_id`, `entry_type`, `direction (debit/credit)`, `amount (>0)`, `currency`, `account_code` | **Append-only** (`ON DELETE RESTRICT`) | Değiştirilemez finansal hareket defteri |
| `loyalty_accounts` | `id`, `shop_id`, `customer_user_id`, `points_balance (>=0)`, `trust_score`, `no_show_count`, `late_cancel_count` | `UNIQUE(shop_id, customer_user_id)` | İşletme bazlı puan ve güven özeti |
| `loyalty_transactions` | `id`, `shop_id`, `loyalty_account_id`, `booking_id`, `tx_type`, `points_delta (!=0)`, `note` | **Append-only** (`ON DELETE RESTRICT`) | Puan kazanım/harcama defteri |
| `audit_logs` | `id`, `actor_user_id`, `shop_id`, `action`, `entity_type`, `entity_id`, `correlation_id`, `before_state`, `after_state`, `ip_hash`, `created_at` | **Append-only** | Kritik yönetici, moderasyon ve finansal işlemler |

---

## 3. Kişisel Veri (KVKK) Saklama, Erişim ve Silme/Anonimleştirme Yaşam Döngüsü

| Veri Kategorisi | Tablo / Alan | Saklama Amacı | Erişim Kapsamı | Silme / Anonimleştirme Yaşam Döngüsü |
|---|---|---|---|---|
| **Kimlik & İletişim** | `users.display_name`, `user_identities.identifier_hash`, `masked_identifier` | Kimlik doğrulama, randevu bildirimi | Kullanıcı kendisi; işletme tarafında yalnızca maskeli/operasyonel görünüm | Kullanıcı hesap silme talebinde `users.is_anonymized = true`, `display_name = 'Silinmiş Kullanıcı'`, `user_identities` fiziksel olarak silinir (veya geri döndürülemez tek yönlü rastgele hash ile ezilir). |
| **Rıza Kayıtları** | `consents` | KVKK ve ticari ileti ispat yükümlülüğü | Kullanıcı ve hukuki/audit amaçlı Platform Admini | Yasal zamanaşımı süresi boyunca saklanır; hesap silinse bile anonimleştirilmiş `user_id` ile muhafaza edilir. |
| **Randevu & Yorum Geçmişi** | `bookings`, `reviews` | İşletme takvim tutarlılığı, hizmet kalitesi | Müşteri (kendi), atanan berber (yalnız kendi), salon yöneticisi/sahibi | Hesap silindiğinde randevu ve finansal bütünlüğü bozmamak için `bookings` ve `reviews` silinmez; `users` anonimleştirildiği için kişisel bağ kopar (`author_pseudonym` anonim kalır). |
| **Finansal & Defter Kayıtları** | `payments`, `refunds`, `ledger_entries` | Vergi, muhasebe ve uyuşmazlık çözümü | İşletme sahibi (kendi salonu), Platform Admini (mutabakat) | **Asla silinmez** (TTK/VUK saklama yükümlülüğü); append-only korunur. |
| **Denetim Kayıtları** | `audit_logs` | Güvenlik olay incelemesi ve uyumluluk | Yalnızca Platform Admini (salt-okunur) | **Asla silinmez / güncellenmez**; `ip_hash` tek yönlü hash içerir, ham IP saklanmaz. |
