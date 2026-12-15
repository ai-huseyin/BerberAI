# Barber Platform — API Standartları ve OpenAPI Sözleşmesi

Bu doküman, `ADR-0004` doğrultusunda tüm `/api/v1` uç noktalarının uyacağı HTTP, hata zarfı, sayfalama, filtreleme, sıralama, idempotency, correlation ID ve istemci tip üretimi kurallarını tanımlar.

## 1. Versiyonlama ve Temel Yollar

- **Kök Sistem Probları:** `/health` (liveness) ve `/ready` (readiness) versiyonsuzdur.
- **İş API'leri:** Tüm kaynaklar `/api/v1/` altında yayınlanır (ör. `/api/v1/shops`, `/api/v1/bookings`).
- **Geriye Dönük Uyum:** Zorunlu kırıcı değişikliklerde yalnızca `/api/v2/` açılır; mevcut `/api/v1/` sözleşmesine alan eklemek (additive) kırıcı sayılmaz.

## 2. Correlation ID

- İstemciler her istekte `X-Correlation-ID` başlığı gönderebilir.
- Başlık yoksa veya boşsa sunucu otomatik UUIDv4 üretir.
- Sunucu her yanıtta `X-Correlation-ID` başlığını geri döner ve hata zarfındaki `meta.request_id` alanına aynı değeri yazar.

## 3. Standart Hata Zarfı

Tüm `4xx` ve `5xx` yanıtları aşağıdaki JSON zarfını döner:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "İstek parametreleri doğrulanamadı.",
    "details": [
      {
        "field": "body.start_at",
        "reason": "Input should be a valid datetime"
      }
    ]
  },
  "meta": {
    "request_id": "550e8400-e29b-41d4-a716-446655440000",
    "timestamp": "2026-12-15T19:26:13Z"
  }
}
```

### Standart Hata Kodları ve HTTP Eşlemesi
| HTTP | Örnek `error.code` | Kullanım |
|---|---|---|
| `400` | `BAD_REQUEST`, `IDEMPOTENCY_KEY_REQUIRED` | Geçersiz istek yapısı veya eksik zorunlu başlık |
| `401` | `UNAUTHORIZED`, `TOKEN_EXPIRED` | Eksik/geçersiz oturum |
| `403` | `FORBIDDEN`, `TENANT_ACCESS_DENIED` | Yetkisiz rol veya farklı `shop_id` erişimi |
| `404` | `NOT_FOUND` | Kayıt bulunamadı (veya tenant izolasyonu gereği gizlendi) |
| `409` | `BOOKING_CONFLICT`, `IDEMPOTENCY_CONFLICT`, `INVALID_STATE_TRANSITION` | Çakışma veya geçersiz durum geçişi |
| `422` | `VALIDATION_ERROR` | Şema/alan doğrulama hatası |
| `429` | `RATE_LIMIT_EXCEEDED` | Hız sınırı aşıldı |
| `500` | `INTERNAL_ERROR` | Beklenmeyen sunucu hatası (stack trace sızdırılmaz) |

## 4. Pagination, Filtreleme ve Sıralama

- **Sayfa Tabanlı Pagination:** `page` (varsayılan `1`, min `1`), `page_size` (varsayılan `20`, min `1`, max `100`).
- **Liste Zarfı:**
  ```json
  {
    "items": [],
    "pagination": {
      "total": 42,
      "page": 1,
      "page_size": 20,
      "has_next": true
    }
  }
  ```
- **Cursor Pagination (Akışlar/Audit):** `cursor` (opak base64 token) ve `limit` (max `100`).
- **Filtreleme:** Açık sorgu parametreleri (ör. `city`, `district`, `status`, `from_at`, `to_at`); keyfi SQL/operatör enjeksiyonuna izin verilmez.
- **Sıralama:** `sort=-created_at,name` biçiminde; yalnızca uç nokta bazında tanımlı whitelist alanları kabul edilir.

## 5. Idempotency

- Yan etkili `POST` uç noktaları (`bookings`, `payments`, `refunds`) `Idempotency-Key` başlığını destekler/zorunlu kılar (maks. 128 karakter).
- Aynı `user_id` + uç nokta + `Idempotency-Key` + aynı istek gövdesi geldiğinde önceki yanıt tekrar döndürülür.
- Aynı anahtar farklı istek gövdesiyle gelirse `409 IDEMPOTENCY_CONFLICT` dönülür.

## 6. Para ve Zaman Formatı

- **Para:** JSON'da ondalık string (`"150.00"`) + `currency` (`"TRY"`, ISO-4217) nesnesi kullanılır; float kullanılmaz.
- **Zaman:** Tüm API tarih/saat alanları UTC ISO-8601 (`Z` veya `+00:00`) biçimindedir; işletme bağlamlı yanıtlarda `shop_timezone` (IANA, ör. `Europe/Istanbul`) birlikte sunulur.

## 7. OpenAPI Sözleşmesi ve İstemci Tip Üretimi Stratejisi

- **Sözleşme Kaynağı:** [openapi.json](file:///c:/Users/CASPER/OneDrive/Desktop/Projelerim/Barber/Barber_Platform_Antigravity_Roadmap_v3/Barber_Platform_Antigravity_v3/docs/architecture/openapi.json) (`backend/scripts/export_openapi.py` ile üretilir).
- **Admin Web (`admin/`):** `npx openapi-typescript ../docs/architecture/openapi.json -o src/types/api.d.ts` ile TypeScript tipleri üretilir.
- **Mobil (`mobile/`):** `openapi-generator-cli generate -i ../docs/architecture/openapi.json -g dart-dio -o lib/api_client` (veya `swagger_parser`) ile Dart modelleri üretilir.
- **CI Doğrulaması:** `test_api_standards.py` çalıştırıldığında `docs/architecture/openapi.json` dosyasının güncel FastAPI şemasıyla eşleştiği doğrulanır.
