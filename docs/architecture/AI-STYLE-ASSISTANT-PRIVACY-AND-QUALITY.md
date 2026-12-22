# Akıllı Stil Asistanı — Mahremiyet (KVKK / DPIA) ve Kalite Test Politikası

Bu doküman, Faz 13 kapsamındaki **Akıllı Stil Asistanı** özelliğinin kişisel veri koruma tasarımını (Privacy by Design), veri işleme sınırlarını ve kalite/performans test matrisini tanımlar.

## 1. Veri İşleme Sınırları ve Amaç Kısıtı

| Kural | Uygulama Kanıtı |
|---|---|
| **Kamera izni öncesi aydınlatma** | `StyleAssistantScreen` (`mobile/lib/features/style_assistant/style_assistant_screen.dart`), `PermissionType.camera` çağrısından önce `style-consent-card` üzerinden amaç, işlenen veri, saklama süresi (0 sn) ve seçime bağlı niteliği gösterir. |
| **Varsayılan sıfır sunucu saklama** | `OnDeviceStyleAnalyzer` (`mobile/lib/features/style_assistant/on_device_style_analyzer.dart`) geçici çerçeve metriklerini yalnızca cihaz belleğinde işler (`finally { sample.dispose(); }`); fotoğraf diske yazılmaz, sunucuya yüklenmez (`server_photo_retention_seconds = 0`). |
| **Yüz tanıma / kimlik doğrulama yasağı** | Biyometrik şablon veya kimlik eşleştirme üretilmez (`faceRecognitionPerformed = false`). Kullanım amacı yalnızca saç modeli önerisi ve randevu notu önizlemesidir. |
| **Hassas özellik çıkarımı yasağı** | Irk, etnik köken, yaş, cinsiyet veya sağlık durumu gibi hassas nitelikler hakkında çıkarım yapılmaz; backend `StyleRecommendationRequest` ve `StyleFeedbackRequest` (`ConfigDict(extra="forbid")`) ekstra/hassas alanları `422` ile reddeder. |
| **Manuel alternatif** | Kamera kullanmak istemeyen veya izin vermeyen kullanıcılar için `Manuel Seçim & Galeri` sekmesi her zaman açıktır. |
| **Sınırlamalar ve son karar** | Tüm katalog ve öneri yanıtlarında kesin uygunluk veya profesyonel sonuç garantisi verilmediği belirtilir; randevuya aktarılan `HairModelBookingDraft` müşteri tarafından düzenlenebilir veya kaldırılabilir. |

## 2. KVKK / DPIA Özeti (Teknik Değerlendirme)

- **Hukuki Dayanak:** İsteğe bağlı cihaz içi kamera analizi için KVKK Madde 5/1 kapsamında **açık rıza** (izin öncesi aydınlatma + kullanıcı onayı); manuel seçim için sözleşmenin kurulması/hizmet sunumu (yalnızca anonim tercih parametreleri).
- **Veri Minimizasyonu:** Sunucuya fotoğraf veya ham yüz geometrisi gönderilmez. Yalnızca randevu oluşturma anında kullanıcının bilerek seçtiği `hair_model` (`style_name`, `reference_code`, `notes`) metin özeti randevu kaydına eklenir.
- **Kalite Geri Bildirimi:** `/api/v1/style-assistant/feedback` yalnızca `style_code`, `input_mode`, `helpful`, `issue_category`, `hair_texture`, `lighting_condition` ve `on_device_latency_ms` gibi PII içermeyen toplu metrikleri kabul eder.
- **İnsan / Hukuk Uzmanı Kapısı:** Canlıya çıkış öncesi (Faz 15/16) aydınlatma metninin KVKK/hukuk danışmanı tarafından onaylanması gerekir.

## 3. Kalite ve Performans Test Matrisi

| Koşul / Boyut | Test Kapsamı | Beklenen Davranış |
|---|---|---|
| **Saç Dokuları (`straight`, `wavy`, `curly`, `coily`)** | `test_style_catalogue_covers_diverse_textures_and_privacy_notice`, `style_assistant_test.dart` | Her 4 doku için katalog kapsama ve cihaz içi analiz desteği. |
| **Işık Koşulları (`low`, `normal`, `bright`)** | `OnDeviceStyleAnalyzer` birim testleri (`style_assistant_test.dart`) | Düşük/aşırı parlak ışıkta `qualityPassed = false` ve açıklayıcı Türkçe uyarı + manuel yönlendirme. |
| **Cihaz / Kamera Seviyesi (`budget`, `standard`, `flagship`)** | `OnDeviceStyleAnalyzer` + `on_device_latency_ms` metriği | Düşük çözünürlük/bulanıklıkta zarif bozulma (graceful degradation) ve bellek temizliği (`sample.isDisposed == true`). |
