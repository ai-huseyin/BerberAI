# ADR-0006: On-Device Ephemeral AR Hair Try-On Prototype

- **Durum:** Kabul Edildi (Prototip — Faz 14)
- **Tarih:** 2026-12-22
- **İlgili Faz:** Faz 14 — AR Saç Modeli Deneme

## Bağlam
Faz 13'te sunulan gizlilik öncelikli stil asistanının ardından müşterilerin saç modellerini gerçek zamanlı olarak baş pozu üzerinde önizleyebilmesi hedeflenmektedir. Ancak canlı video akışının sunucuya gönderilmesi yüksek bant genişliği/GPU maliyeti, yüksek gecikme (>250 ms) ve KVKK/biyometrik veri riski doğurur.

## Teknoloji Spike ve Küçük Cihaz/OS Matrisi
| Cihaz / OS Sınıfı | Platform API | Hedef FPS | Kamera Gecikmesi | Tahmini Pil / Isınma | Karar |
|---|---|---:|---:|---|---|
| iOS 15+ (iPhone 12 / A14+) | ARKit Face Tracking + Metal 2D/3D Overlay | 30 FPS | <= 35 ms | Düşük-Orta | **Desteklenir (Canlı AR)** |
| Android 10+ (API 29+, Snapdragon 7xx+ / ARCore Depth) | ARCore / ML Kit Head Pose + Canvas Overlay | 24–30 FPS | <= 45 ms | Orta | **Desteklenir (Canlı AR)** |
| Android 8–9 (API 26–28) veya Düşük RAM (<4 GB) | Statik 2D / Manuel Baş Çerçevesi | N/A | N/A | Düşük | **Fallback (Statik Önizleme)** |
| İzin Reddi / Termal Kısıtlama / Düşük Pil (<%15) | Statik 2D / Stil Kartı | N/A | N/A | Minimum | **Otomatik Fallback** |

## Değerlendirilen Alternatifler
1. **Sunucu Tabanlı Video İşleme / Cloud Rendering:** Yüksek GPU maliyeti, ağ gecikmesi, kamera karesi upload riski -> **Reddedildi**.
2. **Üçüncü Parti Kapalı SDK (Ticari Lisanslı Biyometrik SDK):** Yüksek lisans maliyeti, kapalı kaynak biyometrik çıkarım riski -> **Reddedildi**.
3. **Cihaz İçi Ephemeral Önizleme + Doğrulanmış 2D/Low-Poly Varlıklar + Otomatik Fallback (Seçilen):** Sıfır sunucu maliyeti, sıfır kalıcı kamera/biyometrik depolama, 24–30 FPS yerel akış, düşük cihazlarda sorunsuz statik fallback.

## Karar
- Tüm baş pozu (`yaw`, `pitch`, `roll`), landmark ve saç segmentasyonu hesaplamaları yalnızca cihaz belleğinde geçici (ephemeral) olarak çalışır; yüz tanıma veya kimlik çıkarımı kesinlikle yapılmaz.
- Kamera görüntüsü varsayılan olarak diske kaydedilmez ve sunucuya yüklenmez; kullanıcı açıkça "Önizlemeyi Kaydet" derse ayrı onay diyalogu gösterilir.
- Tüm 2D/3D saç varlıkları `backend/app/modules/ar_try_on/assets.py` üzerinde lisans ve ticari kullanım hakkı (`CC0-1.0` / `Apache-2.0` / `First-Party-Vector-2D`) doğrulanmış biçimde tutulur ve `style_code` üzerinden Faz 13 kataloğuyla eşleştirilir.
- Cihaz uyumluluğu, ısınma, düşük pil, düşük FPS veya yüksek kamera gecikmesi algılandığında motor otomatik olarak statik önizleme fallback moduna geçer.

## Sonuçlar
- Sunucu tarafında sıfır medya depolama ve sıfır GPU çıkarım maliyeti.
- Mevcut `BookingCreateRequest.hair_model` alanıyla doğrudan randevu entegrasyonu.
- Canlıya çıkış öncesi (Faz 15–16) gerçek fiziksel cihaz parkurunda saha FPS/termal ölçümü tamamlanmalıdır.
