# Kullanıcı Yolculukları ve Rol / İzin Matrisi

Bu doküman, Barber Platform aktörlerinin uçtan uca kullanım akışlarını ve veri minimizasyonuna dayalı yetki sınırlarını tanımlar.

---

## 1. Çoklu Rol ve Üyelik Modeli

- Platformda her kişi tek bir **Kullanıcı Hesabı** (`user_id`, telefon numarasıyla doğrulanmış) ile temsil edilir.
- Bir kullanıcı varsayılan olarak **Müşteri** yeteneklerine sahiptir.
- Aynı kullanıcı, bir veya birden fazla işletmeye **İşletme Üyeliği** (`shop_membership`) ile bağlanabilir.
  - Örnek: Ahmet, A Berber Salonu'nda `owner` (İşletme Sahibi), B Stüdyosu'nda `staff` (Koltuk Kiracısı / Usta), akşam ise başka bir salondan hizmet alan bir `customer` olabilir.
- Tek bir `user.role` alanı kullanılmaz; tüm işletme içi yetkiler aktif `shop_id` ve `membership.role` üzerinden sunucuda doğrulanır.

---

## 2. Kullanıcı Yolculukları (User Journeys)

### 2.1 Müşteri Yolculuğu
1. **Keşif:** Uygulamayı açar; konum izni verirse yakındaki işletmeleri, reddederse manuel seçtiği il/ilçe üzerinden salonları listeler.
2. **İnceleme:** İşletme sayfasında çalışma saatlerini, hizmetleri (fiyat + süre), berberleri ve takma adlı yorumları görür.
3. **Randevu Oluşturma:** Bir veya birden fazla hizmet seçer → berber veya "Fark etmez" seçer → gerçek zamanlı müsait slotu seçer → telefon OTP ile giriş yapmamışsa doğrular → randevuyu onaylar/talebi gönderir.
4. **Takip ve Değişiklik:** Push/SMS ile onay alır; gerekirse politika süresi içinde randevuyu 1 kez erteler veya iptal eder. Dolu saat için bekleme listesine katılabilir.
5. **Hizmet ve Yorum:** Salonda hizmetini alır (`completed` işaretlenir). Sonrasında yıldız puanı ve yorum bırakır; yorum moderasyondan geçince takma adla yayınlanır.

### 2.2 İşletme Sahibi Yolculuğu
1. **Kayıt ve Başvuru:** Müşteri hesabıyla giriş yapar, "İşletmemi Ekle" akışıyla salon bilgilerini, adresini, çalışma saatlerini ve doğrulama belgelerini gönderir.
2. **Kurulum:** Platform Admini onayından sonra işletme modelini seçer (Tek Kasa veya Koltuk Kiralama), hizmet kataloğunu (fiyat/süre/buffer) tanımlar.
3. **Ekip Daveti:** Yönetici ve Usta/Kalfa üyelerini telefon numarasıyla davet eder; her çalışana verebileceği hizmetleri ve çalışma saatlerini atar.
4. **Operasyon ve Kontrol:** Günlük tüm koltuk/berber doluluğunu izler, tatil/mola blokları açar, iptal/no-show oranlarını ve (Faz 10 sonrası) hakediş/kasa özetini yönetir.

### 2.3 Yönetici (İşletme Yöneticisi / Müdür) Yolculuğu
1. **Davet Kabulü:** İşletme sahibinin gönderdiği daveti kabul eder; uygulama içi işletme paneline geçiş yapar.
2. **Günlük Akış Yönetimi:** Gelen `pending` randevuları onaylar/reddeder, telefonla/kapıdan gelen müşteriler için manuel randevu (walk-in) oluşturur.
3. **Vardiya ve Kriz Çözümü:** Hastalanan veya izne çıkan berberin takvimini kapatır, müşterilere alternatif berber/saat önerir veya işletme iptali yapar.
4. **Sınır:** İşletme sahipliğini devredemez, işletmeyi silemez, banka/IBAN/hakediş ayarlarını değiştiremez.

### 2.4 Usta / Kalfa (Personel) Yolculuğu
1. **Davet Kabulü:** İşletmeden gelen üyelik davetini kabul eder.
2. **Ajanda Takibi:** Yalnızca **kendisine atanmış** randevuları günlük/haftalık takvimde görür (diğer çalışanların randevu detaylarını veya işletme cirosunu görmez).
3. **Randevu İşlemleri:** İşletme ayarları izin veriyorsa kendi randevusunu onaylar/reddeder; hizmet sonunda randevuyu `completed` veya müşteri gelmediyse `no_show` olarak işaretler.
4. **Mola ve İzin:** Kendisi için mola/izin talebi veya uygunluk bloğu ekler (işletme politikasına göre direkt veya yönetici onayıyla).
5. **Koltuk Kiracısı Farkı:** Koltuk kiralama modelinde yalnızca kendi ürettiği randevuların özetini görür; müşteri kişisel iletişim bilgilerine (telefon numarasına) tam erişemez.

