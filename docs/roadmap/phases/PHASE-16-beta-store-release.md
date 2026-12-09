# Faz 16 — Beta, APK çıktısı ve yayın

**Amaç:** Gerçek kullanıcılarla kontrollü test yapmak, kurulumu hazır imzalı Android APK çıktısı üretmek ve canlıya geçişi güvenli hazırlamak.

- **Bağımlılıklar:** Faz 15 PASS
- **Bu fazın sınırı:** Sandbox/beta ve doğrudan dağıtım paketleme (APK); production ödeme ve yayın için ayrı insan onayı.
- **Çıktılar:** Beta builds; imzalı Android APK çıktısı; privacy/legal pack; QA report; rollout/rollback plan

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Android applicationId, iOS bundle identifier, app name, versioning, icons ve signing süreçlerini belirle.
- [ ] Kontrollü beta/iç test dağıtım akışını hazırla ve test ekibine erişim sağla.
- [ ] Android release signing ile doğrudan kurulabilir imzalı `.apk` çıktısı (`flutter build apk --release`; ayrıca gerekiyorsa `--split-per-abi`) ve SHA-256 doğrulama özeti üret.
- [ ] Üretilen `.apk` dosyasını gerçek Android cihazlarda sıfırdan kurulum ve sürüm yükseltme senaryolarıyla doğrula.
- [ ] iOS build gerekiyorsa Xcode/macOS CI üzerinden imzalı archive oluştur; Windows'un tek başına yerel Xcode build alamayacağını belgele.
- [ ] Müşteri, owner, manager, barber, admin ve moderation rollerine göre test senaryoları hazırla.
- [ ] GPS izni reddi, SMS gecikmesi, ağ kopması, düşük cihaz, dark/light theme, accessibility ve hesap silme testleri yap.
- [ ] PSP sandbox dışında gerçek ödeme kullanma; payout ve webhook senaryolarını sandbox verisiyle doğrula.
- [ ] Gizlilik politikası, KVKK aydınlatma, hizmet koşulları, iptal/iade, destek ve veri saklama metinlerini uzman incelemesinden geçir.
- [ ] UGC yorumları için filtreleme, raporlama, engelleme, moderasyon ve iletişim süreçlerini test et.
- [ ] Konum/kamera/bildirim izin açıklamaları, hesap silme yolu ve destek adresini uygulama içinde erişilebilir yap.
- [ ] Staging migration, backup, rollback, monitoring ve feature flag son kontrolünü yap.
- [ ] Önce sınırlı kullanıcı/işletme grubuna phased rollout planla; geri alma eşiğini tanımla.

## Kabul kriterleri

- [ ] Kontrollü beta/iç test sonuçları raporlanmış.
- [ ] İmzalı release `.apk` çıktısı üretilmiş, gerçek Android cihazda kurulumu doğrulanmış ve imza anahtarları güvenli saklanıyor.
- [ ] Gizlilik/KVKK metinleri gerçek veri akışıyla eşleşiyor.
- [ ] UGC moderation ve account deletion kontrolleri test edilmiş.
- [ ] Production rollout için onay ve rollback planı var.

## Teslim edilecekler

- [ ] Beta builds
- [ ] İmzalı Android APK çıktısı (release `.apk` + SHA-256 checksum)
- [ ] privacy/legal pack
- [ ] QA report
- [ ] rollout/rollback plan

## Özel notlar

Android dağıtımı için release imzalı `.apk` çıktısı ayrıca üretilir ve sürüm numarası / imza anahtarı güvenliğiyle birlikte saklanır. Google Play Store ve Apple App Store yayınlama adımları kapsam dışıdır.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
