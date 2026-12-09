# Faz 09 — Bildirimler, hatırlatıcılar ve bekleme listesi

**Amaç:** Randevu yaşam döngüsü bildirimlerini güvenilir göndermek ve iptal edilen boşlukları adil sırayla doldurmak.

- **Bağımlılıklar:** Faz 06–07
- **Bu fazın sınırı:** Push/SMS ve waitlist; pazarlama mesajları ayrı izin ve politika ile.
- **Çıktılar:** Outbox/event worker; push/SMS integration; notification preferences; waitlist service and tests

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Mobil cihaz push tokenlarını kayıt/yenileme/çıkış ve geçersiz token durumunda yönet.
- [ ] Randevu transaction'ından güvenilir event üretmek için transactional outbox kullan.
- [ ] İki saat kala hatırlatma için timezone-aware scheduled job tasarla; test ortamında süreyi yapılandırılabilir yap.
- [ ] Onay, ret, iptal, değişiklik, bekleme listesi teklifi, ödeme ve iade şablonları hazırla.
- [ ] Event ID/idempotency key ile duplicate notification engelle.
- [ ] Worker retry, exponential backoff, dead-letter ve başarısız teslimat izleme ekle.
- [ ] Push teslim edilemezse SMS fallback kararını kullanıcı tercihi, maliyet ve sağlayıcı uygunluğuna göre uygula.
- [ ] İşlem bildirimlerini pazarlama bildirimlerinden ayır; izin/ret ve abonelikten çıkma tercihlerini sakla.
- [ ] Waitlist girdisinde hizmet, çalışan tercihi, tarih aralığı, teklif TTL ve sıra kuralını sakla.
- [ ] İptal boşluğu oluşunca uygun sıradaki kişiye sınırlı süreli teklif gönder; kabulü booking transaction ve DB constraint ile atomik yap.
- [ ] Tek slotu aynı anda birden fazla müşteriye tahsis etme; teklif süresi dolunca sıradakine geç.
- [ ] Zamanlayıcı gecikmesi, kuyruk dolması, sağlayıcı kesintisi ve retry senaryolarını test et.

## Kabul kriterleri

- [ ] 2 saat hatırlatması doğru yerel saatte müşteri ve ilgili çalışana gidiyor.
- [ ] Aynı event duplicate bildirim üretmiyor.
- [ ] Waitlist slotu sadece bir müşteriye tahsis ediliyor.
- [ ] Kullanıcı tercihleri ve pazarlama/işlem bildirimi ayrımı uygulanıyor.

## Teslim edilecekler

- [ ] Outbox/event worker
- [ ] push/SMS integration
- [ ] notification preferences
- [ ] waitlist service and tests

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
