# Faz 11 — İptal politikası, no-show, risk ve sadakat

**Amaç:** Gelmedi olayını adil biçimde ele almak, depozito kurallarını uygulamak ve sadakat puanlarını denetlenebilir tutmak.

- **Bağımlılıklar:** Faz 06, 08–10
- **Bu fazın sınırı:** İş kuralları, risk göstergeleri ve loyalty ledger; otomatik/itirazsız cezalandırma yok.
- **Çıktılar:** Cancellation/no-show policy engine; risk event history; loyalty ledger and screens

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] İşletme bazlı iptal penceresi, geç kalma, bir defalık erteleme, no-show ve kapora politikalarını yapılandırılabilir yap.
- [ ] No-show kararını yalnız otomatik tahminle verme; işletme işaretlemesi, kanıt/zaman kaydı ve müşteri itiraz akışı sağla.
- [ ] Müşteriye güven skorunu etkileyen temel davranış kurallarını anlaşılır biçimde bildir; iç risk ağırlıklarını herkese açık göstermek zorunda olmadan itiraz/inceleme olanağı sun.
- [ ] Risk göstergelerini amaçla sınırlı, açıklanabilir, süreli ve denetlenebilir tut; tek başına otomatik ve kalıcı hizmet reddine neden yapma.
- [ ] Berberin yalnız belirli risk koşullarında kapora istemesini destekle; kuralı randevu öncesi açık göster.
- [ ] Daimi müşteriye muafiyet tanımla; muafiyet kriteri işletme yetkisi ve audit log ile yönetilsin.
- [ ] Müşterinin acil durumda bir defaya mahsus uygun boşluğa erteleme akışını uygula; çift rezervasyon yaratma.
- [ ] No-show, itiraz, muafiyet, depozito tahsil/yanma/iade olaylarını audit log ve ledger ile ilişkilendir.
- [ ] Loyalty hesabı ve append-only puan hareket defteri oluştur; puan düzeltmesi silme yerine ters kayıtla yapılmalı.
- [ ] Puan kazanma/harcama, son kullanma, iade/iptal halinde puan geri alma ve kötüye kullanım kurallarını yaz.
- [ ] Ücretsiz ek hizmet/indirim ödülünü randevuya atomik bağla; çift kullanım engeli ekle.
- [ ] Kullanıcıya puan bakiyesi ve hareket geçmişini göster.

## Kabul kriterleri

- [ ] No-show ve müşteri itiraz süreçleri denetlenebilir.
- [ ] Kapora şartı müşteri randevu onayından önce açıkça gösteriliyor.
- [ ] Güven göstergeleri itiraz edilebilir ve süre/purpose limitli.
- [ ] Loyalty puanları ledger ile tutarlı ve çift kullanıma kapalı.

## Teslim edilecekler

- [ ] Cancellation/no-show policy engine
- [ ] risk event history
- [ ] loyalty ledger and screens

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
