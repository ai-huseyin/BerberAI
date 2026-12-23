# Roadmap Index

**Kural:** Bu indeks faz sırasını bulmak içindir. Ayrıntılı görevler yalnızca ilgili faz dosyasındadır. Agent tüm faz dosyalarını aynı anda okumamalıdır.

| Faz | Dosya | Sonuç | Ön koşul |
|---:|---|---|---|
| 00 | `PHASE-00-product-discovery.md` | PRD, roller, iş kuralları, MVP kararı | Yok |
| 01 | `PHASE-01-engineering-foundation.md` | Repo, ortamlar, CI ve yerel geliştirme | 00 |
| 02 | `PHASE-02-architecture-data-api.md` | Mimari, veri modeli, API sözleşmesi | 00–01 |
| 03 | `PHASE-03-identity-access.md` | Kayıt, SMS OTP, oturum ve yetki | 01–02 |
| 04 | `PHASE-04-shops-staff.md` | İşletme ve çalışan yönetimi | 02–03 |
| 05 | `PHASE-05-services-scheduling.md` | Hizmet, fiyat, süre ve mesai | 02–04 |
| 06 | `PHASE-06-booking-engine.md` | Çakışmasız randevu motoru | 03–05 |
| 07 | `PHASE-07-mobile-experience.md` | Müşteri/berber mobil deneyimi | 03–06 |
| 08 | `PHASE-08-reviews-nlp.md` | Yorum, puan ve metin denetimi | 03, 06–07 |
| 09 | `PHASE-09-notifications-waitlist.md` | Push/SMS ve bekleme listesi | 06–07 |
| 10 | `PHASE-10-payments-ledger.md` | Kapora, PSP, komisyon ve hakediş | 02, 04–06 |
| 11 | `PHASE-11-trust-cancellation-loyalty.md` | No-show, iptal, güven ve sadakat | 06, 08–10 |
| 12 | `PHASE-12-admin-analytics.md` | Süper admin ve raporlama | 03–11 |
| 13 | `PHASE-13-ai-style-assistant.md` | Güvenli stil önerileri | 07 |
| 14 | `PHASE-14-ar-try-on.md` | Canlı AR prototipi | 13 |
| 15 | `PHASE-15-security-performance.md` | Güvenlik, yük, dayanıklılık ve DR | 01–14 |
| 16 | `PHASE-16-beta-store-release.md` | Beta testleri, APK çıktısı ve yayın | 15 |
| 17 | `PHASE-17-production-operations.md` | Canlı işletim ve sürekli iyileştirme | 16 |
| 18 | `PHASE-18-security-hardening.md` | Kapsamlı güvenlik sertleştirme ve açık kapatma | 17 |

## MVP sınırı
İlk kullanılabilir ürünün hedefi: Faz 00–09'un gerekli müşteri/işletme akışları. Ödeme, güven/sadakat ve gelişmiş admin Faz 10–12'de; AI/AR Faz 13–14'te gelir. Faz 15–17 canlıya çıkış kapılarıdır. Faz 00'da bu sınır kullanıcı araştırması ve teknik maliyetle doğrulanmalıdır.
