# Faz 16 — Beta QA ve Test Raporu

**Tarih:** 2026-12-22  
**Kapsam:** Rol bazlı test matrisi, kenar durum (edge-case) testleri, UGC moderasyon, PSP sandbox ve hesap silme doğrulamaları.

## 1. Rol Bazlı Test Senaryoları

| Rol | Senaryo | Doğrulama Yöntemi | Durum |
|---|---|---|---|
| **Müşteri** | OTP giriş, dükkan keşfi, hizmet seçimi, çakışmasız randevu, iptal, yorum yazma | `backend/tests/test_booking_engine.py`, `mobile/test/customer_booking_flow_test.dart` | **PASS** (Otomatik) |
| **Owner** | Dükkan yönetimi, çalışan daveti, hizmet/fiyat/mesai düzenleme, hakediş | `backend/tests/test_shops_and_staff.py`, `mobile/test/shop_management_screen_test.dart` | **PASS** (Otomatik) |
| **Manager** | İşletme takvimi, randevu onay/tamamlama, no-show işaretleme | `backend/tests/test_phase11_trust_loyalty.py`, `mobile/test/barber_calendar_flow_test.dart` | **PASS** (Otomatik) |
| **Barber (Staff)** | Kişisel randevu takvimi, bağlam değiştirme (`ContextSwitcherScreen`) | `mobile/test/theme_and_context_switcher_test.dart` | **PASS** (Otomatik) |
| **Platform Admin** | MFA + Step-up ile admin panel, finansal/güvenlik denetimi | `backend/tests/test_identity_auth.py`, `admin` build/lint/typecheck | **PASS** (Otomatik) |
| **Moderation / Support** | UGC yorum raporlama, engelleme, moderasyon kuyruğu ve itiraz | `backend/tests/test_reviews_nlp.py`, `mobile/test/reviews_flow_test.dart` | **PASS** (Otomatik) |

## 2. Kenar Durum (Edge-Case) ve Uyum Testleri

| Test Alanı | Kapsam | Durum |
|---|---|---|
| **GPS İzni Reddi** | Konum izni reddedildiğinde manuel il/ilçe arama fallback'i (`PermissionType.location`) | **PASS** (`mobile/test/accessibility_and_states_test.dart`) |
| **SMS Gecikmesi / Limit** | OTP yeniden gönderim bekleme süresi ve saatlik SMS istismar limiti | **PASS** (`backend/tests/test_identity_auth.py`) |
| **Ağ Kopması / Hata Durumu** | `AsyncStateView` hata/yeniden dene ve offline token koruma | **PASS** (`mobile/test/api_client_and_security_test.dart`) |
| **Dark / Light Theme & Accessibility** | Koyu/Açık/Sistem tema geçişi ve semantik erişilebilirlik | **PASS** (`mobile/test/accessibility_and_states_test.dart`, `theme_and_context_switcher_test.dart`) |
| **Hesap Silme (KVKK)** | Uygulama içi 2 adımlı silme -> oturum iptali + anonimleştirme | **PASS** (`mobile/test/account_deletion_and_legal_test.dart`, `backend/tests/test_phase16_release_gates.py`) |
| **PSP Sandbox & Webhook** | `PAYMENTS_LIVE_ENABLED=false` kilidi, sandbox kapora/iade/webhook | **PASS** (`backend/tests/test_phase10_payments_ledger.py`, `test_phase16_release_gates.py`) |
| **Gerçek Android Cihaz APK Kurulumu** | İmzalı `.apk` sıfırdan kurulum + sürüm yükseltme + düşük donanım cihaz | **NOT VERIFIED** (Yerel Flutter/Android SDK ve fiziksel cihaz CI/saha testi bekliyor) |
| **Saha Beta Testi (Gerçek Kullanıcı)** | 2-3 pilot dükkan + sınırlı müşteri grubu ile kapalı beta | **NOT VERIFIED** (APK dağıtımı sonrası yürütülecek) |
