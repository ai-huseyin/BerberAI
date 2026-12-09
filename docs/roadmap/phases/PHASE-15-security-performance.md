# Faz 15 — Güvenlik, performans ve dayanıklılık

**Amaç:** Canlıya çıkmadan önce riskleri bağımsız biçimde doğrulamak, yoğun kullanımda randevu/ödeme bütünlüğünü korumak.

- **Bağımlılıklar:** Faz 01–14
- **Bu fazın sınırı:** Test ve sertleştirme; bulgu kapatmadan production yayını yok.
- **Çıktılar:** Threat model; security test report; load report; SLO; restore evidence; incident/rollback runbooks

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Threat model hazırla: hesap ele geçirme, BOLA/IDOR, tenant kaçışı, booking race, ödeme webhook sahteciliği, dosya yükleme ve insider riskleri.
- [ ] API için güncel OWASP ASVS ve API Security Top 10; mobil için OWASP MASVS/MSTG kontrol seti kullan.
- [ ] SAST, dependency/SCA, secret scanning, container scanning ve DAST çalıştır.
- [ ] Bağımsız yetkili penetrasyon testi yaptır; kritik/yüksek bulguları kapat veya resmi risk kabulü olmadan yayına çıkma.
- [ ] Auth, OTP brute force, privilege escalation, cross-tenant, session revoke ve file upload testleri yap.
- [ ] Booking race, retry, idempotency, worker retry ve waitlist yarış testlerini pik yük altında çalıştır.
- [ ] Ödeme webhook signature, replay, duplicate, out-of-order event, refund ve ledger reconciliation testlerini yap.
- [ ] Gerçekçi pik trafik varsayımlarından k6/Locust benzeri yük senaryosu oluştur; booking başarısı ve DB kilitlerini izle.
- [ ] p95/p99 API gecikmesi, hata oranı, throughput, queue lag, DB connection ve cache hit için SLO tanımla; hedefleri test sonucu ve maliyete göre onayla.
- [ ] PostGIS arama, booking availability ve dashboard sorgularında EXPLAIN ANALYZE kullan; indeksleri ölçümle iyileştir.
- [ ] Rate limit, SMS harcama limiti, bot koruması ve abuse alarmı ekle.
- [ ] OpenTelemetry/log/metric/trace ve hata takibi kur; loglardan OTP/token/IBAN/kart/face image/PII temizliğini test et.
- [ ] Şifreli yedek, PITR, restore tatbikatı ve RPO/RTO hedefi tanımla; geri dönüşü kanıtla.
- [ ] Feature flag, rollback, migration expand/contract ve incident runbook hazırla.
- [ ] Tüm güvenlik ve performans bulgularını owner, önem, son tarih ve kanıtla takip et.

## Kabul kriterleri

- [ ] Kritik/yüksek açık bulunmuyor veya onaylı risk kaydı var.
- [ ] Pik yükte booking overlap/duplicate olmuyor.
- [ ] SLO hedefleri ölçülmüş ve raporlanmış.
- [ ] Yedekten restore tatbikatı başarılı.
- [ ] Loglarda hassas veri sızıntısı yok.
- [ ] Operasyonel rollback ve incident runbook denenmiş.

## Teslim edilecekler

- [ ] Threat model
- [ ] security test report
- [ ] load report
- [ ] SLO
- [ ] restore evidence
- [ ] incident/rollback runbooks

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
