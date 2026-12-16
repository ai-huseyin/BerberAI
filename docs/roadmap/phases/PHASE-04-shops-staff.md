# Faz 04 — İşletme ve çalışan yönetimi

**Amaç:** Berber işletmesi, çalışan profilleri, üyelikler ve dükkan bilgilerinin güvenli yönetimini kurmak.

- **Bağımlılıklar:** Faz 02–03
- **Bu fazın sınırı:** İşletme ve ekip yönetimi; fiyat/mesai ayrıntısı Faz 05'te.
- **Çıktılar:** Shop/staff API ve ekranları; üyelik izin matrisi; güvenli medya yükleme akışı

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] İşletme oluşturma, taslak/yayında/askıda durumlarını ve sahiplik ilişkisini uygula.
- [x] Dükkan adı, açıklama, adres, koordinat, timezone ve iletişim bilgilerini kaydet; konumu sonradan düzenlenebilir yap.
- [x] GPS izni reddedilirse manuel adres/pin konumu sun.
- [x] Fotoğraf yüklemede MIME ve dosya imzası doğrulaması, boyut sınırı, güvenli nesne adı, zararlı dosya taraması ve EXIF/GPS metadata temizliği uygula.
- [x] Fotoğrafları object storage üzerinde tut; SQL içine binary dosya koyma; süreli signed URL/CDN erişimi kullan.
- [x] İşletme sahibinin çalışan daveti oluşturmasını sağla; tek kullanımlık ve süreli davet linki/kodu kullan.
- [x] Owner, manager, barber/worker izinlerini en az ayrıcalık prensibiyle tanımla.
- [x] Çalışanın birden çok işletmede çalışabilmesini ve üyelikten ayrılma/askıya alma akışını ele al.
- [x] Sahiplik devri, işletme kapatma ve personel ayrılma senaryolarını tasarla.
- [x] İşletme profilinin sahte/yanlış bilgi bildirimini ve admin inceleme akışını ekle.
- [x] Müşteriye açık dükkan sayfası için yalnızca yayınlanabilir alanları sun; özel personel/finans alanlarını sızdırma.

## Kabul kriterleri

- [x] Owner yalnızca kendi işletmesini ve yetkili çalışanlarını yönetebiliyor.
- [x] Çalışan daveti tek kullanımlık ve süreli.
- [x] Fotoğraf yükleme kontrolleri ve EXIF temizliği test edilmiş.
- [x] Başka işletmenin çalışanı veya profili değiştirilemiyor.

## Teslim edilecekler

- [x] Shop/staff API ve ekranları
- [x] üyelik izin matrisi
- [x] güvenli medya yükleme akışı

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
