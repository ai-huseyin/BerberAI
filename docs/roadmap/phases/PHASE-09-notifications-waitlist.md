# Faz 09 — Bildirimler, hatırlatıcılar ve bekleme listesi

**Amaç:** Randevu yaşam döngüsü bildirimlerini güvenilir göndermek ve iptal edilen boşlukları adil sırayla doldurmak.

- **Bağımlılıklar:** Faz 06–07
- **Bu fazın sınırı:** Push/SMS ve waitlist; pazarlama mesajları ayrı izin ve politika ile.
- **Çıktılar:** Outbox/event worker; push/SMS integration; notification preferences; waitlist service and tests

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Mobil cihaz push tokenlarını kayıt/yenileme/çıkış ve geçersiz token durumunda yönet.
- [x] Randevu transaction'ından güvenilir event üretmek için transactional outbox kullan.
- [x] İki saat kala hatırlatma için timezone-aware scheduled job tasarla; test ortamında süreyi yapılandırılabilir yap.
- [x] Onay, ret, iptal, değişiklik, bekleme listesi teklifi, ödeme ve iade şablonları hazırla.
- [x] Event ID/idempotency key ile duplicate notification engelle.
- [x] Worker retry, exponential backoff, dead-letter ve başarısız teslimat izleme ekle.
- [x] Push teslim edilemezse SMS fallback kararını kullanıcı tercihi, maliyet ve sağlayıcı uygunluğuna göre uygula.
- [x] İşlem bildirimlerini pazarlama bildirimlerinden ayır; izin/ret ve abonelikten çıkma tercihlerini sakla.
- [x] Waitlist girdisinde hizmet, çalışan tercihi, tarih aralığı, teklif TTL ve sıra kuralını sakla.
- [x] İptal boşluğu oluşunca uygun sıradaki kişiye sınırlı süreli teklif gönder; kabulü booking transaction ve DB constraint ile atomik yap.
- [x] Tek slotu aynı anda birden fazla müşteriye tahsis etme; teklif süresi dolunca sıradakine geç.
- [x] Zamanlayıcı gecikmesi, kuyruk dolması, sağlayıcı kesintisi ve retry senaryolarını test et.

## Kabul kriterleri

- [x] 2 saat hatırlatması doğru yerel saatte müşteri ve ilgili çalışana gidiyor.
- [x] Aynı event duplicate bildirim üretmiyor.
- [x] Waitlist slotu sadece bir müşteriye tahsis ediliyor.
- [x] Kullanıcı tercihleri ve pazarlama/işlem bildirimi ayrımı uygulanıyor.

## Teslim edilecekler

- [x] Outbox/event worker
- [x] push/SMS integration
- [x] notification preferences
- [x] waitlist service and tests

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
