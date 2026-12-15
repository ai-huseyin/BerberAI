# Modüler Monolit ve Klasör Sınırları

Bu doküman Faz 01–02 kapsamında oluşturulan repo iskeletini, 12 iş alanı sınırını ve modüller arası bağımlılık kurallarını tanımlar.

## Üst Düzey Repo Yapısı

- `backend/`: Python 3.12 + FastAPI backend, SQLAlchemy ve Alembic şeması, arka plan worker iskeleti
- `mobile/`: Flutter mobil uygulama iskeleti (müşteri ve berber deneyimi)
- `admin/`: Next.js (App Router, TypeScript) operasyon ve süper admin paneli iskeleti
- `infra/`: Veritabanı başlangıç betikleri ve altyapı yapılandırmaları
- `docs/`: Ürün, mimari, karar (ADR), mühendislik ve kalite dokümanları
- `.github/workflows/`: CI/CD iş akışları

## 12 İş Alanı ve Backend Modül Eşlemesi (`backend/app/modules/`)

Faz 02 mimari kararı (bkz. `ADR-0002`) doğrultusunda 12 iş alanı aşağıdaki modül paketlerinde yaşar:

| İş Alanı (Domain) | Backend Modülü (`backend/app/modules/`) | Sorumluluk Alanı | İlk Aktif Faz |
|---|---|---|---|
| `identity` | `identity` | Kullanıcılar, kimlikler (`user_identities`), SMS OTP, oturum, platform rolleri, rızalar (`consents`) | Faz 03 |
| `shops` | `shops` | İşletme profili, konum (PostGIS), medya, şube ayarları, `shop_memberships` | Faz 04 |
| `staff` | `shops` (`staff` alt sınırı) | Çalışan/berber profilleri (`staff_profiles`), davet/üyelik ve personel yetkileri | Faz 04 |
| `catalog` | `services` | Hizmet kataloğu (`services`), çalışan-hizmet eşlemesi (`staff_services`), süre/fiyat/buffer | Faz 05 |
| `scheduling` | `scheduling` | Çalışma saatleri (`working_hours`), molalar (`breaks`), izinler (`time_off`) ve slot üretimi | Faz 05 |
| `bookings` | `bookings` | Randevu yaşam döngüsü (`bookings`, `booking_items`), durum makinesi ve çakışmasız rezervasyon | Faz 06 |
| `reviews` | `reviews` | Yorumlar (`reviews`), puanlama ve NLP/moderasyon (`review_moderations`) | Faz 08 |
| `notifications` | `notifications` | Push/SMS bildirimleri (`notifications`) ve bekleme listesi | Faz 09 |
| `payments` | `payments` | Kapora, PSP entegrasyonu (`payments`, `refunds`), komisyon ve append-only `ledger_entries` | Faz 10 |
| `loyalty` | `trust_loyalty` | No-show/iptal kuralları, güven skoru, sadakat hesapları (`loyalty_accounts`, `loyalty_transactions`) | Faz 11 |
| `analytics` | `admin` (`analytics` alt sınırı) | İşletme ve platform metrik projeksiyonları (salt-okunur sorgular) | Faz 12 |
| `admin` | `admin` | Süper admin işlemleri, işletme onayları ve append-only `audit_logs` | Faz 12 |

### Modüller Arası Bağımlılık Kuralı

1. Bir modül başka bir modülün iç veritabanı tablolarına doğrudan sorgu atmaz; yalnızca ilgili modülün açık servis arayüzü üzerinden iletişim kurar.
2. `backend/app/core/` yalnızca ortak altyapı (ayarlar, correlation ID, hata zarfı, loglama, sağlık kontrolü) içerir; `backend/app/db/` yalnızca ortak SQLAlchemy `Base`, oturum ve özel sütun tiplerini (`Money`, `UTCTimestamp`) içerir. İş mantığı barındırmaz.
3. İşletmeye ait tüm verilerde `shop_id` zorunludur; her işletme-kapsamlı sorgu sunucu tarafında `shop_memberships` yetki kontrolünden geçer.
4. Tarihler tüm katmanlarda UTC (`TIMESTAMPTZ`) saklanır; sunum katmanında işletme saat dilimine (`shops.timezone`, IANA) göre gösterilir.
5. Para alanları `NUMERIC(12, 2)` + `CHAR(3)` ISO-4217 para birimi (`currency`, varsayılan `TRY`) olarak modellenir; float kullanılmaz.
