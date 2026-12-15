# Barber Platform — Ürün Gereksinimleri Dokümanı (PRD)

**Sürüm:** 0.1 (Faz 00 — Ürün Keşfi)  
**Durum:** Taslak / İnsan İncelemesine Açık  

---

## 1. Ürün Hedefi ve Vizyon

Barber Platform, erkek berberleri ve saç/sakal bakım salonları ile müşterileri buluşturan; çakışmasız randevu planlama, şeffaf hizmet/süre/fiyat yönetimi, işletme/koltuk operasyonu ve güvenilir değerlendirme süreçleri sunan çok kiracılı (multi-tenant) bir mobil ve web platformudur.

**Temel Problem:**
- Müşteriler için: Telefon/WhatsApp trafiği olmadan gerçek zamanlı müsaitlik görme, bekleme süresini azaltma ve güvenilir yorumlara ulaşma.
- İşletmeler ve berberler için: Çakışan randevuları, unutulan/gelinmeyen (no-show) randevuları ve dağınık mesai/koltuk yönetimini tek merkezden çözme.

---

## 2. Hedef Kullanıcılar ve İlk Pilot Bölge

### 2.1 Hedef Kullanıcı Segmentleri
1. **Müşteriler:** Akıllı telefon kullanan, düzenli saç/sakal bakımı alan, hızlı randevu ve net saat bilgisi arayan bireyler (18–55 yaş odak).
2. **İşletme Sahipleri / Yöneticiler:** 1–10 koltuklu geleneksel berber salonları veya modern konsept stüdyo yöneticileri.
3. **Usta / Kalfa (Personel):** İşletme bünyesinde çalışan veya koltuk kiralama modeliyle kendi müşteri portföyünü yöneten berberler.
4. **Platform Admini:** Sistem sağlığı, işletme onayları, şikâyet/moderasyon ve operasyon ekibi.

> **Çoklu Rol İlkesi:** Tek bir kullanıcı hesabı aynı anda **müşteri** olabilir ve **birden fazla işletmede** farklı rollerle (ör. bir dükkânda sahip, başka bir dükkânda usta/koltuk kiracısı) üyelik taşıyabilir. Yetki modeli tekil `user.role` alanıyla değil, işletme bazlı üyelik (`shop_memberships`) üzerinden tanımlanır.

### 2.2 İlk Pilot Bölge
- **Pilot Hedef:** Tek bir büyükşehirde yoğun genç/çalışan nüfusa ve yüksek berber yoğunluğuna sahip 1–2 komşu ilçe (ör. İstanbul — Kadıköy / Beşiktaş hattı; kesin ilçe seçimi saha görüşmeleri sonrası `OPEN-DECISIONS.md` üzerinden netleştirilecektir).
- **Pilot Ölçeği:** İlk 90 günde 25–40 aktif işletme, 80–150 aktif berber/koltuk, 2.000+ kayıtlı müşteri.

---

## 3. Başarı Ölçütleri (KPI / North Star)

| Metrik | Pilot Hedefi (İlk 90 Gün) | Açıklama |
|---|---|---|
| Randevu Tamamlama Oranı | ≥ %85 | Onaylanan randevulardan `completed` durumuna geçenlerin oranı |
| No-Show Oranı | ≤ %8 | `no_show` işaretlenen randevuların onaylananlara oranı |
| Aktif İşletme Sayısı | ≥ 25 işletme | Haftada en az 10 platform randevusu tamamlayan işletme |
| Tekrar Randevu Oranı (60 gün) | ≥ %40 | İlk tamamlanan randevudan sonra 60 gün içinde tekrar randevu alan müşteri oranı |
| Randevu Oluşturma Süresi | ≤ 45 saniye | İşletme/hizmet seçiminden randevu talebi/onayına kadar geçen medyan süre |
| Çakışma (Double-Booking) Oranı | %0 | Aynı berber/koltuk için çakışan aktif randevu sayısı (veritabanı garantili) |

---

## 4. MVP Kapsamı ve Sürüm Sınırları

Roadmap ile uyumlu olarak **MVP (Faz 00–09)**, ödeme/kapora ve gelişmiş AI/AR olmadan uçtan uca randevu değerini kanıtlamaya odaklanır.

