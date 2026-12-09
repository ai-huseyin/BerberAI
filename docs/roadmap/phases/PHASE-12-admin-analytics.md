# Faz 12 — Süper admin ve işletme analitiği

**Amaç:** Platform sahibinin işletmeleri, güvenlik olaylarını ve finansal performansı kontrollü yönetmesini sağlamak.

- **Bağımlılıklar:** Faz 03–11
- **Bu fazın sınırı:** Web yönetim paneli ve yetkili raporlama.
- **Çıktılar:** Web admin panel; admin permission matrix; dashboards; audit logs; reconciliation views

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Next.js/TypeScript admin panelini aynı API sözleşmesi ve ayrı yönetici arayüzüyle kur.
- [ ] Süper admin için MFA, kısa oturum, least privilege ve kritik işlemlerde tekrar doğrulama uygula.
- [ ] Admin yetkilerini support, moderation, finance ve platform owner gibi ayrıştır; her admin herkese her zaman erişmesin.
- [ ] İşletme doğrulama, askıya alma, şikâyet, yorum moderasyonu, kullanıcı itirazı ve destek akışları oluştur.
- [ ] Her admin işlemini aktör, zaman, kayıt, önce/sonra, gerekçe ve correlation ID ile audit loga yaz.
- [ ] Komisyon, abonelik ve plan ayarlarını versiyonla; geriye dönük finansal kayıtları değiştirme.
- [ ] Ödeme kuruluşu reconciliation ve dahili ledger farklarını ayrı raporla.
- [ ] İşletme dashboardunda tamamlanan randevu, ciro, iptal, no-show, popüler hizmet/model ve yoğun saat metriklerini göster.
- [ ] Çalışan performansı ve müşteri sadakati ekranlarını işletme yetkisiyle sınırla.
- [ ] Raporlama sorgularını operasyonel booking tablolarını kilitlemeyecek şekilde optimize et; ihtiyaç olursa aggregate/materialized view kullan.
- [ ] CSV/export için yetki, hız limiti, alan maskeleme, süreli indirme bağlantısı ve audit log uygula.
- [ ] Platform seviyesinde şüpheli işletme/kullanıcı ve kötüye kullanım göstergelerini inceleme kuyruğunda sun.

## Kabul kriterleri

- [ ] Admin MFA ve rol bazlı erişim testleri geçiyor.
- [ ] Kritik admin işlemleri gerekçeli audit kaydı üretiyor.
- [ ] İşletmeler yalnız kendi çalışan/finans verilerini görebiliyor.
- [ ] Dashboard toplamları booking ve ledger kaynaklarıyla doğrulanıyor.
- [ ] Export güvenli, yetkili ve denetlenebilir.

## Teslim edilecekler

- [ ] Web admin panel
- [ ] admin permission matrix
- [ ] dashboards
- [ ] audit logs
- [ ] reconciliation views

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
