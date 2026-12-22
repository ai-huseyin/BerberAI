# Mobil Yayın, Paket Kimliği ve İmzalama Standardı (Faz 16)

Bu doküman Barber Platform mobil uygulamasının Android ve iOS paket kimliklerini, sürümleme kurallarını, ikon gereksinimlerini ve release imzalama süreçlerini tanımlar.

## 1. Uygulama Kimlikleri ve Adlandırma

| Ortam / Kanal | Android `applicationId` | iOS `bundleIdentifier` | Uygulama Adı |
|---|---|---|---|
| `staging` / Beta | `com.barberplatform.app.beta` | `com.barberplatform.app.beta` | `Barber Platform Beta` |
| `production` | `com.barberplatform.app` | `com.barberplatform.app` | `Barber Platform` |

- `backend/app/core/config.py` içindeki `oidc_apple_client_id` (`com.barberplatform.app`) ile birebir uyumludur.

## 2. Sürümleme (Versioning)

- `mobile/pubspec.yaml` içinde SemVer + monotonik build number kullanılır: `MAJOR.MINOR.PATCH+BUILD_NUMBER` (örn. `0.1.0+1`).
- Her beta veya release dağıtımında `BUILD_NUMBER` (`versionCode` / `CFBundleVersion`) mutlaka artırılır; böylece Android cihazlarda sürüm yükseltme (`adb install -r` veya doğrudan APK güncellemesi) `flutter_secure_storage` oturumunu bozmadan çalışır.

## 3. Uygulama İkonları (App Icons)

- **Android Adaptive Icon:** `1024x1024` kaynak görselden `mdpi` (48px) – `xxxhdpi` (192px) foreground/background katmanları (`mipmap-*`) üretilir; safe-zone %66 merkezde tutulur.
- **iOS AppIcon:** `1024x1024` alfa kanalsız (opaque) PNG + `Contents.json` seti.

## 4. Android Release Signing ve APK Çıktısı

- Release imzalama anahtarı (`.jks` / `.keystore`) ve `key.properties` **asla** Git deposuna eklenmez (`.gitignore` ile engellidir).
- Yerel şablon olarak `mobile/android/key.properties.example` kullanılır; gerçek imzalama CI/CD Secret Manager (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`) üzerinden yapılır.
- Üretilecek APK çıktıları:
  1. Evrensel APK: `flutter build apk --release --dart-define=API_BASE_URL=<staging_or_prod_url>`
  2. ABI bölünmüş APK'lar: `flutter build apk --release --split-per-abi --dart-define=API_BASE_URL=<staging_or_prod_url>`
  3. Bütünlük doğrulaması: `sha256sum build/app/outputs/flutter-apk/*.apk > SHA256SUMS.txt`
- CI otomasyonu: `.github/workflows/mobile-beta-apk.yml` (`workflow_dispatch` ve `beta-v*` etiketleri ile tetiklenir).

## 5. iOS Build ve Windows Kısıtı

- **Windows Kısıtı:** Windows işletim sistemi üzerinde yerel Xcode ve Apple SDK bulunmadığı için imzalı iOS `.ipa` / `.xcarchive` çıktısı **Windows'ta yerel olarak üretilemez**.
- iOS beta/TestFlight archive çıktıları yalnızca **macOS CI runner** (`macos-latest`, Xcode + Apple Distribution Certificate + Provisioning Profile) üzerinden alınır.

## 6. Gerçek Cihaz Kurulum Doğrulama Listesi

1. `SHA256SUMS.txt` ile indirilen `.apk` dosyasının SHA-256 özetini doğrula.
2. Temiz Android cihazda sıfırdan kurulum (`adb install app-release.apk`) yap, giriş/OTP/keşif/randevu akışını test et.
3. `versionCode` artırılmış yeni `.apk` ile yükseltme (`adb install -r app-release.apk`) yap ve oturum/tema tercihlerinin korunduğunu doğrula.
