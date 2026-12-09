# Faz 05 — Hizmet kataloğu ve mesai yönetimi

**Amaç:** Hizmet fiyatı/süresi, kombinasyonlar, çalışan becerileri, vardiya, mola ve izinleri yönetmek.

- **Bağımlılıklar:** Faz 02–04
- **Bu fazın sınırı:** Hizmet ve takvim konfigürasyonu; rezervasyon işlemi Faz 06'da.
- **Çıktılar:** Hizmet kataloğu; çalışan hizmet eşleşmesi; mesai/mola/izin modeli ve ekranları

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Hizmet kategorilerini ve işletme bazlı hizmetleri oluştur: saç, sakal, yıkama, fön, ağda, cilt bakımı vb.
- [ ] Her hizmet için fiyat, para birimi, süre, buffer, aktiflik ve açıklama alanlarını yönet.
- [ ] Çalışan-hizmet eşleşmesi kur; çalışan bazında farklı süre/fiyat destekle.
- [ ] Hizmet kombinasyonlarında toplam süre ve işlem sırasını tanımla; eş zamanlı yapılabilen hizmetleri açıkça modelle.
- [ ] Haftalık çalışma saatlerini çalışan bazında tut; mola, izin, resmi tatil ve tek seferlik istisnaları destekle.
- [ ] İşletmenin varsayılan saatleri ile çalışan takvimi arasındaki öncelik kuralını belirle.
- [ ] Zaman bloklarını timezone-aware hesapla; UTC sakla, yerel saatle göster.
- [ ] Randevuya yansıyan fiyat ve süreyi booking oluşturulurken snapshot olarak sakla; sonradan değişen katalog geçmiş randevuyu değiştirmesin.
- [ ] Çalışan mesaisi/hizmeti değiştiğinde mevcut randevuları sessizce iptal etme; etkilenmiş kayıtları raporla ve işletme onayı gerektir.
- [ ] Geçmiş tarih, mola, izin, kapanış, gece yarısı ve DST sınır testleri ekle.

## Kabul kriterleri

- [ ] Owner/manager hizmet fiyatı ve süresini güncelleyebiliyor.
- [ ] Çalışan bazlı hizmet yeteneği ve süre farkı doğru uygulanıyor.
- [ ] Mola/izin/istisna saatleri uygunluk hesabına dahil ediliyor.
- [ ] Geçmiş booking snapshot alanları katalog değişiminden etkilenmiyor.

## Teslim edilecekler

- [ ] Hizmet kataloğu
- [ ] çalışan hizmet eşleşmesi
- [ ] mesai/mola/izin modeli ve ekranları

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
