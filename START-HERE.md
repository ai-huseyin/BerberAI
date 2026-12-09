# Antigravity'ye ilk talimat

Klasörü Antigravity'de workspace olarak açtıktan sonra Agent'e bu prompt'u gönder:

```text
Bu workspace Barber Platform projesidir. AGENTS.md kurallarına uy.
ROADMAP-INDEX.md dosyasından faz sırasını kontrol et ve yalnızca
docs/roadmap/phases/PHASE-00-product-discovery.md dosyasını oku.

Şimdi Faz 00'ı uygula: önce gerekli mevcut dosyaları incele, sonra
ürün kapsamı, roller, MVP sınırı, randevu durum makinesi, temel
iptal/erteleme kuralları ve açık kararları dokümante et. Faz 00
dosyasındaki görevleri tamamla. Kod yazma; bu faz ürün keşfi ve
karar dokümantasyonudur. Belirsiz konularda varsayım yapıp gizleme;
`docs/decisions/OPEN-DECISIONS.md` içine karar bekleyen maddeleri yaz.
Kabul kriterlerini kanıtla ve kısa bir sonuç raporu ver. Sonraki faza geçme.
```

## Sonraki faz prompt'u

Faz 00 onaylandıktan sonra yalnızca faz numarasını ve dosya adını değiştirerek: `ROADMAP-INDEX.md` içinden sıradaki fazı bul; yalnızca o faz dosyasını, gerekli önceki çıktıları ve ilgili kodu oku. O fazı uygula, test et, kabul kriterlerini raporla. Başka faza geçme.
