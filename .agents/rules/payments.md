---
trigger: glob
globs: "**/*payment*, **/*payout*, **/*ledger*, **/*refund*, **/*webhook*"
description: Ödeme, defter, iade ve webhook güvenlik kuralları.
---

- PAN/CVV veya tam kart verisi uygulama sunucusunda saklama; PSP hosted UI/SDK/tokenization kullan.
- Webhook imzasını ve replay korumasını doğrula; handler idempotent olmalı.
- Client payment success bilgisine güvenme; provider server-to-server sonucu doğrula.
- Para hareketlerini append-only ledger ile kaydet; geçmiş hareketi sessizce güncelleme/silme.
- Tek kasa ve alt üye işyeri payout modellerini karıştırma; sağlayıcının güncel sözleşme/ülke desteğini doğrula.
- Canlı işlem, payout, iade veya production secret kullanımı için açık insan onayı al.
