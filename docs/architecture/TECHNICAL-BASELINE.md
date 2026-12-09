# Teknik Baseline (Faz 02'de ADR ile kesinleştir)

Önerilen başlangıç: Flutter mobil; Python/FastAPI backend; PostgreSQL + PostGIS; Redis (cache/rate limit/queue yardımcı katmanı); background worker; Next.js admin; S3 uyumlu object storage + CDN; Docker ve CI. Backend modüler monolit olarak başlar.

**Değişmezler:** PostgreSQL kritik booking/ledger tutarlılığı için source of truth; Redis tek başına booking lock değildir. Tarihler UTC saklanır ve shop timezone ile gösterilir. API fiyat/süre/yetki/müsaitlik/ödeme doğruluğunun otoritesidir. Para alanları decimal/numeric'tir.

Bu öneriler ölçüm, ekip yetkinliği ve ADR ile doğrulanmadan nihai mimari sayılmaz. Ölçülmüş darboğaz olmadan mikroservis kurma.
