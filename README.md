# CN2VN Video Agent

CN2VN localizes short Chinese story/drama series into Vietnamese using a local-first pipeline:

`yt-dlp -> faster-whisper -> Ollama -> edge-tts -> audio sync -> FFmpeg transform -> reviewed publishing`.

## Features Available

- [x] Monorepo scaffold for Next.js, NestJS, FastAPI, Celery, and tests
- [x] Python dubbing pipeline modules with testable wrappers
- [x] SQLAlchemy models and Alembic baseline migration
- [x] FastAPI job, transcript, risk, and series endpoints
- [x] NestJS gateway modules for auth, jobs, output videos, and WebSocket progress
- [x] Next.js dashboard pages for jobs, sources, series, and publishing review
- [x] Risk, source, series, transform, and publishing agents
- [x] Unit and E2E smoke tests for critical business rules
- [x] Prometheus-style metrics endpoint and Grafana dashboard export
- [x] Storage cleanup job with processing/output TTL safeguards
- [x] Security review fixes for JWT refresh, source risk enforcement, and publish UI state

## Quick Start

Start Docker Desktop before running the local stack. The script uses Docker Compose
for Redis, PostgreSQL, MinIO, and optionally Ollama.

```powershell
cp .env.example .env
pip install -r apps/api-python/requirements.txt
cd apps/api-node
npm install
cd ..\frontend
npm install
cd ..\..
.\dev-start.ps1
```

The local app uses these canonical ports:

- Frontend: http://localhost:3001
- API gateway: http://localhost:3000/api/v1
- Python API: http://localhost:8000
- Redis: localhost:6379
- PostgreSQL: localhost:5433
- MinIO: http://localhost:9000
- Ollama: http://localhost:11434 when `LLM_PROVIDER=ollama`

Translation is local-first with `LLM_PROVIDER=ollama`. `LLM_PROVIDER=offline`
is available only for dry-run tests and should not be used for production
videos.

`dev-start.ps1` runs preflight checks for Docker and app ports, starts the
required services, creates the MinIO bucket, and then healthchecks the Python API
and NestJS gateway. If a service fails, inspect the background job logs below.

Keep the `dev-start.ps1` terminal open. To inspect background job logs:

```powershell
Receive-Job -Name python-api -Keep
Receive-Job -Name celery-worker -Keep
Receive-Job -Name nest-gateway -Keep
Receive-Job -Name frontend -Keep
```

Stop the local stack:

```powershell
.\dev-stop.ps1
```

## Tests

```bash
python -m pytest tests/unit -v
python -m pytest tests/e2e -v -m "not requires_real_api"
```

Smoke test a real source download or a local/direct video URL:

```powershell
python apps/api-python/scripts/smoke_download.py "https://www.bilibili.com/video/BV..."
```

For protected Bilibili videos, set `BILIBILI_COOKIE_FILE` or
`BILIBILI_COOKIES_FROM_BROWSER` in `.env` first.

Latest local verification:

- Unit suite: 44 passed
- E2E smoke suite: 36 passed with `-m "not requires_real_api"`
- NestJS: lint passed, build passed, 11 tests passed
- Next.js: lint passed, production build passed

## Known Issues

- Full ASR/TTS/video processing requires system FFmpeg and optional heavyweight model dependencies.
- Real Bilibili downloads may require `BILIBILI_COOKIE_FILE` or `BILIBILI_COOKIES_FROM_BROWSER`.
- Source discovery is intentionally conservative until a real Bilibili discovery backend is implemented; paste known URLs for production-like testing.
- YouTube upload requires OAuth values in `.env`; no token is stored in the database.
- `YOUTUBE_DRY_RUN=true` keeps YouTube upload local and deterministic during dev.
- TikTok publishing is manual-only by design.
- Auth is still a demo password flow; set `AUTH_DEMO_PASSWORD` and `JWT_SECRET` before any shared deployment.

## Documentation

- Source of truth: `docs/CN2VN_System_Design_v2.md`
- Build prompts/reference: `docs/CN2VN_Build_Prompts.md`
- API reference: `docs/API.md`
- Grafana dashboard: `docs/grafana-cn2vn-dashboard.json`
