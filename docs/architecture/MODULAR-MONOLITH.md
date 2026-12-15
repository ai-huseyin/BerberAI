# Modüler Monolit ve Klasör Sınırları

Bu doküman Faz 01 kapsamında oluşturulan repo iskeletini ve modüler monolit sınırlarını tanımlar.

## Üst Düzey Repo Yapısı

- `backend/`: Python 3.12 + FastAPI backend ve arka plan worker iskeleti
- `mobile/`: Flutter mobil uygulama iskeleti (müşteri ve berber deneyimi)
- `admin/`: Next.js (App Router, TypeScript) operasyon ve süper admin paneli iskeleti
- `infra/`: Veritabanı başlangıç betikleri ve altyapı yapılandırmaları
- `docs/`: Ürün, mimari, karar (ADR), mühendislik ve kalite dokümanları
- `.github/workflows/`: CI/CD iş akışları

## Backend Modüler Monolit Sınırları (`backend/app/modules/`)

Her iş alanı kendi modül klasöründe yaşar:

| Modül | Sorumluluk Alanı | İlk Aktif Faz |
|---|---|---|
| `identity` | Kullanıcılar, SMS OTP, oturum, RBAC | Faz 03 |
| `shops` | İşletme profili, şube, çalışan/koltuk üyeliği | Faz 04 |
| `services` | Hizmet kataloğu, süre ve fiyat kuralları | Faz 05 |
| `scheduling` | Çalışma saatleri, mola, tatil ve slot üretimi | Faz 05 |
| `bookings` | Randevu yaşam döngüsü ve çakışmasız rezervasyon | Faz 06 |
| `reviews` | Yorum, puanlama ve NLP/moderasyon | Faz 08 |
| `notifications` | Push/SMS bildirimleri ve bekleme listesi | Faz 09 |
| `payments` | Kapora, PSP entegrasyonu, komisyon ve ledger | Faz 10 |
| `trust_loyalty` | No-show, iptal politikaları, güven skoru ve sadakat | Faz 11 |
| `admin` | Süper admin işlemleri ve raporlama | Faz 12 |

### Modüller Arası Bağımlılık Kuralı

1. Bir modül başka bir modülün iç veritabanı tablolarına doğrudan sorgu atmaz; yalnızca ilgili modülün açık servis arayüzü üzerinden iletişim kurar.
2. `backend/app/core/` yalnızca ortak altyapı (ayarlar, veritabanı bağlantısı, Redis istemcisi, loglama, sağlık kontrolü) içerir; iş mantığı barındırmaz.
3. Tarihler tüm katmanlarda UTC saklanır; sunum katmanında işletme saat dilimine (`shop.timezone`) göre gösterilir.
4. Para alanları `Decimal`/`NUMERIC` olarak modellenir; float kullanılmaz.
