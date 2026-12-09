# Faz 08 — Puanlama, yorum ve NLP moderasyonu

**Amaç:** Yalnız gerçek randevu deneyimine bağlı yorumları yayınlamak ve gizlenmiş argo/küfür ile kötüye kullanımı denetlemek.

- **Bağımlılıklar:** Faz 03, 06–07
- **Bu fazın sınırı:** Review backend, moderation workflow ve UI; model mükemmelliği iddiası yok.
- **Çıktılar:** Review API; NLP normalization/test suite; moderation queue; report/block/appeal screens

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Yorum yazma hakkını tamamlanmış randevuya bağla; aynı booking için tek değerlendirme kısıtı ekle.
- [ ] 1–5 yıldız ve metin yorumu al; puanlama ile yorum metnini ayrı alan/izinlerle yönet.
- [ ] Herkese açık görünümde yorum sahibini anonim/pseudonymous göster; platform erişimini görev bazlı sınırla ve “tam anonim” vaadinden kaçın.
- [ ] NLP denetimini backend üzerinde uygula; mobil filtreyi tek savunma olarak kullanma.
- [ ] Unicode NFKC, Türkçe i/ı ve büyük/küçük harf normalizasyonu, noktalama/boşluk varyasyonları ve tekrar karakterleri için normalize katmanı tasarla.
- [ ] Benzer karakter, rakam-harf ikamesi, harf arası noktalama ve boşlukla gizleme test vakaları oluştur.
- [ ] Türkçe sözlük/kurallar + bağlam sınıflandırıcısı + insan moderasyonu şeklinde katmanlı yaklaşım kullan.
- [ ] Kararları `approved`, `review_required`, `rejected` gibi durumlara ayır; şüpheli yorum otomatik yayınlanmasın.
- [ ] Yanlış pozitif/negatif ölç; kelime listesiyle bağlamı ayır; kullanıcıya yorumu düzenleyip yeniden gönderme olanağı ver.
- [ ] Yorum şikâyeti, kullanıcı engelleme, itiraz ve moderatör kararlarını kaydet.
- [ ] Kullanıcı güvenliği ve içerik moderasyonu için raporla/engelle/destek iletişimi ve moderasyon SLA tanımla.
- [ ] Ham yorumları gereksiz loglama; moderasyon girdisi ve çıktısı için saklama/erişim süresi tanımla.

## Kabul kriterleri

- [ ] Tamamlanmamış randevuya yorum yazılamıyor.
- [ ] Gizlenmiş kelime test kümesi uygulanıyor ve şüpheli metin yayınlanmıyor.
- [ ] Moderasyon itirazı, report/block ve admin incelemesi çalışıyor.
- [ ] Anonimlik kullanıcıya doğru anlatılıyor; iç erişim sınırlı ve denetlenebilir.

## Teslim edilecekler

- [ ] Review API
- [ ] NLP normalization/test suite
- [ ] moderation queue
- [ ] report/block/appeal screens

## Özel notlar

Hiçbir NLP sistemi her yazım biçimindeki hakaret veya argoyu yüzde yüz yakalayamaz. Üretim kararı, ölçülen hata oranları ve insan inceleme prosedürüyle yönetilmelidir.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