### 2.5 Platform Admini Yolculuğu
1. **İşletme Doğrulama:** Yeni açılan işletme başvurularını inceler, sahte/mükerrer kayıtları reddeder, uygun salonları onaylar.
2. **Moderasyon ve İtiraz:** NLP tarafından `flagged_for_review` durumuna düşen yorumları, kullanıcı itirazlarını ve işletme şikâyetlerini inceler; yayınlar veya reddeder.
3. **Güven ve Destek:** Yüksek no-show veya kötüye kullanım bildirimlerini inceler; gerektiğinde hesabı veya işletmeyi askıya alır (tüm aksiyonlar denetim kaydına / audit log'a yazılır).

---

## 3. İşletme İçi ve Platform Rol / İzin Matrisi

**İlkeler:**
- **En Az Yetki (Least Privilege):** Çalışanlar yalnızca kendi işini yapmak için gereken minimum veriyi görür.
- **Müşteri Verisi Koruması:** Müşteri telefon numarası maskelenir veya yalnızca işletme sahibi/yöneticisi tarafından acil operasyonel iletişim amacıyla (maskeli arama/loglu erişim) görülür; Usta/Kalfa müşteri telefonunu dışa aktaramaz.
- **Finansal İzolasyon:** Usta/Kalfa işletmenin toplam cirosunu veya diğer çalışanların kazancını göremez.

| Yetki / Kaynak | Müşteri | Usta / Kalfa (Staff) | Yönetici (Manager) | İşletme Sahibi (Owner) | Platform Admini |
|---|:---:|:---:|:---:|:---:|:---:|
| İşletme arama ve slot görüntüleme | ✅ | ✅ | ✅ | ✅ | ✅ |
| Kendi randevusunu oluşturma / iptal / erteleme | ✅ | ✅ (Müşteri modunda) | ✅ (Müşteri modunda) | ✅ (Müşteri modunda) | ❌ (Destek harici) |
| Kendi randevusunu görüntüleme (Ajanda) | Yalnızca kendi randevusu | Yalnızca kendi atanmış randevuları | İşletmedeki tüm randevular | İşletmedeki tüm randevular | Destek / Audit amaçlı |
| Randevu onay / ret / completed / no-show | ❌ | Kendi randevuları (ayar açıksa) | İşletmedeki tümü | İşletmedeki tümü | ❌ (Müdahale harici) |
| Manuel (Walk-in) randevu ekleme | ❌ | Kendi takvimine | Tüm berberlere | Tüm berberlere | ❌ |
| Müşteri tam adı ve maskelenmiş telefon | ❌ | Yalnızca ad + baş harf (ör. `Ali Y.`) | Operasyonel görünüm (maskeli/loglu) | Operasyonel görünüm (loglu) | Yalnızca hukuki/güvenlik talebi |
| Çalışma saati / mola bloğu düzenleme | ❌ | Kendi takvimi (politika dahilinde) | Tüm personel | Tüm personel + işletme | ❌ |
| Hizmet kataloğu ve fiyat/süre düzenleme | ❌ | ❌ | ✅ (Sahip izniyle) | ✅ | ❌ |
| Personel davet etme / rol değiştirme / çıkarma | ❌ | ❌ | Yalnızca Usta/Kalfa | ✅ (Tüm roller) | Askıya alma (acil) |
| İşletme finansal özeti / IBAN / hakediş (Faz 10) | ❌ | Yalnızca kendi özeti (koltuk kiralama ise) | ❌ (Kısıtlı günlük özet opsiyonel) | ✅ (Tam yetki) | Mutabakat / Audit |
| İşletme silme / sahiplik devri | ❌ | ❌ | ❌ | ✅ | Askıya alma / Kapatma |
| Yorum moderasyon kararları ve itiraz inceleme | Kendi yorumuna itiraz | ❌ | Şikâyet bildirimi | Şikâyet bildirimi | ✅ (Nihai karar + audit) |
| Platform geneli işletme onayı / ban | ❌ | ❌ | ❌ | ❌ | ✅ |

