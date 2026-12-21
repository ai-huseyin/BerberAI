# ADR-0005: Ödeme Sağlayıcısı (PSP) Seçimi, Pazaryeri / Alt Üye İşyeri ve Hakediş Mimarisi

- **Durum:** Kabul (Faz 10 Sandbox Kapsamı — Canlı Geçiş Hukuki/Mali Onaya Tabi)
- **Tarih:** 2026-12-22
- **Bağlam:** Faz 10 kapsamında dijital kapora/ödeme, nakit tahsilat ayrımı, iade, chargeback, komisyon, append-only finansal defter (ledger) ve iki işletme modelinin (`single_cashier` ve `chair_rental`) hakediş/mutabakat akışlarının kurulması gerekmektedir. Türkiye pazarında 6493 sayılı Ödeme ve Menkul Kıymet Mutabakat Sistemleri, Ödeme Hizmetleri ve Elektronik Para Kuruluşları Hakkında Kanun ve alt üye işyeri (pazaryeri) düzenlemeleri nedeniyle sağlayıcı desteği varsayılamaz.
- **Karar:**
  1. **PSP Bağımsız Adapter Katmanı (`PaymentProviderAdapter`):** Domain ve servis katmanı doğrudan tek bir PSP SDK'sına bağlanmaz; `initiate_checkout`, `verify_payment`, `refund_payment`, `create_payout` ve `verify_webhook` arayüzü üzerinden soyutlanır.
  2. **Faz 10 Sandbox Uygulaması:** Faz 10'da `SandboxPaymentProviderAdapter` ile tüm uçtan uca akışlar (başarılı, başarısız, zaman aşımı, duplicate webhook, kısmi iade, chargeback, payout) doğrulanır. Canlı ödeme (`payments_live_enabled=False` varsayılan) ayrı yazılı onay, üretim ortamı ve güncel PSP sözleşmesi olmadan açılamaz.
  3. **Kart Verisi Saklamama (PCI-DSS Kapsam Küçültme):** Uygulama backend'i hiçbir koşulda PAN, CVV veya son kullanma tarihi toplamaz/saklamaz. Ödemeler PSP hosted checkout sayfası veya PSP SDK tokenization akışıyla alınır.
  4. **İki İşletme Modeli Ayrımı:**
     - `single_cashier`: Dijital ve nakit tahsilat işletme kasasına yazılır; çalışan primi/cirosu append-only ledger üzerinden raporlanır.
     - `chair_rental`: Koltuk kiracısı payı ile salon sahibi payı (`chair_rent_split`) ayrı hesaplanır; dijital payout yalnızca PSP alt üye işyeri onboarding/KYC doğrulaması (`ShopPspOnboarding.kyc_status == 'verified'`) tamamlanmış hesaplara başlatılır.
  5. **IBAN / Banka Hesap Bilgisi Politikası:** Ham IBAN ve banka hesap belgeleri mümkün olduğunca PSP onboarding sisteminde tutulur. Uygulama veritabanında yalnızca PSP `psp_submerchant_id`, KYC durumu ve gösterim amaçlı maskeli son 4 hane (`masked_iban_last4`) ile KVKK saklama/amaç metadata'sı tutulur.
- **Alternatifler:**
  - *Doğrudan tek bir PSP SDK'sına sıkı bağlılık:* Sağlayıcı değişikliği veya Türkiye pazaryeri sözleşme engeli durumunda yüksek yeniden yazım maliyeti yaratacağı için reddedildi.
  - *Platform hesabında toplayıp manuel EFT ile dağıtım:* 6493 sayılı kanun kapsamında lisanssız ödeme aracılığı riski taşıdığı için reddedildi.
- **Gerekçe:** Sağlayıcı soyutlaması hukuki/ticari sözleşme sonuçlanana kadar mühendisliği bloklamadan güvenli sandbox doğrulaması sağlar; canlı para hareketini ise konfigürasyon ve onay kapısı arkasında kilitli tutar.
- **Sonuçlar:**
  - **Güvenlik:** Sıfır kart verisi saklama, HMAC-SHA256 webhook imza + zaman damgası replay koruması, idempotent ödeme/iade/webhook/payout anahtarları.
  - **Uyum:** Canlı PSP seçimi (ör. iyzico / PayTR / diğer lisanslı T.C.M.B. ödeme kuruluşları) öncesinde güncel resmi doküman, pazaryeri alt üye işyeri sözleşmesi ve mali müşavir/hukuk onayı zorunludur (`OPEN-DECISIONS.md` OD-04).
- **Gözden geçirme tetikleyicisi:** Canlı PSP sözleşmesi imzalandığında veya `chair_rental` alt üye işyeri modeli hukuki onay aldığında bu ADR güncellenerek somut canlı adapter eklenecektir.
