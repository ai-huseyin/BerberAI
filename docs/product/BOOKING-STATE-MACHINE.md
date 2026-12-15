# Randevu Durum Makinesi, İş Kuralları ve İşletme Modelleri

Bu doküman, Barber Platform'un çekirdek randevu yaşam döngüsünü, süre/müsaitlik hesaplama kurallarını, müşteri dilindeki iptal/no-show politikalarını ve iki farklı işletme modelini (Tek Kasa vs. Koltuk Kiralama) tanımlar.

---

## 1. Randevu Durum Makinesi (State Machine)

### 1.1 Durumlar (8 Çekirdek Durum)
| Durum Kodu | Türkçe Karşılık | Açıklama | Slot Tutuyor mu? |
|---|---|---|---|
| `pending` | Beklemede | Müşteri randevu talebi oluşturdu; işletme/berber onayı bekliyor (manuel onay modunda). | Evet (TTL süresince) |
| `confirmed` | Onaylandı | Randevu kesinleşti (otomatik onaylı işletmelerde doğrudan bu durumla başlar). | Evet |
| `rejected` | Reddedildi | İşletme/berber `pending` talebi reddetti. | Hayır (Slot serbest) |
| `expired` | Süresi Doldu | `pending` randevu bekleme süresi (TTL) içinde onaylanmadığı için otomatik kapandı. | Hayır (Slot serbest) |
| `cancelled_by_customer` | Müşteri İptal | Müşteri randevuyu iptal etti. | Hayır (Slot serbest) |
| `cancelled_by_shop` | İşletme İptal | İşletme/berber onaylanmış randevuyu iptal etti. | Hayır (Slot serbest) |
| `completed` | Tamamlandı | Hizmet verildi ve randevu başarıyla kapatıldı. | Geçmiş kayıt |
| `no_show` | Gelmedi | Müşteri randevu saatinde + tolerans süresinde gelmedi. | Geçmiş kayıt |

### 1.2 Durum Geçiş Diyagramı

```mermaid
stateDiagram-v2
    [*] --> pending : "Manuel onaylı işletme talebi"
    [*] --> confirmed : "Otomatik onaylı işletme / Walk-in"

    pending --> confirmed : "İşletme/Berber onaylar"
    pending --> rejected : "İşletme/Berber reddeder"
    pending --> expired : "Onay TTL süresi dolar"
    pending --> cancelled_by_customer : "Müşteri talebi geri çeker"

    confirmed --> completed : "Hizmet tamamlanır (randevu başlangıcından sonra)"
    confirmed --> no_show : "Müşteri gelmez (başlangıç + tolerans sonrası)"
    confirmed --> cancelled_by_customer : "Müşteri iptal eder"
    confirmed --> cancelled_by_shop : "İşletme iptal eder"

    rejected --> [*]
    expired --> [*]
    cancelled_by_customer --> [*]
    cancelled_by_shop --> [*]
    completed --> [*]
    no_show --> [*]
```

> **Değişmez Kural:** `rejected`, `expired`, `cancelled_by_customer`, `cancelled_by_shop`, `completed` ve `no_show` **terminal (son)** durumlardır; bu durumlardan geriye dönüş yapılmaz (erteleme aynı randevunun saatini günceller veya yeni randevu + eski iptal şeklinde atomik işlenir; bkz. Bölüm 4).

---

## 2. Bekleyen Randevu (`pending`) Slot Tutma ve Zaman Aşımı (TTL)

