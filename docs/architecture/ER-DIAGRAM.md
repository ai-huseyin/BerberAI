# Barber Platform — ER Diyagramı (Faz 02)

Bu doküman, Barber Platform'un çok işletmeli (`shop_id` izole) ilişkisel veri modelini ve temel varlık ilişkilerini tanımlar. Ayrıntılı sütun tipleri, kısıtlar, silme politikaları ve KVKK yaşam döngüsü için [DATA-DICTIONARY.md](file:///c:/Users/CASPER/OneDrive/Desktop/Projelerim/Barber/Barber_Platform_Antigravity_Roadmap_v3/Barber_Platform_Antigravity_v3/docs/architecture/DATA-DICTIONARY.md) dosyasına bakın.

## 1. Varlık-İlişki (ER) Diyagramı

```mermaid
erDiagram
    users ||--o{ user_identities : "has"
    users ||--o{ platform_roles : "holds"
    users ||--o{ consents : "grants"
    users ||--o{ shop_memberships : "joins"
    users ||--o{ shops : "owns"
    users ||--o{ bookings : "books_as_customer"
    users ||--o{ notifications : "receives"
    users ||--o{ audit_logs : "acts"

    shops ||--o{ shop_memberships : "has_members"
    shops ||--o{ staff_profiles : "employs"
    shops ||--o{ shop_media : "displays"
    shops ||--o{ services : "offers"
    shops ||--o{ working_hours : "defines"
    shops ||--o{ breaks : "schedules"
    shops ||--o{ time_off : "blocks"
    shops ||--o{ bookings : "hosts"
    shops ||--o{ reviews : "receives"
    shops ||--o{ payments : "collects"
    shops ||--o{ ledger_entries : "records"
    shops ||--o{ loyalty_accounts : "tracks"

    shop_memberships ||--o| staff_profiles : "extends"
    staff_profiles ||--o{ staff_services : "performs"
    services ||--o{ staff_services : "assigned_to"
    staff_profiles ||--o{ working_hours : "works"
    staff_profiles ||--o{ breaks : "takes"
    staff_profiles ||--o{ time_off : "takes"
    staff_profiles ||--o{ bookings : "serves"

    bookings ||--|{ booking_items : "contains"
    services ||--o{ booking_items : "snapshotted_in"
    bookings ||--o| reviews : "reviewed_by"
    reviews ||--o{ review_moderations : "moderated_by"

    bookings ||--o{ payments : "paid_via"
    payments ||--o{ refunds : "refunded_by"
    payments ||--o{ ledger_entries : "posts"
    refunds ||--o{ ledger_entries : "reverses"

    loyalty_accounts ||--o{ loyalty_transactions : "logs"
    bookings ||--o{ loyalty_transactions : "triggers"
```

## 2. Ödeme Durum Makinesi (Randevudan Bağımsız)

Randevu durum makinesi [BOOKING-STATE-MACHINE.md](file:///c:/Users/CASPER/OneDrive/Desktop/Projelerim/Barber/Barber_Platform_Antigravity_Roadmap_v3/Barber_Platform_Antigravity_v3/docs/product/BOOKING-STATE-MACHINE.md) içinde tanımlıdır. Ödeme işlemleri (`payments`) randevu yaşam döngüsünden ayrı bir durum makinesiyle izlenir:

```mermaid
stateDiagram-v2
    [*] --> initiated : "Ödeme oturumu açılır"
    initiated --> requires_action : "3DS / ek doğrulama gerekir"
    initiated --> authorized : "Ön provizyon / kapora blokesi"
    initiated --> captured : "Doğrudan tahsilat"
    initiated --> failed : "PSP reddi / zaman aşımı"
    initiated --> cancelled : "Kullanıcı vazgeçer"

    requires_action --> authorized : "3DS başarılı (provizyon)"
    requires_action --> captured : "3DS başarılı (tahsilat)"
    requires_action --> failed : "3DS başarısız"

    authorized --> captured : "Hizmet/onay sonrası tahsil"
    authorized --> cancelled : "Provizyon serbest bırakılır"

    captured --> partially_refunded : "Kısmi iade"
    captured --> refunded : "Tam iade"
    partially_refunded --> refunded : "Kalan tutar iade edilir"
```
