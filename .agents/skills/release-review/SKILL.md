---
name: release-review
description: Beta, APK dağıtımı veya production öncesi yayın hazırlığını kanıta dayalı kontrol etmek için kullan.
---

1. Atanmış release kapsamını ve tamamlanan fazların kabul raporlarını oku; tüm dokümanları yeniden yükleme.
2. CI, test, security scan, booking race, payment sandbox, migration ve restore kanıtlarını kontrol et.
3. Privacy/account deletion, UGC report/block/moderation, camera/location consent ve imzalı APK / checksum doğrulamalarını kontrol et.
4. SLO, monitoring, alert, rollback/feature flag ve incident runbook durumunu kontrol et.
5. Her maddeyi PASS/FAIL/NOT VERIFIED + kanıtla raporla.
6. Deploy, destructive migration veya live payment başlatma. Bunlar insan onayı gerektirir.