- **Slot Tutma:** `pending` durumundaki randevu, çifte rezervasyonu önlemek için ilgili berberin takviminde **slotu geçici olarak bloke eder**.
- **Zaman Aşımı (TTL) Kuralı:**
  - **Standart TTL:** Randevu talebi oluşturulduktan sonra **15 dakika** içinde işletme tarafından onaylanmazsa `expired` durumuna geçer ve slot otomatik olarak boşa çıkar.
  - **Yakın Saat Kuralı:** Randevu başlangıç saatine **1 saatten az** kalmış taleplerde TTL, **5 dakika** (veya en geç randevu başlangıç saati) ile sınırlanır.
  - **Ön Ödeme / Kapora (Faz 10 Notu):** Faz 10'da online kapora eklendiğinde ödeme beklenirken ayrı bir kısa hold (`payment_pending` veya 10 dakikalık checkout hold) uygulanacaktır; MVP'de ödeme olmadığı için tek TTL yeterlidir.
- **Bildirim:** `expired` durumuna düşen talep için müşteriye push/SMS ile "Talebiniz yanıtlanamadığı için süresi doldu" bilgisi ve alternatif slot önerisi gönderilir.

---

## 3. Hizmet Kombinasyonu, Süre, Buffer ve Uygunluk Kuralları

### 3.1 Hizmet Kombinasyonu ve Toplam Süre
- Müşteri tek bir randevuda **1'den fazla hizmet** seçebilir (ör. *Saç Kesimi [30 dk]* + *Sakal Tıraşı [15 dk]* + *Yıkama [10 dk]*).
- **Toplam Hizmet Süresi:** Seçilen hizmetlerin sunucuda tanımlı sürelerinin toplamıdır (`sum(service.duration_minutes)`).
- **Hazırlık / Temizlik Buffer Süresi:**
  - Her hizmetin veya işletmenin opsiyonel bir `buffer_minutes` değeri vardır (varsayılan: **5 dakika** koltuk temizliği/sterilizasyon payı).
  - Buffer yalnızca randevu bloğunun **sonuna** bir kez eklenir (hizmet aralarına ayrı ayrı eklenmez).
  - Örnek: 30 dk + 15 dk hizmet + 5 dk buffer = Takvimde **50 dakikalık** kesintisiz blok tutulur; müşteriye ise hizmet süresi **45 dakika** olarak gösterilir.

### 3.2 Eş Zamanlı Hizmet ve Çalışan Uygunluğu
- **Tek Berber / Tek Koltuk Kuralı (MVP):** MVP'de bir berber aynı anda yalnızca **1 aktif randevu** (`pending` veya `confirmed`) alabilir. Eş zamanlı paralel hizmet (ör. boya beklerken başka müşteri alma) MVP'de desteklenmez.
- **Çalışan Uygunluğu:** Bir slotun müsait sayılması için şu 4 koşulun **aynı anda** sağlanması gerekir:
  1. İşletme o gün/saatte açık olmalı (genel tatil/kapalı gün olmamalı).
  2. Berberin o günkü vardiyası aktif olmalı ve mola/izin bloğuyla çakışmamalı.
  3. Berber, seçilen **tüm** hizmetleri verebilecek şekilde tanımlanmış olmalı.
  4. `[talep_baslangic, talep_baslangic + toplam_sure + buffer)` aralığı, mevcut `pending`/`confirmed` randevularla kesişmemeli.

---

## 4. İptal, Geç Kalma, Erteleme, No-Show ve Kapora Kuralları (Müşteri Dilinde)

Aşağıdaki kurallar müşteriye randevu özet ekranında sade ve anlaşılır bir dille gösterilir:

