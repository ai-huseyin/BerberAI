---
trigger: glob
globs: "**/*.py, **/*.sql, **/*auth*, **/*permission*, **/*booking*, **/*tenant*"
description: Backend güvenliği, tenant izolasyonu ve randevu bütünlüğü kuralları.
---

- Her korumalı işlemde authentication, resource authorization ve shop membership kontrolü yap.
- ID bilmek erişim hakkı değildir; BOLA/IDOR'a karşı sunucu tarafı sahiplik kontrolü zorunlu.
- Tüm girdileri sunucuda doğrula; parametreli sorgu/ORM kullan.
- Client role, price, duration, availability, trust score veya payment status değerlerine güvenme.
- Booking çakışmasını PostgreSQL transaction/constraint ile önle; UI/Redis kilidini tek güvenlik katmanı yapma.
- PII, OTP, token ve secret loglama; production verisini test fixture yapma.
- Davranış değişikliğinde yetkisiz erişim, cross-tenant ve yarış testleri ekle.
