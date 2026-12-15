# ADR-0004: API Standartları, Versiyonlama ve OpenAPI Tip Üretimi Stratejisi

- Durum: Kabul
- Tarih: 2026-12-15
- Bağlam: Mobil (Flutter) ve Admin (Next.js/TypeScript) istemcilerinin backend ile tutarlı, geriye dönük uyumlu ve tip güvenli iletişim kurabilmesi için standart API zarfı, hata formatı, pagination, idempotency, correlation ID ve OpenAPI tip üretim stratejisi belirlenmelidir.
- Karar:
  - **URI Versiyonlama:** Tüm iş uç noktaları `/api/v1/...` öneki altında sunulur (`/health` ve `/ready` sistem probları kök dizinde kalır). Kırıcı değişiklikler `/api/v2/` ile açılır.
  - **Standart Hata Zarfı:** Tüm 4xx/5xx yanıtları tek bir JSON şeması döner:
    ```json
    {
      "error": {
        "code": "BOOKING_CONFLICT",
        "message": "Seçilen saat aralığı artık müsait değil.",
        "details": []
      },
      "meta": {
        "request_id": "req_...",
        "timestamp": "2026-12-15T19:26:13Z"
      }
    }
    ```
  - **Correlation ID:** Her istekte `X-Correlation-ID` başlığı kabul edilir (yoksa sunucu UUIDv4 üretir), yanıt başlığında `X-Correlation-ID` olarak geri dönülür ve yapılandırılmış loglara eklenir.
  - **Pagination, Filtreleme, Sıralama:**
    - Liste uç noktaları cursor veya sayfa tabanlı (`page`, `page_size` max 100; akışlar için `cursor`, `limit`) destekler; yanıt zarfında `items` ve `pagination` (`total`, `page`, `page_size`, `has_next`) döner.
    - Sıralama `sort=-created_at,name` biçiminde izinli alan listesi (whitelist) ile sınırlandırılır.
  - **Idempotency:** Randevu oluşturma, ödeme başlatma ve iade gibi yan etkili `POST` işlemlerinde `Idempotency-Key` başlığı zorunlu/destekli tutulur; aynı anahtar + aynı payload için önceki sonuç tekrarlanır, farklı payload için `409 IDEMPOTENCY_CONFLICT` dönülür.
  - **OpenAPI Sözleşmesi ve Tip Üretimi:**
    - Tek doğruluk kaynağı FastAPI + Pydantic v2 şemalarıdır.
    - `backend/scripts/export_openapi.py` betiği deterministik olarak `docs/architecture/openapi.json` dosyasını üretir ve CI'da güncelliği doğrulanabilir.
    - **Admin (`admin/`):** `openapi-typescript` ile `docs/architecture/openapi.json` üzerinden TypeScript tipleri üretilir.
    - **Mobil (`mobile/`):** `openapi-generator` (`dart-dio`) veya `swagger_parser` ile Dart DTO/istemci modelleri üretilir.
- Alternatifler:
  - *Elle yazılmış `openapi.yaml` + manuel FastAPI kodlama:* Zamanla kod ile sözleşme arasında kayma (drift) oluşturur.
  - *GraphQL:* Modüler monolit + REST + PostgreSQL + OpenAPI/Swagger ekosisteminde gereksiz karmaşıklık ekler.
- Gerekçe:
  - Code-first FastAPI OpenAPI üretimi her zaman gerçek çalışan API ile %100 senkron kalır ve tip üretimini otomatikleştirir.
- Sonuçlar:
  - **Geliştirici Deneyimi:** Mobil ve web ekipleri Faz 03'ten itibaren sahte (mock) veya gerçek uç noktalarla aynı DTO sözleşmesi üzerinden paralel çalışabilir.
  - **Güvenlik:** Hata yanıtları iç stack trace veya veritabanı detayı sızdırmaz.
- Gözden geçirme tetikleyicisi:
  - Gerçek zamanlı çift yönlü akış (canlı ajanda push) ihtiyacında WebSocket/SSE sözleşmesi eklenmesi gerektiğinde.
