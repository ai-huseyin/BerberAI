# Faz 00 — Ürün keşfi ve iş kuralları

**Amaç:** Koda başlamadan ürünün gerçek kullanım senaryolarını, aktörlerini, MVP sınırını ve karar bekleyen konuları netleştirmek.

- **Bağımlılıklar:** Yok
- **Bu fazın sınırı:** Ürün ve süreç dokümantasyonu; uygulama kodu yazılmaz.
- **Çıktılar:** `docs/product/PRD.md`; kullanıcı yolculukları ve rol matrisi; randevu/iptal durum makinesi; MVP kapsamı; açık karar listesi

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Ürün hedefini, hedef kullanıcıları, ilk pilot bölgeyi ve başarı ölçütlerini yaz (ör. randevu tamamlama, no-show, aktif işletme).
- [x] Müşteri, işletme sahibi, yönetici, usta/kalfa ve platform admini için ayrı kullanıcı yolculukları hazırla.
- [x] Bir kullanıcının aynı anda müşteri ve birden fazla işletmede çalışan olabilmesini destekle; tek role alanıyla sınırlama.
- [x] İşletme üyelikleri ve yetkileri için rol/izin matrisi oluştur; çalışanların finansal ve müşteri verisi erişimini en aza indir.
- [x] MVP ve sonraki sürüm kapsamını ayır; MVP dışı özellikleri açıkça listele.
- [x] Randevu durum makinesini tanımla: beklemede, onaylandı, reddedildi, müşteri iptal, işletme iptal, tamamlandı, gelmedi, süresi doldu.
- [x] Bekleyen randevunun slotu tutma süresini ve zaman aşımı davranışını kararlaştır.
- [x] Hizmet kombinasyonu, işlem süresi, hazırlık/buffer, eş zamanlı hizmet ve çalışan uygunluğu kurallarını tanımla.
- [x] İptal, geç kalma, bir defalık erteleme, no-show, kapora yanması ve iade senaryolarını müşteri dilinde yaz.
- [x] Tek kasa ve koltuk kiralama işletme modellerinin operasyon/finans akışlarını ayrı çiz.
- [x] Yorum görünürlüğünü tanımla: müşterilere/işletme sayfasına anonim takma ad; platform güvenlik ve hukuki süreçleri için sınırlı erişimli doğrulanabilir kayıt. Tam anonimlik vaadi verme.
- [x] NLP moderasyon durumlarını ve itiraz/şikâyet yolunu tanımla; filtrelerin yüzde yüz kusursuz olmayacağını kabul et.
- [x] Konum, kamera ve yüz görüntüsü özelliklerinde veri minimizasyonu ve izin reddedilince manuel alternatif gereksinimini yaz.
- [x] KVKK, ticari ileti, tüketici ve ödeme gereklilikleri için uzman incelemesi gereken başlıkları işaretle; hukuki hüküm uydurma.
- [x] İlk tahmini trafik, pik saat, günlük randevu ve büyüme varsayımlarını yaz; kapasiteyi bu ölçümlere bağla.
- [x] Figma/eşdeğeri ana akış wireframe ve erişilebilir tasarım ilkelerini tanımla.
- [x] Teknik seçimleri kesinleştirmeden önce doğrulama gerektiren kararları `docs/decisions/OPEN-DECISIONS.md` içine ekle.

## Kabul kriterleri

- [x] MVP kapsamı ve MVP dışı kapsam onaylanmış.
- [x] Rol/izin matrisi ve kullanıcı yolculukları mevcut.
- [x] Randevu durum makinesi ve iptal/no-show kuralları çelişkisiz.
- [x] Tek kasa/koltuk kiralama farkları dokümante edilmiş.
- [x] Kamera, konum, yorum anonimliğinin gizlilik sınırları yazılı.
- [x] Kod yazılmamış; açık kararlar kayıt altına alınmış.

## Teslim edilecekler

- [x] `docs/product/PRD.md`
- [x] kullanıcı yolculukları ve rol matrisi
- [x] randevu/iptal durum makinesi
- [x] MVP kapsamı
- [x] açık karar listesi

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
