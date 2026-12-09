# Faz 10 — Kapora, dijital ödeme, komisyon ve hakediş

**Amaç:** Dijital ödeme, nakit, kapora, iade, komisyon ve iki işletme modelinin finansal kayıtlarını mutabakatlı yönetmek.

- **Bağımlılıklar:** Faz 02, 04–06
- **Bu fazın sınırı:** Ödeme sağlayıcısı sandbox entegrasyonu; canlı para hareketi ancak ayrı onayla.
- **Çıktılar:** PSP adapter; payment state machine; append-only ledger; reconciliation; sandbox integration tests

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Türkiye'de faaliyet/işletme türü, alt üye işyeri/pazaryeri, çalışan hakedişi, komisyon, iade ve settlement desteğini sağlayıcıların güncel resmi doküman/sözleşmesinden doğrula.
- [ ] Hiçbir sağlayıcının Türkiye pazarında veya belirli bir payout akışında destek sunduğunu varsayma; sağlayıcı seçimini ADR ile kaydet.
- [ ] Provider adapter interface kur; PSP bağımlılığını domain kodundan ayır.
- [ ] Kart verisi/PAN/CVV toplama veya saklama; PSP hosted page/SDK tokenization kullan.
- [ ] Tek kasa modelinde ödeme işletmeye, çalışan ciro/prim raporu append-only ledger üzerinden hesaplanır.
- [ ] Koltuk kiralama modelinde ödeme/payout ancak PSP'nin desteklediği alt üye işyeri ve doğrulama akışıyla yapılır; IBAN alanı doğrudan aktarım garantisi değildir.
- [ ] IBAN gerekiyorsa amacı, saklama süresi, şifreleme ve kimlerin göreceğini belirle; mümkünse banka hesabı bilgisini PSP onboarding sisteminde tut.
- [ ] Cash ve digital payment yöntemlerini ayrı durum makineleriyle modelle.
- [ ] Ödeme başlatma ve webhook handler için idempotency uygula; webhook imzası, timestamp ve replay korumasını doğrula.
- [ ] İstemciden gelen payment success bilgisine güvenme; sağlayıcıdan server-to-server doğrulama yap.
- [ ] Append-only ledger kaydı üret: brüt tutar, para birimi, vergi/ücret kalemleri, komisyon, çalışan/işletme payı, iade ve provider ücretleri.
- [ ] Randevu/ödeme/iade/chargeback/payout durumlarını ayrı tut; reconciliation raporu oluştur.
- [ ] Kapora yanması, uygun iptal iadesi ve payout kurallarını faz 00 politikasıyla eşleştir; karar ve tutar snapshot sakla.
- [ ] Ödeme sağlayıcısının sandbox ortamında başarılı, başarısız, zaman aşımı, duplicate webhook, partial refund ve chargeback testleri yap.
- [ ] Canlı ödeme anahtarı veya gerçek işlem kullanma; production finansal test ayrı yazılı onay gerektirir.

## Kabul kriterleri

- [ ] PSP sandbox akışı idempotent ve webhook imza doğrulamalı.
- [ ] Kart verisi uygulama backendinde saklanmıyor.
- [ ] İki işletme modeli ledger ve payout açısından ayrılmış.
- [ ] İade/komisyon/hakediş kayıtları mutabakat raporuyla doğrulanıyor.
- [ ] Canlı ödeme yalnız ayrı onay ve operasyon hazırlığıyla açılabiliyor.

## Teslim edilecekler

- [ ] PSP adapter
- [ ] payment state machine
- [ ] append-only ledger
- [ ] reconciliation
- [ ] sandbox integration tests

## Özel notlar

Ödeme kuruluşu, ticari model, vergi ve para aktarımı gereklilikleri hukuki/mali uzman ve ilgili ödeme kuruluşuyla doğrulanmalıdır.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
