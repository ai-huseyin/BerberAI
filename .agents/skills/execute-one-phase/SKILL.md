---
name: execute-one-phase
description: Yalnızca kullanıcının belirttiği tek yol haritası fazını planlamak, uygulamak, test etmek ve kapatmak için kullan.
---

1. `AGENTS.md` ve atanmış tek `PHASE-XX` dosyasını oku; tüm roadmap'i açma.
2. Fazın doğrudan bağımlılık çıktılarını ve mevcut ilgili kodu kontrol et.
3. En küçük uygulanabilir alt görevlere böl; kısa plan ve kabul kriterleri bildir.
4. Kullanıcı tarafından atanmış faz içinde kodu/dokümanı uygula; ilgisiz refactor yapma.
5. Her davranış değişikliğine test ekle; gerçek komutları çalıştır.
6. TODO kutularını yalnız kanıt varsa işaretle.
7. `docs/quality/PHASE-EXIT-TEMPLATE.md` formatında PASS/FAIL/NOT VERIFIED raporu hazırla.
8. Sonraki faza geçme; değişiklikleri insan incelemesine bırak.
