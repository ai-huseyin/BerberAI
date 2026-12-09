---
name: security-review
description: Kod, API, veri modeli veya sürüm için hedefli güvenlik incelemesi yapmak gerektiğinde kullan.
---

1. İncelenecek kapsamı daralt; tüm repo yerine ilgili diff ve akışları oku.
2. Kimlik, yetki, tenant sınırı, input validation, secret/log, rate limit ve veri saklamayı kontrol et.
3. Booking için yarış/transaction/constraint; ödeme için webhook/idempotency/ledger kontrollerini ayrıca yap.
4. Bulguları severity, etki, dosya/kanıt ve düzeltme önerisiyle sırala.
5. Test etmeden PASS deme; doğrulanamayanları NOT VERIFIED yaz.
6. Sadece kullanıcı onayıyla düzeltme uygula; production işlemi yapma.
