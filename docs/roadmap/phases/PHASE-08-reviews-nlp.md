# Faz 08 — Puanlama, yorum ve NLP moderasyonu

**Amaç:** Yalnız gerçek randevu deneyimine bağlı yorumları yayınlamak ve gizlenmiş argo/küfür ile kötüye kullanımı denetlemek.

- **Bağımlılıklar:** Faz 03, 06–07
- **Bu fazın sınırı:** Review backend, moderation workflow ve UI; model mükemmelliği iddiası yok.
- **Çıktılar:** Review API; NLP normalization/test suite; moderation queue; report/block/appeal screens

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Yorum yazma hakkını tamamlanmış randevuya bağla; aynı booking için tek değerlendirme kısıtı ekle.
- [x] 1–5 yıldız ve metin yorumu al; puanlama ile yorum metnini ayrı alan/izinlerle yönet.
- [x] Herkese açık görünümde yorum sahibini anonim/pseudonymous göster; platform erişimini görev bazlı sınırla ve “tam anonim” vaadinden kaçın.
- [x] NLP denetimini backend üzerinde uygula; mobil filtreyi tek savunma olarak kullanma.
- [x] Unicode NFKC, Türkçe i/ı ve büyük/küçük harf normalizasyonu, noktalama/boşluk varyasyonları ve tekrar karakterleri için normalize katmanı tasarla.
- [x] Benzer karakter, rakam-harf ikamesi, harf arası noktalama ve boşlukla gizleme test vakaları oluştur.
- [x] Türkçe sözlük/kurallar + bağlam sınıflandırıcısı + insan moderasyonu şeklinde katmanlı yaklaşım kullan.
- [x] Kararları `approved`, `review_required`, `rejected` gibi durumlara ayır; şüpheli yorum otomatik yayınlanmasın.
- [x] Yanlış pozitif/negatif ölç; kelime listesiyle bağlamı ayır; kullanıcıya yorumu düzenleyip yeniden gönderme olanağı ver.
- [x] Yorum şikâyeti, kullanıcı engelleme, itiraz ve moderatör kararlarını kaydet.
- [x] Kullanıcı güvenliği ve içerik moderasyonu için raporla/engelle/destek iletişimi ve moderasyon SLA tanımla.
- [x] Ham yorumları gereksiz loglama; moderasyon girdisi ve çıktısı için saklama/erişim süresi tanımla.

## Kabul kriterleri

- [x] Tamamlanmamış randevuya yorum yazılamıyor.
- [x] Gizlenmiş kelime test kümesi uygulanıyor ve şüpheli metin yayınlanmıyor.
- [x] Moderasyon itirazı, report/block ve admin incelemesi çalışıyor.
- [x] Anonimlik kullanıcıya doğru anlatılıyor; iç erişim sınırlı ve denetlenebilir.

## Teslim edilecekler

- [x] Review API
- [x] NLP normalization/test suite
- [x] moderation queue
- [x] report/block/appeal screens

## Özel notlar

Hiçbir NLP sistemi her yazım biçimindeki hakaret veya argoyu yüzde yüz yakalayamaz. Üretim kararı, ölçülen hata oranları ve insan inceleme prosedürüyle yönetilmelidir.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