### 4.1 MVP Kapsamı (Faz 00–09)
- **Kimlik ve Çoklu Üyelik:** Telefon + SMS OTP ile giriş, çoklu cihaz oturumu, kullanıcının hem müşteri hem birden çok işletmede personel olabilmesi.
- **İşletme ve Personel Yönetimi:** İşletme profili, konum/adres, fotoğraf, çalışma saatleri, tatil/mola blokları, rol bazlı ekip davet/yetkilendirme.
- **Hizmet ve Takvim:** Hizmet kataloğu (fiyat, süre, hazırlık/buffer süresi), personel-hizmet eşleştirmesi, gerçek zamanlı müsaitlik hesaplama.
- **Çakışmasız Randevu Motoru:** Randevu oluşturma, onay/ret, bekleme süresi (slot tutma), tek seferlik erteleme, müşteri/işletme iptali, no-show işaretleme.
- **Müşteri ve Berber Mobil Deneyimi:** Keşif (liste/harita), hizmet/berber/slot seçimi, randevularım, berber ajandası ve hızlı durum güncelleme.
- **Yorum ve NLP Moderasyon:** Tamamlanmış randevular için puan ve yorum, takma ad gösterimi, otomatik ön denetim + manuel itiraz/şikâyet akışı.
- **Bildirimler ve Bekleme Listesi:** Push bildirimleri, kritik durum SMS yedeklemesi, dolu slotlar için bekleme listesi (waitlist).

