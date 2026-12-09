# Barber Platform — Workspace Instructions

- Work only on the phase explicitly assigned by the user. Do not read all phase files.
- Read `ROADMAP-INDEX.md` only for phase order; then read only the named `docs/roadmap/phases/PHASE-XX-*.md` file and directly relevant source files.
- Follow the active `.agents/rules/*.md` rules and load a skill only when its workflow is needed.
- Make small, reviewable changes. Do not rewrite unrelated files or add dependencies without a reason.
- Backend is authoritative for identity, permissions, tenant scope, prices, durations, availability, booking state, payments and loyalty. Never trust client-supplied values for these.
- Protect personal data and secrets. Never put credentials, OTPs, payment card data or production data in source, prompts, logs or fixtures.
- Add tests for behavior changes. Report exact commands and results; never claim unrun tests passed.
- Do not run destructive migrations, production actions, live payments, deployments or paid external operations without explicit human approval.
- Do not mark TODOs complete without implementation evidence and passing acceptance checks.
- Stop at the end of the assigned phase and report: files changed, tests, risks, unfinished items and next phase.
