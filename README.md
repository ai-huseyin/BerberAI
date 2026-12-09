# Barber Platform — Antigravity Roadmap v3

Bu paket uygulama kaynak kodu değil; Antigravity Agent'in uygulamayı faz faz geliştirmesi için görev planı ve kısa proje talimatlarıdır.

## Kurulum
1. ZIP'i Windows'ta **Tümünü Ayıkla** ile çıkart.
2. Antigravity'de **File → Open Folder** ile `Barber_Platform_Antigravity_v3` klasörünü aç. ZIP dosyasını Agent sohbetine atma.
3. İlk talimat olarak `START-HERE.md` içindeki prompt'u kullan.
4. Her seferinde yalnızca atanmış fazın dosyasını çalıştır.

## Token kullanımı
- `AGENTS.md` bilerek kısa tutulur; her görevde etkin kalır.
- `ROADMAP-INDEX.md` yalnızca faz sırasını gösteren kısa indekstir.
- Ayrıntı `docs/roadmap/phases/` içindeki bağımsız faz dosyalarındadır.
- Antigravity'ye tüm faz klasörünü okutma. Sadece o anki `PHASE-XX` dosyasını belirt.
- `.agents/rules/` içindeki kurallar ilgili dosya türleriyle çalışırken glob eşleşmesiyle etkinleşir.
- `.agents/skills/` içindeki beceriler ihtiyaç olduğunda çağrılır; sürekli bağlama yüklenmeleri amaçlanmaz.

## Geliştirme düzeni
1. Faz 00: ürün kapsamı ve kararlar.
2. Her fazı sırasıyla uygula; bağımlılıkları atlama.
3. Fazın kabul kriterleri ve testleri geçmeden tamamlandı işareti verme.
4. Faz sonunda Agent raporunu incele, Git diff'ini kontrol et ve sonra bir sonraki fazı başlat.

## Önemli
Hiçbir mimari veya güvenlik yaklaşımı sıfır açık garantisi vermez. Üretim öncesi bağımsız güvenlik testi, gerçek yük testi, yedekten geri yükleme provası ve KVKK/ödeme gereklilikleri için uzman incelemesi gerekir.
