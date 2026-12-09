# 3 Haftalık Uygulama Programı — Gantt Şeması (Antigravity Pro)

Toplam 21 günlük uygulama planının görsel Gantt şemasıdır. **Kırmızı (kritik)** ile işaretlenen fazlar (Faz 06, 10, 15, 16) proje bütünlüğü, ödeme, güvenlik ve APK çıktısı açısından kesinlikle kısaltılmamalıdır.

> **Not:** Şemadaki tarihler 1. günden 21. güne kadar sıralı olacak şekilde (Gün 01 – Gün 21) ayarlanmıştır. GitHub, GitLab, Notion, Obsidian veya VS Code (Markdown Preview Mermaid eklentisi ile) üzerinden doğrudan görsel olarak görüntüleyebilirsin.

## Görsel Gantt Şeması

```mermaid
gantt
    title 3 Haftalık Uygulama Programı (21 Gün)
    dateFormat  YYYY-MM-DD
    axisFormat  Gün %d

    section Hafta 1: Temel ve Çekirdek Veri
    Faz 00 - Ürün keşfi, PRD, rol matrisi, MVP           :f00, 2026-01-01, 1d
    Faz 01 - Repo, Docker Compose, CI, ADR               :f01, after f00, 1d
    Faz 02 - ER diyagramı, migration, OpenAPI            :f02, after f01, 1d
    Faz 03 - OTP, token, rol/tenant yetkisi              :f03, after f02, 1d
    Faz 03 Testleri (BOLA/IDOR, hesap silme)             :f03t, after f03, 1d
    Faz 04 - İşletme/çalışan, medya yükleme              :f04, 2026-01-05, 2d
    Faz 05 - Hizmet kataloğu, mesai/izin + Tampon        :f05, after f04, 1d

    section Hafta 2: Randevu, Mobil, Ödeme
    Faz 06 - Availability, exclusion & race testleri     :crit, f06, after f05, 2d
    Faz 07 - Flutter iskelet, müşteri & berber akışı     :f07, after f06, 2d
    Faz 08 - Yorum + NLP moderasyon                      :f08, after f07, 1d
    Faz 09 - Bildirim, outbox, waitlist                  :f09, after f08, 1d
    Faz 10 - PSP adapter, ledger (sandbox) + Tampon      :crit, f10, after f09, 1d

    section Hafta 3: Güven, Admin, Güvenlik, APK
    Faz 11 - İptal/no-show politikası, loyalty           :f11, after f10, 1d
    Faz 12 - Admin panel, analitik                       :f12, after f11, 1d
    Faz 13 - Stil asistanı (manuel/cihaz içi)            :f13, after f12, 1d
    Faz 14 - AR prototip (zaman kutulu / fallback)       :f14, after f13, 1d
    Faz 15 - Güvenlik, yük testi, restore & bulgular     :crit, f15, after f14, 2d
    Faz 16 - İmzalı APK, test ve kabul                   :crit, f16, 2026-01-20, 2d
    Faz 17 - Runbook taslağı & Son Tampon                :milestone, f17, 2026-01-21, 1d
```

---

## Çalışma Kuralları
- Her gün tek bir faz (veya fazın bir bölümü) çalıştırılır; agent'a yalnızca o faz dosyası ve bağımlılık çıktıları verilir.
- Faz bitince kabul kriterleri `DONE / FAIL / NOT VERIFIED` ile raporlanır; `FAIL` varsa ertesi güne geçilmez, tampon kullanılır.
- Antigravity terminal onayı "inceleme gerektiren" modda kalır (Faz 01 kuralı).
- Antigravity Pro kota/rate limitine takılırsan günlük işi küçük parçalara böl.

## Gerçekçilik ve Öncelik Notu
- **Kısaltılmaması gereken (Kritik) fazlar:** Faz 06 (Randevu bütünlüğü), Faz 10 (Ödeme/Ledger), Faz 15 (Güvenlik/Yük), Faz 16 (İmzalı APK).
- **Yetişmezse ilk kayacaklar (sırasıyla):** Faz 14 (AR prototip) → Faz 13 (Stil asistanı) → Faz 12 (Analitik kısmı).
- Kabul kriteri kanıtlanmadan faz kapatma kuralı aynen geçerlidir.
