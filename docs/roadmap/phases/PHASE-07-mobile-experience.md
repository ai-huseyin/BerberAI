# Faz 07 — Mobil uygulama ve ana kullanıcı deneyimi

**Amaç:** Müşteri ve işletme çalışanları için iOS/Android üzerinde anlaşılır, erişilebilir ve sağlam ana akışları sunmak.

- **Bağımlılıklar:** Faz 03–06
- **Bu fazın sınırı:** Flutter mobil istemci, API entegrasyonu ve UX; ödeme/AI/AR sonraki fazlarda.
- **Çıktılar:** Flutter client; müşteri/berber akışları; UI component set; mobil testler

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Flutter uygulama iskeleti, navigation, feature-folder mimarisi, tema tokenları ve API client oluştur. *(Kanıt: `mobile/lib/main.dart`, `mobile/lib/core/theme/app_theme.dart`, `mobile/lib/core/network/api_client.dart`)*
- [x] Kullanıcı birden fazla role sahipse güvenli rol/işletme bağlamı seçimi ve rol değiştirme akışı yap. *(Kanıt: `mobile/lib/core/auth/session_controller.dart`, `mobile/lib/features/auth/context_switcher_screen.dart`)*
- [x] Dark mode varsayılan; light mode tercihi ve sistem teması seçeneği sun. *(Kanıt: `mobile/lib/core/theme/app_theme.dart`, `mobile/lib/main.dart`)*
- [x] Müşteri: kayıt/giriş, konum izni veya manuel arama, yakındaki berber listesi/harita, dükkan profili, usta/hizmet seçimi, boş saatler, randevu al ve randevularım akışlarını yap. *(Kanıt: `mobile/lib/features/auth/login_screen.dart`, `mobile/lib/features/customer/*.dart`)*
- [x] Berber/owner: bugünün takvimi, randevu detayları, onay/ret, çalışan seçimi ve dükkan/hizmet yönetim girişlerini yap. *(Kanıt: `mobile/lib/features/barber/*.dart`)*
- [x] Takvimde dolu/boş/beklemede durumunu renk + metin/ikonla anlat; renk tek gösterge olmasın. *(Kanıt: `mobile/lib/core/widgets/status_badge.dart`)*
- [x] Her ekranda loading, empty, error, offline, permission denied, retry ve validation durumlarını tasarla. *(Kanıt: `mobile/lib/core/widgets/async_state_view.dart`)*
- [x] API cevabını güvenlik otoritesi kabul et; istemci zamanı/fiyatı/müsaitliği otorite yapma. *(Kanıt: `mobile/lib/core/network/api_client.dart`, `mobile/lib/features/customer/customer_repository.dart`, `mobile/lib/features/barber/barber_repository.dart`)*
- [x] Oturum tokenlarını platform güvenli saklamada tut; log/analytics içine token ve PII koyma. *(Kanıt: `mobile/lib/core/auth/secure_token_storage.dart`, `mobile/lib/core/network/safe_logger.dart`)*
- [ ] Büyük yazı, screen reader, kontrast, touch target, klavye ve erişilebilir form etiketlerini test et. *(Test dosyası `mobile/test/accessibility_and_states_test.dart` yazıldı; yerel Flutter SDK olmadığı için çalıştırma **NOT VERIFIED** — CI `mobile-quality` bekleniyor.)*
- [ ] Kritik akışlarda widget/unit ve integration testleri ekle; gerçek cihaz boyutlarını doğrula. *(Testler `mobile/test/*.dart` yazıldı; yerel Flutter SDK ve fiziksel cihaz olmadığı için çalıştırma **NOT VERIFIED**.)*
- [x] GPS/camera/notification izinlerini yalnız ihtiyaç anında ve amacını açıklayarak iste; reddedilince alternatif sun. *(Kanıt: `mobile/lib/core/permissions/permission_handler.dart`, `mobile/lib/features/customer/shop_discovery_screen.dart`)*

## Kabul kriterleri

- [ ] Müşteri randevu akışı baştan sona staging API ile tamamlanıyor. *(**NOT VERIFIED** — `FakeApiTransport` ile `customer_booking_flow_test.dart` yazıldı; canlı staging API ve yerel Flutter SDK yok.)*
- [ ] Berber günlük takvimi ve randevu aksiyonları doğru yetkiyle çalışıyor. *(**NOT VERIFIED** — `barber_calendar_flow_test.dart` yazıldı; CI `mobile-quality` koşumu bekleniyor.)*
- [ ] Dark/light tema, erişilebilir durumlar ve izin reddi alternatifleri mevcut. *(Kod ve `accessibility_and_states_test.dart` + `theme_and_context_switcher_test.dart` mevcut; yerel `flutter test` **NOT VERIFIED**.)*
- [ ] Kritik mobil akışların testleri geçiyor. *(**NOT VERIFIED** — Yerelde Flutter SDK yok; CI `mobile-quality` job'ı ile doğrulanacak.)*

## Teslim edilecekler

- [x] Flutter client (`mobile/lib/main.dart`, `mobile/lib/core/`)
- [x] müşteri/berber akışları (`mobile/lib/features/customer/`, `mobile/lib/features/barber/`)
- [x] UI component set (`mobile/lib/core/widgets/`, `mobile/lib/core/theme/`)
- [ ] mobil testler *(Test dosyaları `mobile/test/*.dart` mevcut; yerel `flutter test` koşumu **NOT VERIFIED**.)*

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
