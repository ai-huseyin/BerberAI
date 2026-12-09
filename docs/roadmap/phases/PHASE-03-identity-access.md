# Faz 03 — Kimlik doğrulama ve erişim kontrolü

**Amaç:** Güvenli kayıt, SMS doğrulama, sosyal giriş, oturum yönetimi ve rol/işletme bazlı yetkiyi sağlamak.

- **Bağımlılıklar:** Faz 01–02
- **Bu fazın sınırı:** Kimlik ve yetki backend'i ile temel istemci akışları.
- **Çıktılar:** Auth API; rol/izin test matrisi; session yönetimi; hesap kurtarma/silme akışları

> Agent talimatı: Yalnızca bu dosyayı, belirtilen bağımlılıkların somut çıktılarını ve ilgili kaynak kodunu incele. Diğer faz dosyalarını topluca okuma. Önce kısa uygulama planı çıkar; bu fazı uygula, test et ve kabul kriterlerini raporla. Sonraki faza geçme.

## TODO

- [ ] Telefonu E.164 formatında normalize et; OTP challenge'ı hashli sakla, kısa süre, tek kullanım, deneme limiti ve yeniden gönderim beklemesi uygula.
- [ ] OTP endpointlerini IP, telefon, cihaz ve hesap bazında rate limit et; SMS maliyet/abuse alarmı ekle.
- [ ] Google/Apple OIDC akışında state, nonce, PKCE ve güvenli hesap bağlama kontrollerini uygula.
- [ ] Access token kısa ömürlü; refresh token rotation, reuse detection, revoke ve cihaz oturum listesi tasarla.
- [ ] Mobil tokenları iOS Keychain / Android Keystore destekli güvenli depoda tut.
- [ ] Parola varsa Argon2id gibi modern hash kullan; düz veya geri çözülebilir parola saklama.
- [ ] Platform admini ve işletme sahibi için MFA; hassas işlemlerde step-up authentication ekle.
- [ ] Her endpointte server-side authentication + authorization + shop membership kontrolü uygula.
- [ ] BOLA/IDOR testleri yaz: başka kullanıcının randevu/yorum/ödeme kaydına ID değiştirerek erişilemesin.
- [ ] Yetki matrisini test et: customer, owner, manager, barber, platform support/admin.
- [ ] Hesap kurtarma, telefon değiştirme, oturum kapatma ve tüm cihazlardan çıkış akışları ekle.
- [ ] Hesap silme talebini başlat; yasal saklama zorunluluğu olan kayıtları kişisel profilden ayırma politikasını dokümante et.
- [ ] Giriş hatalarında hesap varlığını veya hassas bilgiyi sızdırma.

## Kabul kriterleri

- [ ] OTP tekrar kullanılamıyor ve brute force/rate abuse testleri geçiyor.
- [ ] Access/refresh token lifecycle ve iptal testleri geçiyor.
- [ ] Rol ve tenant dışı erişim testleri reddediliyor.
- [ ] Admin MFA aktif ve hassas işlem doğrulaması var.
- [ ] Hesap silme/kurtarma akışları uçtan uca test edilmiş.

## Teslim edilecekler

- [ ] Auth API
- [ ] rol/izin test matrisi
- [ ] session yönetimi
- [ ] hesap kurtarma/silme akışları

## Faz kapatma kuralı

Bu fazın tüm zorunlu kabul kriterleri kanıtlanmadan `DONE` yazma. Başarısız veya çalıştırılmamış testleri açıkça `FAIL` ya da `NOT VERIFIED` olarak raporla.
