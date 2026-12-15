---
trigger: always_on
description: GitHub'a commit, branch ve faz bazlı sürüm kontrolü kuralları.
---

- `main` branch'i her zaman temiz ve çalışır tutulur; doğrudan `main` üzerine commit veya force-push yapma.
- Her faz için `ROADMAP-INDEX.md` sırasına uygun ayrı bir branch aç: `phase/<XX>-<faz-adi>` (ör. `phase/00-product-discovery`, `phase/01-engineering-foundation`).
- Faza başlamadan önce aktif branch'in doğru faz branch'i olduğunu `git branch --show-current` ile doğrula; yanlış branch'te geliştirme veya commit yapma.
- Bir faz branch'inde yalnızca o fazın kapsamındaki değişiklikleri tut; alakasız dosya veya sonraki fazların işlerini aynı commit/branch'e karıştırma.
- Commit mesajlarını faz etiketli Conventional Commits formatında yaz: `<tip>(phase-XX): <kısa özet>` (ör. `feat(phase-03): add sms otp verification`, `docs(phase-00): define mvp scope`, `test(phase-06): add double-booking tests`).
- İzin verilen commit tipleri: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `build`.
- Commit öncesi `git status` ve `git diff` kontrolü yap; `.env`, secret, API key, OTP, PII veya geçici dosyaları kesinlikle stage/commit etme.
- Küçük ve atomik commit'ler at; ilgili testler ve kabul kontrolleri geçmeden faz kapanış commit'i atma.
- Faz tamamlandığında branch'i `git push -u origin phase/<XX>-<faz-adi>` ile push edip `main` için PR hazırla; kullanıcı onayı olmadan `main`'e merge etme.

