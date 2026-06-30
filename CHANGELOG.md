# Changelog

## [Giai doan 10] - 2026-06-15

- Synced README, API reference, changelog, and agent/task comments after Prompt 9 review fixes.
- Updated verification counts to 34 unit tests, 35 E2E tests, and 10 NestJS tests.

## [Giai doan 9] - 2026-06-15

- Fixed JWT refresh to verify signatures instead of decoding untrusted tokens.
- Restricted demo password fallback to non-production and documented `AUTH_DEMO_PASSWORD`.
- Removed frontend publish mutation success fallbacks so UI cannot show approve/upload/publish success after API failure.
- Enforced database-backed source risk assessments before source approval or job creation.
- Changed Alembic default URL to SQLite dev instead of a password-bearing Postgres sample.

## [Giai doan 7] - 2026-06-15

- Completed Transform Agent commands for pillarbox, logo overlay, BGM loop, subtitle burn, rollback, and DB idempotency guard.
- Hardened storage cleanup to delete only old completed processing files and retain recent outputs.
- Added Prometheus/Grafana operational dashboard export, daily job limit hook, and job failure error logging.
- Expanded E2E coverage for transform and error recovery flows; full E2E suite now has 35 passing tests.

## [Giai doan 0-10] - 2026-06-14

- Bootstrapped CN2VN monorepo and service scaffolds.
- Added Python pipeline, FastAPI/Celery structure, SQLAlchemy models, and agents.
- Added NestJS gateway modules, Next.js dashboard pages, and documentation sync.
