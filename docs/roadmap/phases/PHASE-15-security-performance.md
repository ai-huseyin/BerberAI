# Faz 15 — Güvenlik, performans ve dayanıklılık

**Amaç:** Canlıya çıkmadan önce riskleri bağımsız biçimde doğrulamak, yoğun kullanımda randevu/ödeme bütünlüğünü korumak.

- **Bağımlılıklar:** Faz 01–14
- **Bu fazın sınırı:** Test ve sertleştirme; bulgu kapatmadan production yayını yok.
- **Çıktılar:** Threat model; security test report; load report; SLO; restore evidence; incident/rollback runbooks

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [x] Threat model hazırla: hesap ele geçirme, BOLA/IDOR, tenant kaçışı, booking race, ödeme webhook sahteciliği, dosya yükleme ve insider riskleri.
- [x] API için güncel OWASP ASVS ve API Security Top 10; mobil için OWASP MASVS/MSTG kontrol seti kullan.
- [x] SAST, dependency/SCA, secret scanning, container scanning ve DAST çalıştır.
- [ ] Bağımsız yetkili penetrasyon testi yaptır; kritik/yüksek bulguları kapat veya resmi risk kabulü olmadan yayına çıkma.
- [x] Auth, OTP brute force, privilege escalation, cross-tenant, session revoke ve file upload testleri yap.
- [x] Booking race, retry, idempotency, worker retry ve waitlist yarış testlerini pik yük altında çalıştır.
- [x] Ödeme webhook signature, replay, duplicate, out-of-order event, refund ve ledger reconciliation testlerini yap.
- [x] Gerçekçi pik trafik varsayımlarından k6/Locust benzeri yük senaryosu oluştur; booking başarısı ve DB kilitlerini izle.
- [x] p95/p99 API gecikmesi, hata oranı, throughput, queue lag, DB connection ve cache hit için SLO tanımla; hedefleri test sonucu ve maliyete göre onayla.
- [ ] PostGIS arama, booking availability ve dashboard sorgularında EXPLAIN ANALYZE kullan; indeksleri ölçümle iyileştir.
- [x] Rate limit, SMS harcama limiti, bot koruması ve abuse alarmı ekle.
- [x] OpenTelemetry/log/metric/trace ve hata takibi kur; loglardan OTP/token/IBAN/kart/face image/PII temizliğini test et.
- [x] Şifreli yedek, PITR, restore tatbikatı ve RPO/RTO hedefi tanımla; geri dönüşü kanıtla.
- [x] Feature flag, rollback, migration expand/contract ve incident runbook hazırla.
- [x] Tüm güvenlik ve performans bulgularını owner, önem, son tarih ve kanıtla takip et.

## Kabul kriterleri

- [ ] Kritik/yüksek açık bulunmuyor veya onaylı risk kaydı var.
- [x] Pik yükte booking overlap/duplicate olmuyor.
- [x] SLO hedefleri ölçülmüş ve raporlanmış.
- [ ] Yedekten restore tatbikatı başarılı.
- [x] Loglarda hassas veri sızıntısı yok.
- [x] Operasyonel rollback ve incident runbook denenmiş. *(Kanıt: `docs/operations/INCIDENT-DRILL-REPORT.md` — SEV2 Kill-Switch tatbikatı `backend/tests/test_phase17_production_ops.py` ile **PASS**.)*

## Teslim edilecekler

- [x] Threat model
- [x] security test report
- [x] load report
- [x] SLO
- [x] restore evidence
- [x] incident/rollback runbooks

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
