# Faz 06 — Randevu motoru ve bütünlük

**Amaç:** Eş zamanlı taleplerde aynı çalışan için çakışan randevuların oluşmasını veritabanı seviyesinde engellemek.

- **Bağımlılıklar:** Faz 03–05
- **Bu fazın sınırı:** Availability, booking state machine, transaction ve randevu API; ödeme entegrasyonu yok.
- **Çıktılar:** Availability API; booking state machine; database exclusion constraint; booking integration/race tests

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Uygunluk hesaplamasını mesai + mola + izin + aktif randevu + hizmet toplam süresi + buffer ile yap.
- [ ] İstemciden gelen fiyat, süre, çalışan yetkisi veya müsaitlik bilgisini güvenilir kabul etme; backend yeniden hesaplasın.
- [ ] PostgreSQL transaction ve GiST exclusion constraint gibi bir veritabanı kuralıyla aynı staff için aktif zaman aralıklarının çakışmasını engelle; gerekli extension/partial condition testini belgele.
- [ ] Zaman aralıklarını `[start, end)` olarak modelle; bitiş saatiyle başlayan sonraki randevuya izin ver.
- [ ] Randevu oluşturma akışını tek transaction içinde tekrar müsaitlik kontrolü + insert + outbox event yapacak şekilde tasarla.
- [ ] `Idempotency-Key` ile mobil retry/çift tıklama kaynaklı yinelenen booking'i önle.
- [ ] Onay bekleyen randevu için slot hold süresi ve otomatik expiry worker uygula; expired kayıt çakışmayı sonsuza kadar tutmasın.
- [ ] Randevu durum geçişlerini sunucuda state machine ile sınırla; geçersiz geçişleri reddet ve audit event yaz.
- [ ] Çakışma durumunda HTTP 409 ve kullanıcı dostu “Bu saat dolu, başka saat seç” yanıtı üret.
- [ ] Randevuya hizmet, fiyat, süre, çalışan, saç modeli ve iptal politikası snapshotlarını bağla.
- [ ] Customer ve çalışan için liste, detay, geçmiş, iptal, onay, ret, tamamlandı ve no-show görünüm/API akışlarını yap.
- [ ] Aynı slot için eş zamanlı en az iki request yarışı test et; yalnızca birinin başarılı olduğunu kanıtla.
- [ ] Gece yarısı, farklı timezone, uzun süreli hizmet, mola, izin, iptal ve tekrar deneme senaryolarını test et.

## Kabul kriterleri

- [ ] Aynı staff/time aralığı için eş zamanlı booking yarış testinde yalnızca biri başarılı.
- [ ] Backend fiyat/süre/uygunluğu kendisi hesaplıyor.
- [ ] Idempotency ve 409 Conflict davranışları test edilmiş.
- [ ] Geçersiz booking state geçişleri engelleniyor.
- [ ] Booking işlemleri transaction ve audit event üretiyor.

## Teslim edilecekler

- [ ] Availability API
- [ ] booking state machine
- [ ] database exclusion constraint
- [ ] booking integration/race tests

## Özel notlar

Redis lock tek başına booking doğruluğu sağlamaz. Redis yalnızca cache/rate-limit/yardımcı işlerde kullanılabilir; son söz PostgreSQL transaction ve constraint üzerindedir.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
