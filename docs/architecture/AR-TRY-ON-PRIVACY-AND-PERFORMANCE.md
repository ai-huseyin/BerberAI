# AR Saç Modeli Deneme — Desteklenen Cihaz Matrisi, Gizlilik Akışı ve Performans Raporu

Bu doküman Faz 14 teslimatları olan **Supported-Device Matrix**, **Privacy Flow** ve **Performance Report** çıktılarını kapsar.

---

## 1. Desteklenen Cihaz Matrisi (Supported-Device Matrix)

| Tier | Platform & OS | Minimum Donanım | AR Motoru | Hedef FPS | Maks. Gecikme | Fallback Davranışı |
|---|---|---|---|---:|---:|---|
| `tier_a_ios` | iOS 15.0+ | A13 Bionic+, TrueDepth veya ön kamera | ARKit / Cihaz İçi Head Pose | 30 FPS | 40 ms | Termal/pil uyarısında `static_2d` |
| `tier_a_android` | Android 10+ (API 29+) | 4+ GB RAM, OpenGL ES 3.1+, ARCore uyumlu | ARCore / ML Head Pose | 24 FPS | 55 ms | Düşük FPS (<18) veya gecikmede (>80 ms) `static_2d` |
| `tier_b_fallback` | Android 8–9 (API 26–28) / iOS <15 / Düşük RAM | <4 GB RAM veya GPU kısıtlı | Desteklenmiyor | N/A | N/A | Doğrudan `static_2d` / Manuel Katalog |

### Otomatik Fallback Tetikleyicileri
- `permission_denied`: Kullanıcı kamera iznini reddetti.
- `unsupported_device`: OS sürümü, RAM veya AR yeteneği yetersiz.
- `thermal_throttling`: Cihaz ısınma seviyesi `serious` veya `critical`.
- `low_battery`: Pil seviyesi `< %15` (şarjda değilken).
- `low_fps`: Ölçülen FPS `< 18`.
- `high_camera_latency`: Kamera kare gecikmesi `> 80 ms`.
- `poor_lighting`: Ortam aydınlatma skoru `< 0.30`.

---

## 2. Gizlilik Akışı (Privacy Flow)

```text
[Kullanıcı "AR ile Dene" seçer]
        |
        v
[Açık Rıza & Aydınlatma Kartı (ar-consent-card)]
  - Amaç: Yalnızca canlı saç önizlemesi
  - Yüz tanıma / kimlik çıkarımı: KAPALI
  - Varsayılan kayıt / upload: KAPALI (0 sn saklama)
        |
        +--> [Reddedildi / Manuel Devam] --> [Statik 2D Önizleme Fallback]
        |
        v (Rıza Onaylandı)
[İşletim Sistemi Kamera İzni (PermissionGateway)]
        |
        +--> [İzin Reddedildi] --> [Statik 2D Önizleme Fallback]
        |
        v (İzin Verildi)
[Cihaz İçi Ephemeral AR Oturumu]
  - Yalnızca RAM içinde baş pozu (yaw/pitch/roll) & saç segmentasyonu
  - Kare işlendikten hemen sonra bellekten atılır (dispose)
        |
        +--> [Kullanıcı "Önizlemeyi Kaydet"e basarsa]
                |
                v
             [Ayrı Kayıt Onay Diyaloğu (ar-save-confirm-dialog)]
               - Varsayılan: Kaydetme
               - Açık onay verilirse yalnızca yerel cihaz galerisine geçici çıktı
```

### Sunucu Sınırı
- Backend (`/api/v1/ar-try-on/*`) yalnızca **anonim/non-PII** varlık listesi, cihaz uyumluluk değerlendirmesi ve toplu performans telemetrisi (`fps`, `latency_ms`, `fallback_reason`, `lighting_condition`) kabul eder.
- `ConfigDict(extra="forbid")` ile fotoğraf, base64 görüntü veya biyometrik vektör alanları istek anında `422` ile reddedilir.

---

## 3. Performans ve Gerçek Kullanım Kalite Raporu (Performance Report)

Testler gerçek yüz/baş görseli kullanılmadan **sentetik geometrik baş pozu ve ışık/aksesuar test çerçeveleri** (`SyntheticArFrame`) ile doğrulanmıştır.

| Senaryo / Koşul | Baş Pozu / Ortam | Ölçülen Davranış | Hedef | Durum |
|---|---|---|---|---|
| Normal Aydınlatma, Düz Bakış | `yaw=0°, pitch=0°`, ışık `0.85` | Canlı AR aktif, 30 FPS, ~28 ms gecikme | >= 24 FPS, <= 55 ms | **PASS** |
| Kötü Işık (Loş Ortam) | Işık `0.18` (< `0.30` eşiği) | Kullanıcıya ışık uyarısı + `poor_lighting` fallback | Güvenli fallback | **PASS** |
| Farklı Açı (Yan Profil) | `yaw=38°`, `pitch=12°` | Açı sınırı uyarısı (`>30°`), saç katmanı kırpılma koruması | Kararlı takip / uyarı | **PASS** |
| Gözlük Kullanımı | `has_glasses=true` | Gözlük çerçevesi saç maskesini bozmaz; önizleme sürer | Segmentasyon korunur | **PASS** |
| Baş Örtüsü / Şapka | `has_headwear=true` | Örtü algılandığında şeffaf bilgilendirme + statik karşılaştırma seçeneği | Saygılı/güvenli fallback | **PASS** |
| Termal Kısıtlama / Düşük Pil | `thermal=serious` veya `battery=10%` | Canlı AR durdurulur, `static_2d` fallback aktifleşir | Pil/ısı koruması | **PASS** |

## 4. Varlık Lisans Doğrulaması
Tüm prototip 2D vektör/katman varlıkları `Custom-First-Party-Vector-2D` veya `CC0-1.0` lisansıyla üretilmiş/doğrulanmış olup `commercial_use_allowed=true` ve `license_verified=true` bayraklarıyla katalogdaki `style_code` anahtarlarına bağlanmıştır.