| Senaryo | Müşteriye Gösterilen Kural | Sistem Davranışı |
|---|---|---|
| **Ücretsiz İptal** | *"Randevu saatinden en geç **2 saat** öncesine kadar ücretsiz iptal edebilirsiniz."* | `confirmed` → `cancelled_by_customer`. Faz 10'da kapora varsa tam iade tetiklenir. |
| **Geç İptal (2 saatten az kala)** | *"Randevunuza 2 saatten az kaldığı için geç iptal sayılır. (Faz 10'da kapora iade edilmez.)"* | `confirmed` → `cancelled_by_customer` (geç iptal bayrağı işlenir; Faz 11'de güven skorunu etkiler). |
| **Bir Defalık Erteleme** | *"Onaylı randevunuzu başlangıç saatinden en geç **2 saat** öncesine kadar **1 kez** başka bir uygun saate taşıyabilirsiniz."* | Atomik işlemle yeni saatte çakışma kontrolü yapılır; uygunsa randevu saati güncellenir ve `reschedule_count = 1` olur. İkinci erteleme için iptal + yeni randevu gerekir. |
| **Geç Kalma Toleransı** | *"Randevu saatinizden itibaren **10 dakika** bekleme süreniz vardır. Daha fazla gecikecekseniz işletmeyi bilgilendirin."* | Berber/işletme 10 dakika dolmadan `no_show` işaretleyemez (sunucu zaman kontrolü). |
| **Gelmeme (No-Show)** | *"Randevu saatinden sonraki 10 dakika içinde salona gelmezseniz randevunuz 'Gelmedi' olarak işaretlenir."* | Randevu başlangıcı + 10 dk sonrasında berber/yönetici `no_show` işaretleyebilir. (Faz 10'da kapora yanar; Faz 11'de kısıtlama/güven puanı düşüşü uygulanır.) |
| **İşletme İptali** | *"İşletme beklenmedik bir durum nedeniyle randevunuzu iptal ederse anında bildirim alırsınız."* | `confirmed` → `cancelled_by_shop`. Faz 10'da kapora **her koşulda %100 iade** edilir. |

---

## 5. İşletme Modelleri: Tek Kasa vs. Koltuk Kiralama

Platform her iki yaygın berber işletme modelini destekler. İki modelin operasyon ve finans akışları birbirine karıştırılmaz:

```mermaid
flowchart LR
    subgraph ModelA["Model A: Tek Kasa (Klasik Salon)"]
        A1["Müşteri Ödemesi"] --> A2["İşletme Tek Kasası / Sahip Hesabı"]
        A2 --> A3["Maaş / Prim (Platform dışı veya Faz 10 raporlu)"]
    end

    subgraph ModelB["Model B: Koltuk Kiralama (Stüdyo / Bağımsız Usta)"]
        B1["Müşteri Ödemesi"] --> B2["Alt Üye İşyeri / Koltuk Hesabı"]
        B2 --> B3["Koltuk Kirası / Komisyon Payı -> Salon Sahibi"]
        B2 --> B4["Kalan Hakediş -> Usta / Kiracı"]
    end
```

### Farklar Tablosu
| Boyut | Model A: Tek Kasa (Geleneksel Salon) | Model B: Koltuk Kiralama (Bağımsız Usta) |
|---|---|---|
| **Hizmet Fiyatı ve Süresi** | İşletme Sahibi / Yönetici belirler; tüm berberlerde aynı veya kademelidir. | Sahip taban kural koyabilir veya her koltuk kiracısı kendi hizmet fiyat/süresini yönetebilir (ayarlanabilir). |
| **Randevu Onayı** | Merkezi (Yönetici/Sahip) veya berber bazlı. | Genellikle koltuk kiracısının kendi onayında. |
| **Çalışan Finansal Görünümü** | Usta yalnızca kendi yaptığı işlem sayısını görür; toplam kasa ve ciroyu görmez. | Usta yalnızca **kendi** randevularından doğan gelir özetini ve kira/komisyon kesintisini görür; diğer koltukları görmez. |
| **MVP (Faz 00–09) Durumu** | Ödeme dükkânda kasaya yapılır; platform yalnızca randevu ve hizmet tutarını kaydeder. | Ödeme dükkânda ustaya/kasaya yapılır; platform usta bazlı işlem özetini ayrıştırır. |
| **Faz 10 (Online Ödeme) Etkisi** | Tek alt üye işyeri (İşletme Sahibi IBAN'ı). | PSP alt üye işyeri (marketplace split payout) veya hukuki onaylı kira/hakediş mahsuplaşması gerekir (bkz. `OPEN-DECISIONS.md`). |

