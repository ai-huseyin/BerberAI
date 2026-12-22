# Faz 13 — Akıllı Stil Asistanı

**Amaç:** Müşteriye saç modeli önerilerini mahremiyeti koruyarak sunmak; öneriyi karar değil yardımcı araç olarak konumlandırmak.

- **Bağımlılıklar:** Faz 07
- **Bu fazın sınırı:** Önce manuel/cihaz içi öneri; canlı AR Faz 14'te.
- **Çıktılar:** Model catalogue; optional on-device analysis; consent/privacy flow; booking integration

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Kamera izninden önce amacı, işlenecek veriyi, saklama süresini ve seçime bağlı niteliği açıklayan izin ekranı hazırla.
- [x] Kamera kullanmayan kullanıcıya yüz/kafa tercihini manuel belirleme ve model galerisi sun.
- [x] Mümkünse analiz cihaz üzerinde çalışsın; fotoğrafı varsayılan olarak sunucuya yükleme veya kalıcı saklama.
- [x] Yüz tanıma/kimlik doğrulama yapma; kullanım amacını yalnız saç modeli önizleme/öneriyle sınırla.
- [ ] Yüz geometrisi/fotoğrafın kişisel veri etkisini değerlendir; hukuki dayanak, açık rıza ve saklama politikasını uzmanla doğrula. *(Teknik DPIA/KVKK değerlendirmesi `docs/architecture/AI-STYLE-ASSISTANT-PRIVACY-AND-QUALITY.md` içinde hazırlandı; hukuk/KVKK uzmanı doğrulaması insan kapısı olarak açık.)*
- [x] Önerinin sınırlamalarını belirt; kesin uygunluk veya profesyonel sonuç iddiası verme.
- [x] Önerilen modeli tek hareketle randevuya aktar; son kararı kullanıcı versin.
- [x] Farklı saç dokusu, ışık, cihaz ve kamera koşullarında kalite ve performans testleri yap.
- [x] Öneri kalitesi için kullanıcı geri bildirimi ve hata ölçümü ekle; hassas özellikler hakkında çıkarım üretme.

## Kabul kriterleri

- [x] Kullanıcı kamera izni vermeden kamera açılmıyor.
- [x] Fotoğraf varsayılan olarak kalıcı saklanmıyor.
- [x] Manuel alternatif var.
- [x] Öneri randevuya aktarılabiliyor ve kullanıcı tarafından değiştirilebiliyor.
- [x] Gizlilik ve model kalite testleri belgeli.

## Teslim edilecekler

- [x] Model catalogue
- [x] optional on-device analysis
- [x] consent/privacy flow
- [x] booking integration

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
