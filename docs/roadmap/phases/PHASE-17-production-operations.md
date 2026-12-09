# Faz 17 — Canlı işletim ve sürekli iyileştirme

**Amaç:** Canlı sistemin güvenli, izlenebilir ve maliyet açısından sürdürülebilir şekilde işletilmesini sağlamak.

- **Bağımlılıklar:** Faz 16 onaylı
- **Bu fazın sınırı:** Production operasyonu; canlı işlemler için yetkili insan onayı zorunlu.
- **Çıktılar:** Production runbooks; monitoring dashboards; incident reports; recurring restore/reconciliation schedule

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Production erişimlerini least privilege ve MFA ile sınırla; acil erişim ve erişim gözden geçirme prosedürü oluştur.
- [ ] API p95/p99, hata oranı, booking conversion, booking conflict, no-show, ödeme başarısı, webhook lag, push/SMS teslimatı ve kuyruk gecikmesini izle.
- [ ] Kritik kullanıcı akışları için sentetik health check ve uptime alarmı kur.
- [ ] Incident severity, iletişim, eskalasyon, müşteri bilgilendirme ve postmortem şablonu hazırla.
- [ ] Yedek/restore ve felaket kurtarma tatbikatlarını düzenli yap; RPO/RTO kanıtlarını güncelle.
- [ ] Ödeme sağlayıcısı reconciliation, refund, payout ve ledger farklarını periyodik denetle.
- [ ] KVKK başvuruları, hesap silme, veri erişim talepleri ve saklama süresini tanımlı süreç/SLA ile yönet.
- [ ] Güvenlik yamaları ve dependency güncellemelerini risk bazlı planla; staging testinden sonra yayınla.
- [ ] Feature flag ile yeni özellikleri kontrollü aç; hatalı özelliği kapatma provasını yap.
- [ ] Kullanıcı ve işletme geri bildirimlerini sınıflandır; NLP yanlış pozitif/negatif ve moderasyon itirazlarını izle.
- [ ] Altyapı, SMS, storage, PSP ve AI maliyetlerini kullanıcı/işlem başına ölç; kapasiteyi gerçek metriklerle büyüt.
- [ ] Yeni özellikleri güvenlik, kullanıcı değeri, maliyet ve bakım yüküne göre sırala; yeni iş için yeni faz dosyası aç.

## Kabul kriterleri

- [ ] Runbook ve alarm sorumluları belirlenmiş.
- [ ] Incident tatbikatı ve restore tatbikatı yapılmış.
- [ ] Finansal mutabakat düzenli raporlanıyor.
- [ ] Gizlilik ve güvenlik talepleri izlenebilir süreçte yönetiliyor.
- [ ] Kapasite ve maliyet kararları gerçek metriklere dayanıyor.

## Teslim edilecekler

- [ ] Production runbooks
- [ ] monitoring dashboards
- [ ] incident reports
- [ ] recurring restore/reconciliation schedule

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
