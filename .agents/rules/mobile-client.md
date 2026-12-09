---
trigger: glob
globs: "**/*.dart, **/*.tsx, **/*.ts, **/*screen*, **/*widget*"
description: Mobil UI, erişilebilirlik, gizlilik ve API sınırı kuralları.
---

- API güvenlik ve iş kuralları için tek otoritedir; client yalnızca arayüzdür.
- Tokenları Keychain/Keystore destekli güvenli depoda tut.
- Konum/kamera/bildirim iznini bağlam içinde iste; gerekçeyi açıkla ve manuel alternatif sun.
- Yüz/kamera görselini varsayılan olarak upload etme veya saklama.
- Loading, empty, offline, error, retry ve permission-denied durumlarını tasarla.
- Renk tek başına durum anlatmasın; screen reader, text scaling ve kontrastı destekle.
- Booking/payment retry için idempotency kullan; 409 conflict'i anlaşılır göster.
- Kritik journey için widget/component ve integration test yaz.
