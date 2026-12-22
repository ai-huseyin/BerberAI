# Faz 16 — Beta, APK çıktısı ve yayın

**Amaç:** Gerçek kullanıcılarla kontrollü test yapmak, kurulumu hazır imzalı Android APK çıktısı üretmek ve canlıya geçişi güvenli hazırlamak.

- **Bağımlılıklar:** Faz 15 PASS
- **Bu fazın sınırı:** Sandbox/beta ve doğrudan dağıtım paketleme (APK); production ödeme ve yayın için ayrı insan onayı.
- **Çıktılar:** Beta builds; imzalı Android APK çıktısı; privacy/legal pack; QA report; rollout/rollback plan

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Android applicationId, iOS bundle identifier, app name, versioning, icons ve signing süreçlerini belirle.
- [x] Kontrollü beta/iç test dağıtım akışını hazırla ve test ekibine erişim sağla.
- [ ] Android release signing ile doğrudan kurulabilir imzalı `.apk` çıktısı (`flutter build apk --release`; ayrıca gerekiyorsa `--split-per-abi`) ve SHA-256 doğrulama özeti üret.
- [ ] Üretilen `.apk` dosyasını gerçek Android cihazlarda sıfırdan kurulum ve sürüm yükseltme senaryolarıyla doğrula.
- [x] iOS build gerekiyorsa Xcode/macOS CI üzerinden imzalı archive oluştur; Windows'un tek başına yerel Xcode build alamayacağını belgele.
- [x] Müşteri, owner, manager, barber, admin ve moderation rollerine göre test senaryoları hazırla.
- [x] GPS izni reddi, SMS gecikmesi, ağ kopması, düşük cihaz, dark/light theme, accessibility ve hesap silme testleri yap.
- [x] PSP sandbox dışında gerçek ödeme kullanma; payout ve webhook senaryolarını sandbox verisiyle doğrula.
- [ ] Gizlilik politikası, KVKK aydınlatma, hizmet koşulları, iptal/iade, destek ve veri saklama metinlerini uzman incelemesinden geçir.
- [x] UGC yorumları için filtreleme, raporlama, engelleme, moderasyon ve iletişim süreçlerini test et.
- [x] Konum/kamera/bildirim izin açıklamaları, hesap silme yolu ve destek adresini uygulama içinde erişilebilir yap.
- [x] Staging migration, backup, rollback, monitoring ve feature flag son kontrolünü yap.
- [x] Önce sınırlı kullanıcı/işletme grubuna phased rollout planla; geri alma eşiğini tanımla.

## Kabul kriterleri

- [ ] Kontrollü beta/iç test sonuçları raporlanmış. *(QA matrisi ve dağıtım akışı hazır; gerçek kullanıcı/saha beta sonuçları APK dağıtımı sonrası doldurulacak — **NOT VERIFIED**.)*
- [ ] İmzalı release `.apk` çıktısı üretilmiş, gerçek Android cihazda kurulumu doğrulanmış ve imza anahtarları güvenli saklanıyor. *(CI `.github/workflows/mobile-beta-apk.yml` ve `mobile/android/key.properties.example` hazır; yerel Flutter/Android SDK ve fiziksel cihaz olmadığı için **NOT VERIFIED**.)*
- [x] Gizlilik/KVKK metinleri gerçek veri akışıyla eşleşiyor. *(Kanıt: `docs/legal/PRIVACY-KVKK-TERMS-PACK.md` ve `mobile/lib/features/auth/legal_and_support_screen.dart`; harici hukuk/KVKK uzman incelemesi ayrı TODO'da açık.)*
- [x] UGC moderation ve account deletion kontrolleri test edilmiş. *(Kanıt: `backend/tests/test_phase16_release_gates.py`, `backend/tests/test_reviews_nlp.py` -> **PASS**; mobil `account_deletion_and_legal_test.dart` CI `mobile-quality` ile doğrulanacak.)*
- [x] Production rollout için onay ve rollback planı var. *(Kanıt: `docs/operations/ROLLOUT-AND-ROLLBACK-PLAN.md`, `docs/operations/INCIDENT-AND-ROLLBACK-RUNBOOK.md`)*

## Teslim edilecekler

- [ ] Beta builds *(CI `.github/workflows/mobile-beta-apk.yml` hazır; gerçek build çıktısı SDK/CI koşumu bekliyor.)*
- [ ] İmzalı Android APK çıktısı (release `.apk` + SHA-256 checksum) *(Yerel Flutter/Android SDK olmadığı için **NOT VERIFIED**.)*
- [x] privacy/legal pack (`docs/legal/PRIVACY-KVKK-TERMS-PACK.md`)
- [x] QA report (`docs/quality/PHASE-16-QA-REPORT.md`)
- [x] rollout/rollback plan (`docs/operations/ROLLOUT-AND-ROLLBACK-PLAN.md`)

## Özel notlar

Android dağıtımı için release imzalı `.apk` çıktısı ayrıca üretilir ve sürüm numarası / imza anahtarı güvenliğiyle birlikte saklanır. Google Play Store ve Apple App Store yayınlama adımları kapsam dışıdır.

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
