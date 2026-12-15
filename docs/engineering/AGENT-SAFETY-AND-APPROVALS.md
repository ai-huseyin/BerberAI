# Agent Güvenliği, Terminal Onay Politikası ve İnsan Onay Kapıları

Bu doküman geliştirme sürecinde hem yapay zeka ajanlarının hem de geliştiricilerin uyması gereken güvenlik ve onay sınırlarını tanımlar.

## 1. Antigravity Terminal ve Çalışma Alanı Politikası

- **Terminal Onay Modu:** İnceleme gerektiren (review-required) mod esas alınır; dosya sistemi dışına çıkan, ağ erişimi gerektiren veya yıkıcı etkisi olan komutlar kullanıcı onayı olmadan çalıştırılmaz.
- **Çalışma Alanı Sınırı:** Tüm kod, konfigürasyon ve doküman değişiklikleri yalnızca proje çalışma alanı içinde yapılır. Workspace dışındaki sistem dosyalarına, kullanıcı profillerine veya başka projelere erişilmez.
- **Yıkıcı Komut Kısıtı:** `rm -rf`, `git push --force`, `git reset --hard`, `DROP DATABASE`, `TRUNCATE` veya üretim kaynaklarına yönelik komutlar ajan tarafından tek başına çalıştırılmaz.

## 2. İnsan Onayı Gerektiren İşlem Kapıları (Human-in-the-Loop Gates)

Aşağıdaki işlemler **kesinlikle** açık insan onayı ve değişiklik kaydı olmadan yürütülemez:

1. **Üretim Ortamına Dağıtım (Production Deploy):** Staging doğrulaması ve sürüm sorumlusu onayı şarttır.
2. **Veritabanı Migration Rollback / Şema Düşürme:** Veri kaybı riski taşıyan geri alma ve sütun/tablo silme işlemleri.
3. **Veri Silme / Toplu Güncelleme:** Canlı veya staging veritabanında manuel kayıt silme, anonimleştirme veya toplu düzeltme.
4. **Canlı Ödeme / Hakediş / İade İşlemleri:** Gerçek PSP anahtarlarıyla yapılan tahsilat, payout veya iade tetiklemeleri.
5. **`main` Branch Merge İşlemleri:** Hiçbir geliştirme doğrudan `main` üzerine commit edilmez; tüm değişiklikler `phase/<XX>-<faz-adi>` branch'lerinden PR + CI kontrolü + insan onayı ile birleştirilir.

## 3. GitHub Branch Koruması ve PR Yaklaşımı

- `main` branch'i koruma altındadır:
  - Doğrudan push ve force-push engellenmelidir.
  - En az 1 insan onayı (PR review) ve CI durum kontrollerinin (`backend-quality`, `admin-quality`, `secret-scan`, `compose-validate`) geçmesi zorunludur.
- Faz çalışması `.agents/rules/git-workflow.md` kuralına göre `phase/<XX>-<faz-adi>` branch'inde yürütülür.
- GitHub Repository Settings -> Branches -> Branch protection rules üzerinden `main` için yukarıdaki kurallar aktif tutulur.
