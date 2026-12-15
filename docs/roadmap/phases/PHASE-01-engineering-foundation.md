# Faz 01 — Geliştirme altyapısı ve güvenli çalışma alanı

**Amaç:** Tekrarlanabilir yerel geliştirme, Git, CI ve secret yönetimini kurmak.

- **Bağımlılıklar:** Faz 00 onaylı
- **Bu fazın sınırı:** Repo ve geliştirme araçları; üretim ortamına erişim yok.
- **Çıktılar:** Repo iskeleti; Docker Compose; CI workflow; `.env.example`; kurulum dokümanı; ADR

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Git deposu ve branch/PR yaklaşımı oluştur; `main` korumalı olsun. *(Branch/PR kuralları ve dokümantasyon tamamlandı; GitHub `main` branch protection ayarı depo yöneticisi tarafından UI'dan aktifleştirilmeli.)*
- [x] Backend için Python sürümü ve lock dosyası; mobil ve admin için ilgili SDK/runtime sürümlerini pinle.
- [x] Önerilen varsayılan yığın için ADR hazırla: Flutter; Python + FastAPI; PostgreSQL + PostGIS; Redis; arka plan worker; Next.js admin. Gerekçesiz birden fazla alternatif yığın başlatma.
- [x] Backend, mobile, admin, infra ve docs için anlaşılır klasör yapısı oluştur; modüler monolit sınırlarını belirle.
- [x] Docker Compose ile yerel PostgreSQL/PostGIS ve Redis servislerini kur; sağlık kontrolleri ekle.
- [x] `.env.example` oluştur; gerçek sır koyma. `.env`, anahtar, sertifika, log ve build çıktılarını Git dışına al.
- [x] Geliştirme, test, staging ve production ortamlarını ve ayrı veritabanı/anahtarlarını tanımla.
- [x] CI içine format, lint, type-check, unit test ve secret/dependency taraması ekle.
- [x] Pre-commit veya eşdeğer kod kalite kontrolünü kur.
- [x] Sentetik seed/test verisi üret; gerçek kullanıcı/üretim verisini geliştirmeye kopyalama.
- [x] Antigravity terminal onayını inceleme gerektiren moda ayarla; çalışma alanı dışı dosya erişimini ve yıkıcı komutları kısıtla.
- [x] Üretim deploy, migration rollback, veri silme ve canlı ödeme gibi işlemleri insan onayı gerektiren kapılar olarak belge.

## Kabul kriterleri

- [ ] Yeni geliştirici belgelenmiş adımlarla yerel servisleri başlatabiliyor. *(Kurulum dokümanı ve `docker-compose.yml` hazır, `docker compose config -q` geçti; yerel Docker Desktop daemon kapalı olduğu için `docker compose up -d` çalışma zamanı NOT VERIFIED.)*
- [x] CI temiz kurulumda temel kalite kontrollerini çalıştırıyor. *(Workflow tanımlı; backend `ruff`/`mypy`/`pytest` ve admin `lint`/`typecheck`/`build` yerelde çalıştırılıp geçti.)*
- [x] Git içinde gerçek secret veya kişisel veri yok.
- [x] Geliştirme/test/staging/production konfigürasyonları ayrılmış.
- [x] Agent riskli/üretim işlemlerini onaysız çalıştırmıyor.

## Teslim edilecekler

- [x] Repo iskeleti
- [x] Docker Compose
- [x] CI workflow
- [x] `.env.example`
- [x] kurulum dokümanı
- [x] ADR

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
