# Faz 01 — Geliştirme altyapısı ve güvenli çalışma alanı

**Amaç:** Tekrarlanabilir yerel geliştirme, Git, CI ve secret yönetimini kurmak.

- **Bağımlılıklar:** Faz 00 onaylı
- **Bu fazın sınırı:** Repo ve geliştirme araçları; üretim ortamına erişim yok.
- **Çıktılar:** Repo iskeleti; Docker Compose; CI workflow; `.env.example`; kurulum dokümanı; ADR

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Git deposu ve branch/PR yaklaşımı oluştur; `main` korumalı olsun.
- [ ] Backend için Python sürümü ve lock dosyası; mobil ve admin için ilgili SDK/runtime sürümlerini pinle.
- [ ] Önerilen varsayılan yığın için ADR hazırla: Flutter; Python + FastAPI; PostgreSQL + PostGIS; Redis; arka plan worker; Next.js admin. Gerekçesiz birden fazla alternatif yığın başlatma.
- [ ] Backend, mobile, admin, infra ve docs için anlaşılır klasör yapısı oluştur; modüler monolit sınırlarını belirle.
- [ ] Docker Compose ile yerel PostgreSQL/PostGIS ve Redis servislerini kur; sağlık kontrolleri ekle.
- [ ] `.env.example` oluştur; gerçek sır koyma. `.env`, anahtar, sertifika, log ve build çıktılarını Git dışına al.
- [ ] Geliştirme, test, staging ve production ortamlarını ve ayrı veritabanı/anahtarlarını tanımla.
- [ ] CI içine format, lint, type-check, unit test ve secret/dependency taraması ekle.
- [ ] Pre-commit veya eşdeğer kod kalite kontrolünü kur.
- [ ] Sentetik seed/test verisi üret; gerçek kullanıcı/üretim verisini geliştirmeye kopyalama.
- [ ] Antigravity terminal onayını inceleme gerektiren moda ayarla; çalışma alanı dışı dosya erişimini ve yıkıcı komutları kısıtla.
- [ ] Üretim deploy, migration rollback, veri silme ve canlı ödeme gibi işlemleri insan onayı gerektiren kapılar olarak belge.

## Kabul kriterleri

- [ ] Yeni geliştirici belgelenmiş adımlarla yerel servisleri başlatabiliyor.
- [ ] CI temiz kurulumda temel kalite kontrollerini çalıştırıyor.
- [ ] Git içinde gerçek secret veya kişisel veri yok.
- [ ] Geliştirme/test/staging/production konfigürasyonları ayrılmış.
- [ ] Agent riskli/üretim işlemlerini onaysız çalıştırmıyor.

## Teslim edilecekler

- [ ] Repo iskeleti
- [ ] Docker Compose
- [ ] CI workflow
- [ ] `.env.example`
- [ ] kurulum dokümanı
- [ ] ADR

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