### 4.2 MVP Dışı (Sonraki Sürümler)
- **Faz 10 — Ödeme, Kapora ve Defter (v1.1):** Online kapora tahsilatı, PSP entegrasyonu, komisyon ve alt üye işyeri hakediş/payout akışı (MVP'de tüm ödemeler işletmede yüz yüze gerçekleşir).
- **Faz 11 — Güven, İptal Yaptırımı ve Sadakat (v1.1):** Dinamik güven skoru, kapora yanması/iade otomasyonu, puan/kampanya sadakat programı.
- **Faz 12 — Gelişmiş Süper Admin ve Analitik (v1.1/v1.2):** Detaylı finansal mutabakat, gelişmiş kohort/gelir panoları.
- **Faz 13 — AI Stil Asistanı (v2):** Yüz şekli/saç tipi analiziyle güvenli stil önerileri.
- **Faz 14 — Canlı AR Deneme (v2+):** Kamera üzerinden gerçek zamanlı saç/sakal AR prototipi.
- **Tamamen Kapsam Dışı (Şimdilik):** Ürün/kozmetik e-ticaret sepeti, evlere/otele mobil berber hizmeti, çoklu ülke/para birimi desteği, işletme içi muhasebe/fatura kesme (e-Fatura entegrasyonu).

---

## 5. Gizlilik, Veri Minimizasyonu ve Moderasyon Sınırları

### 5.1 Konum, Kamera ve Yüz Görüntüsü
- **İzin Bağlamı:** Konum ve kamera izinleri uygulama açılışında toplu istenmez; yalnızca ilgili akışta (ör. "Yakınımdaki Berberler" veya "Profil/Referans Fotoğrafı") gerekçesi açıklanarak istenir.
- **Manuel Alternatif:** Konum izni reddedildiğinde kullanıcı il/ilçe/semt seçimi veya metin aramasıyla işletme bulabilir. Kamera/galeri izni reddedildiğinde kullanıcı fotoğrafsız devam edebilir.
- **Yüz Görüntüsü Politikası:** MVP'de yüz fotoğrafı zorunlu değildir. İlerideki AI/AR özelliklerinde dahi yüz/kamera görselleri varsayılan olarak sunucuya yüklenmez veya kalıcı saklanmaz; açık rıza ve minimum saklama süresi uygulanır.

### 5.2 Yorum Görünürlüğü ve Anonimlik Sınırı
- **Kamuya Açık Görünüm:** İşletme sayfasında ve diğer kullanıcılara gösterilen yorumlarda müşterinin gerçek adı/soyadı değil, sistem tarafından üretilen veya maskelenmiş **anonim takma ad** (ör. `M*** K.` veya rastgele takma ad — kesin biçim `OPEN-DECISIONS.md`'de) gösterilir.
- **Doğrulanabilirlik ve Sınır:** Platform, sahte yorumları önlemek (yalnızca `completed` randevulara yorum hakkı) ve hukuki/güvenlik incelemeleri gerektiğinde sorumluyu tespit edebilmek için yorumu arka planda doğrulanmış kullanıcı ve randevu kaydıyla sınırlı erişimli olarak ilişkilendirir. **Kullanıcıya "tam ve mutlak anonimlik" vaadi verilmez.**

### 5.3 NLP Moderasyon ve İtiraz Akışı
- **Durumlar:** `pending_moderation` → `published` | `flagged_for_review` | `rejected` | `appealed`.
- **Gerçekçilik İlkesi:** Otomatik küfür/hakaret/kişisel veri (telefon, TC kimlik vb.) filtrelerinin %100 kusursuz çalışmayacağı kabul edilir. Yanlış pozitifler için müşteriye **itiraz (appeal)**, gözden kaçan zararlı içerikler için işletme ve kullanıcılara **şikâyet/bildir (report)** yolu sunulur.

---

## 6. Hukuki ve Uyumluluk İnceleme Başlıkları (Uzman Onayı Gerekli)

> [!IMPORTANT]
> Aşağıdaki maddeler hukuki hüküm veya kesin yasal yorum değildir; ürün geliştirme ve canlıya çıkış öncesinde **KVKK danışmanı, hukuk müşaviri ve mali müşavir** tarafından incelenmesi gereken zorunlu başlıklardır.

1. **KVKK (6698 Sayılı Kanun):**
   - Müşteri, çalışan ve işletme sahibi aydınlatma metinleri ve açık rıza kurguları.
   - Telefon numarası (OTP), randevu geçmişi, konum verisi ve ileride işlenebilecek yüz/biyometrik nitelik taşıyabilecek görsellerin veri envanteri ve saklama/imha süreleri.
   - Yorumlarda "sınırlı erişimli doğrulanabilir kayıt" yapısının aydınlatma metninde şeffaf biçimde belirtilmesi.
2. **Ticari Elektronik İleti (İYS / ETK):**
   - İşlemsel bildirimler (randevu onayı, hatırlatma, iptal) ile pazarlama/kampanya iletilerinin hukuken ayrıştırılması ve açık izin/ret mekanizması.
3. **Tüketici Mevzuatı:**
   - Randevu iptal, geç kalma ve özellikle Faz 10'da devreye girecek kapora/ön ödeme ve no-show kesintilerinin Mesafeli Sözleşmeler ve Tüketici Hakları açısından uygunluğu.
4. **Ödeme ve Pazaryeri Mevzuatı (Faz 10 Öncesi Zorunlu):**
   - 6493 sayılı Kanun kapsamında tek kasa tahsilat vs. lisanslı ödeme kuruluşu (PSP) alt üye işyeri (marketplace/split payment) modelinin hukuki sınırları ve vergi/komisyon faturalandırması.

---

## 7. İlk Trafik, Kapasite ve Büyüme Varsayımları

Bu varsayımlar Faz 01/02 altyapı boyutlandırması ve Faz 15 yük testleri için başlangıç hedefidir:

| Dönem | Aktif İşletme | Günlük Randevu | Pik Saat Yoğunluğu | Eş Zamanlı İstek (Tahmini) |
|---|---|---|---|---|
| **Pilot (Ay 1–3)** | 25–40 | 250–500 | Cuma/Cumartesi 16:00–20:00 (günlüğün ~%35'i) | 5–15 RPS (müsaitlik + randevu) |
| **Erken Büyüme (Ay 4–9)** | 200–300 | 2.500–4.000 | Pik saatte ~1.400 randevu/saat | 40–80 RPS |
| **Ölçek (Ay 12+)** | 1.000+ | 12.000+ | Pik saatte ~4.200 randevu/saat | 150–300 RPS |

**Kapasite Bağlantısı:**
- Pilot ve erken büyüme fazında modüler monolit + tek birincil PostgreSQL + Redis önbellek fazlasıyla yeterlidir.
- Müsaitlik sorguları (`GET /availability`) okuma ağırlıklı olduğu için kısa süreli önbelleklenebilir; randevu yazma (`POST /bookings`) ise daima PostgreSQL transaction/constraint ile serileştirilir.

---

## 8. Ana Akış Wireframe Listesi ve Erişilebilir Tasarım İlkeleri

Faz 07 öncesinde Figma (veya eşdeğeri tasarım aracında) hazırlanacak zorunlu ana akış ekranları:
1. **Onboarding & SMS OTP Girişi** (Rol seçimi dayatmadan müşteri/işletme geçişi)
2. **Keşif ve Arama** (Liste/Harita görünümü, konum izni reddi manuel il/ilçe seçimi)
3. **İşletme Detayı & Hizmet Seçimi** (Çoklu hizmet seçimi, toplam süre/fiyat özeti)
4. **Berber & Slot Seçimi** (Müsait/dolu/kapalı ayrımı, bekleme listesi aksiyonu)
5. **Randevu Özeti & Onay / 409 Çakışma Ekranı**
6. **Müşteri Randevularım & İptal/Erteleme Akışı**
7. **Berber Günlük Ajanda & Hızlı İşlem** (Onayla, Reddet, Tamamlandı, Gelmedi)
8. **İşletme Sahibi Paneli** (Ekip, çalışma saatleri, izin/mola blokları)

**Erişilebilirlik ve UI Standartları:**
- **Durum Gösterimi:** Renk tek başına durum anlatmaz; her slot ve randevu durumu metin etiketi ve ikon ile desteklenir.
- **Erişilebilirlik:** WCAG AA kontrast oranı (en az 4.5:1), ekran okuyucu (`Semantics` / `aria-label`) etiketleri ve sistem yazı tipi ölçeklendirmesi (text scaling) desteklenir.
- **Dayanıklı Ekran Durumları:** Her veri ekranı için `loading`, `empty`, `offline`, `error + retry` ve `permission-denied` durumları ayrı ayrı tasarlanır.

