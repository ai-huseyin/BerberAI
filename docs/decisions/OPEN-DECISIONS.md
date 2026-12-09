# Open Decisions

Agent bu dosyaya yalnızca gerçek ürün/mimari karar bekleyen maddeleri ekler. Her madde için seçenek, öneri, etkisi ve karar sahibi yazılır. Kesinleşmiş kararları buraya bırakma; ADR'ye taşı.

| ID | Konu | Seçenekler | Öneri | Etki / risk | Durum |
|---|---|---|---|---|---|
| OD-01 | İlk pilot bölge seçimi | A) İstanbul (Kadıköy/Beşiktaş) B) Ankara (Çankaya) C) İzmir (Karşıyaka/Alsancak) | A) İstanbul Kadıköy/Beşiktaş (yüksek yoğunluk) | Saha ekibi erişimi ve ilk 25 işletme edinim hızı | Açık (Kurucu / Ürün) |
| OD-02 | Varsayılan randevu onay modu | A) Varsayılan otomatik onay (işletme isterse manuel) B) Varsayılan manuel onay (15 dk TTL) | A) Varsayılan otomatik onay (takvim güncel tutulursa dönüşüm yüksek) | Manuel onayda TTL dolumu ve müşteri kaybı riski | Açık (Ürün / Pilot görüşmesi) |
| OD-03 | Yorum kamuya açık takma ad biçimi | A) Maskelenmiş ad soyad (`A*** Y.`) B) Sistem üretimi rastgele takma ad (`BerberDostu42`) | A) Maskelenmiş ad soyad (güvenilirlik hissi) | Küçük ilçelerde kimlik tahmini riski (KVKK kontrolü gerekli) | Açık (Ürün / Hukuk) |
| OD-04 | Koltuk kiralama Faz 10 payout modeli | A) Her koltuk kiracısı ayrı PSP alt üye işyeri B) Tek işletme alt üye işyeri + raporlu mahsuplaşma | PSP ülke/sözleşme desteğine göre A veya B (hukuki onay şart) | Yanlış modelde 6493 sayılı kanun ve vergi/komisyon uyum riski | Açık (Hukuk / Mali Müşavir / PSP) |
| OD-05 | KVKK, İYS ve tüketici metinleri | A) Dış KVKK/hukuk danışmanı incelemesi B) Şablon metinlerle başlama | A) Pilot/canlı öncesi zorunlu uzman incelemesi | Aydınlatma/açık rıza eksikliğinde idari yaptırım riski | Açık (Hukuk Danışmanı) |
| OD-06 | SMS OTP sağlayıcısı ve maliyet sınırı | A) Yerel İYS/BTK uyumlu SMS sağlayıcı B) Global sağlayıcı (Twilio vb.) | A) Yerel sağlayıcı (Türkiye içi teslimat ve birim maliyet avantajı) | OTP gecikmesi veya yüksek birim maliyet | Açık (Mühendislik / Operasyon) |
