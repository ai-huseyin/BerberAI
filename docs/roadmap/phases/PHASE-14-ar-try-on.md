# Faz 14 — AR saç modeli deneme

**Amaç:** Uyumlu cihazlarda saç modeli önizlemesini gerçek zamanlı ve gizlilik odaklı sunmak.

- **Bağımlılıklar:** Faz 13
- **Bu fazın sınırı:** AR teknik prototipi ve desteklenen cihaz listesi; tanıma/kimlik belirleme yok.
- **Çıktılar:** AR prototype; supported-device matrix; privacy flow; performance report

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Önce küçük cihaz/OS matrisiyle teknoloji spike ve prototip yap; maliyet/performans sonucu ADR yaz.
- [ ] Saç segmentasyonu, baş pozu ve landmark takibini yalnız önizleme amacıyla uygula; kişiyi tanıma/kimlik çıkarma yapma.
- [ ] Kullanılan 2D/3D saç varlıklarının lisans ve ticari kullanım hakkını doğrula.
- [ ] Kamera görüntüsünü varsayılan olarak kaydetme veya upload etme; kullanıcı açıkça kaydet derse ayrı onay göster.
- [ ] İzin reddi, düşük cihaz, ısınma, pil tüketimi, FPS ve kamera gecikmesi için fallback tasarla.
- [ ] Önizleme varlığını saç modeli kataloğuna ve randevu seçimine bağla.
- [ ] Gerçek yüz/baş görüntülerini test fixture veya log içine koyma; sentetik/test görseli kullan.
- [ ] Kötü ışık, farklı açı, gözlük/baş örtüsü gibi gerçek kullanım koşullarında kalite testi yap.

## Kabul kriterleri

- [ ] AR yalnız kullanıcı izniyle başlıyor.
- [ ] Görüntü varsayılan olarak kalıcı depolanmıyor.
- [ ] Desteklenmeyen cihazda statik/manuel fallback var.
- [ ] FPS, pil ve gecikme hedefleri ölçülmüş.
- [ ] Varlık lisansı doğrulanmış.

## Teslim edilecekler

- [ ] AR prototype
- [ ] supported-device matrix
- [ ] privacy flow
- [ ] performance report

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
