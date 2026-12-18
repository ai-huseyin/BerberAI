# Faz 05 — Hizmet kataloğu ve mesai yönetimi

**Amaç:** Hizmet fiyatı/süresi, kombinasyonlar, çalışan becerileri, vardiya, mola ve izinleri yönetmek.

- **Bağımlılıklar:** Faz 02–04
- **Bu fazın sınırı:** Hizmet ve takvim konfigürasyonu; rezervasyon işlemi Faz 06'da.
- **Çıktılar:** Hizmet kataloğu; çalışan hizmet eşleşmesi; mesai/mola/izin modeli ve ekranları

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Hizmet kategorilerini ve işletme bazlı hizmetleri oluştur: saç, sakal, yıkama, fön, ağda, cilt bakımı vb.
- [x] Her hizmet için fiyat, para birimi, süre, buffer, aktiflik ve açıklama alanlarını yönet.
- [x] Çalışan-hizmet eşleşmesi kur; çalışan bazında farklı süre/fiyat destekle.
- [x] Hizmet kombinasyonlarında toplam süre ve işlem sırasını tanımla; eş zamanlı yapılabilen hizmetleri açıkça modelle.
- [x] Haftalık çalışma saatlerini çalışan bazında tut; mola, izin, resmi tatil ve tek seferlik istisnaları destekle.
- [x] İşletmenin varsayılan saatleri ile çalışan takvimi arasındaki öncelik kuralını belirle.
- [x] Zaman bloklarını timezone-aware hesapla; UTC sakla, yerel saatle göster.
- [x] Randevuya yansıyan fiyat ve süreyi booking oluşturulurken snapshot olarak sakla; sonradan değişen katalog geçmiş randevuyu değiştirmesin.
- [x] Çalışan mesaisi/hizmeti değiştiğinde mevcut randevuları sessizce iptal etme; etkilenmiş kayıtları raporla ve işletme onayı gerektir.
- [x] Geçmiş tarih, mola, izin, kapanış, gece yarısı ve DST sınır testleri ekle.

## Kabul kriterleri

- [x] Owner/manager hizmet fiyatı ve süresini güncelleyebiliyor.
- [x] Çalışan bazlı hizmet yeteneği ve süre farkı doğru uygulanıyor.
- [x] Mola/izin/istisna saatleri uygunluk hesabına dahil ediliyor.
- [x] Geçmiş booking snapshot alanları katalog değişiminden etkilenmiyor.

## Teslim edilecekler

- [x] Hizmet kataloğu
- [x] çalışan hizmet eşleşmesi
- [x] mesai/mola/izin modeli ve ekranları

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
