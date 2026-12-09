# Faz 07 — Mobil uygulama ve ana kullanıcı deneyimi

**Amaç:** Müşteri ve işletme çalışanları için iOS/Android üzerinde anlaşılır, erişilebilir ve sağlam ana akışları sunmak.

- **Bağımlılıklar:** Faz 03–06
- **Bu fazın sınırı:** Flutter mobil istemci, API entegrasyonu ve UX; ödeme/AI/AR sonraki fazlarda.
- **Çıktılar:** Flutter client; müşteri/berber akışları; UI component set; mobil testler

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Flutter uygulama iskeleti, navigation, feature-folder mimarisi, tema tokenları ve API client oluştur.
- [ ] Kullanıcı birden fazla role sahipse güvenli rol/işletme bağlamı seçimi ve rol değiştirme akışı yap.
- [ ] Dark mode varsayılan; light mode tercihi ve sistem teması seçeneği sun.
- [ ] Müşteri: kayıt/giriş, konum izni veya manuel arama, yakındaki berber listesi/harita, dükkan profili, usta/hizmet seçimi, boş saatler, randevu al ve randevularım akışlarını yap.
- [ ] Berber/owner: bugünün takvimi, randevu detayları, onay/ret, çalışan seçimi ve dükkan/hizmet yönetim girişlerini yap.
- [ ] Takvimde dolu/boş/beklemede durumunu renk + metin/ikonla anlat; renk tek gösterge olmasın.
- [ ] Her ekranda loading, empty, error, offline, permission denied, retry ve validation durumlarını tasarla.
- [ ] API cevabını güvenlik otoritesi kabul et; istemci zamanı/fiyatı/müsaitliği otorite yapma.
- [ ] Oturum tokenlarını platform güvenli saklamada tut; log/analytics içine token ve PII koyma.
- [ ] Büyük yazı, screen reader, kontrast, touch target, klavye ve erişilebilir form etiketlerini test et.
- [ ] Kritik akışlarda widget/unit ve integration testleri ekle; gerçek cihaz boyutlarını doğrula.
- [ ] GPS/camera/notification izinlerini yalnız ihtiyaç anında ve amacını açıklayarak iste; reddedilince alternatif sun.

## Kabul kriterleri

- [ ] Müşteri randevu akışı baştan sona staging API ile tamamlanıyor.
- [ ] Berber günlük takvimi ve randevu aksiyonları doğru yetkiyle çalışıyor.
- [ ] Dark/light tema, erişilebilir durumlar ve izin reddi alternatifleri mevcut.
- [ ] Kritik mobil akışların testleri geçiyor.

## Teslim edilecekler

- [ ] Flutter client
- [ ] müşteri/berber akışları
- [ ] UI component set
- [ ] mobil testler

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
