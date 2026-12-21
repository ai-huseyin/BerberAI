# Yorum Moderasyonu, Güvenlik SLA ve Gizlilik Politikası (Faz 08)

## 1. Anonimlik ve Takma Ad (Pseudonym) Politikası

- Herkese açık işletme yorumlarında müşterinin gerçek tam adı veya `customer_user_id` bilgisi paylaşılmaz; backend tarafından üretilen takma ad (`author_pseudonym`, ör. `Ahmet Y.` veya `Müşteri #7A3F`) gösterilir.
- Platform **tam anonimlik vaat etmez**: güvenlik, kötüye kullanım denetimi ve yasal yükümlülükler kapsamında yetkili `platform_admin` (MFA zorunlu) moderatörleri görev bazlı erişimle inceleme kuyruğuna ve şikâyet/itiraz kayıtlarına erişebilir. Tüm moderasyon işlemleri `audit_logs` tablosunda denetlenir.

## 2. Katmanlı NLP Moderasyon Mimarisi

1. **Normalizasyon:** Unicode NFKC, Türkçe `İ/I/i/ı` ve aksan katlama, sıfır genişlikli karakter temizliği, homoglyph/leetspeak/rakam-harf ikamesi (`0->o`, `1->i`, `3->e`, `4->a`, `5->s`, `7->t`, `@->a`, `$->s`), noktalama/boşlukla gizleme (`a.m.k`, `s i k t i r`) ve tekrar karakter daraltma (`aaaammmmkkkk`).
2. **Sözlük + Bağlam Katmanı:**
   - Ağır hakaret/küfür/tehdit -> `rejected` (otomatik yayınlanmaz).
   - Sınırda ifadeler, telefon numarası (PII) veya URL/spam -> `review_required` (`flagged_for_review`, otomatik yayınlanmaz).
   - Kuaför/berber bağlamında zararsız ifadeler (ör. *"malzeme kaliteli"*) yanlış pozitif filtresiyle `approved` (`published`) olarak ayrıştırılır.
3. **Kullanıcı Düzeltme ve İtiraz:** `flagged_for_review` veya `rejected` durumundaki yorumlar için kullanıcı `PATCH /api/v1/reviews/{review_id}/comment` ile metni düzenleyip yeniden gönderebilir veya `POST /api/v1/reviews/{review_id}/appeals` ile itiraz edebilir.

## 3. Moderasyon SLA Hedefleri ve Destek

| İşlem Türü | Hedef SLA | Sorumlu |
|---|---:|---|
| Yüksek öncelikli şikâyet (`pii_leak`, `harassment`) | 4 saat | `platform_admin` (MFA) |
| Bayraklanmış yorum kuyruğu (`flagged_for_review`) | 24 saat | `platform_admin` (MFA) |
| Standart yorum şikâyeti | 24 saat | `platform_admin` (MFA) |
| Moderasyon itirazı (`review_appeals`) | 48 saat | `platform_admin` (MFA) |

- **Destek İletişimi:** `destek@barberplatform.local` (`GET /api/v1/reviews/policy`)

## 4. Loglama ve Veri Saklama Süreleri

- Ham yorum metni (`comment_text`) uygulama loglarına (`barber.reviews`) ve `audit_logs` kayıtlarına yazılmaz; yalnızca `review_id`, `decision`, `reason_code` ve `correlation_id` kaydedilir.
- **Saklama süreleri:**
  - Moderasyon karar kayıtları (`review_moderations`): 730 gün (2 yıl)
  - Denetim izleri (`audit_logs`): 730 gün (2 yıl)
  - Kapanmış şikâyet ve itiraz kayıtları (`review_reports`, `review_appeals`): 365 gün (1 yıl)
