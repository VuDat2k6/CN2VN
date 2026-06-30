# CN2VN Full Test Error Report - 2026-06-16

## Scope

This report records the test run performed on the local workspace at:

`C:\Users\ACER\Desktop\CN2VN`

Test date: `2026-06-16`

Environment observed:

- Node.js: `v24.14.1`
- npm: `11.12.1`
- Python: `3.14.0`
- Frontend ESLint: `eslint@8.57.1`, `eslint-config-next@14.2.35`
- API Node ESLint: `eslint@9.39.4`, `prettier@3.8.4`
- Docker CLI: available, Docker daemon responds
- Docker Compose: `v5.1.4`
- `redis-server`: not installed in PATH
- `ffmpeg`: not installed in PATH

## Commands Run

| Area | Command | Result |
| --- | --- | --- |
| Python full test suite | `python -m pytest -q` | PASS: `73 passed in 13.59s` |
| Python compile | `python -m compileall apps\api-python` | PASS |
| API Node unit tests | `npm test -- --runInBand` in `apps/api-node` | PASS: `11 passed` |
| API Node build | `npm run build` in `apps/api-node` | PASS |
| API Node lint, no autofix | `npx eslint "src/**/*.ts"` in `apps/api-node` | FAIL: `45 problems` |
| Frontend build | `npm run build` in `apps/frontend` | PASS |
| Frontend lint | `npm run lint` in `apps/frontend` | FAIL: ESLint config import error |
| Docker compose config | `docker compose config --quiet` | PASS |
| Runtime smoke | HTTP checks for `3001`, `3002`, `8001` | FAIL: no services listening |
| Downloader smoke | `download_video()` against public MP4 | PASS: video and audio generated |
| Bilibili cookie error mapping | `_friendly_download_error()` simulated 403/login | PASS: maps to Bilibili cookie message |
| Celery broker default check | `celery_broker_available()` with default env | FAIL: Redis unavailable |

## Pass Summary

- Python unit/e2e tests currently pass.
- API Node Jest tests currently pass.
- API Node TypeScript build currently passes.
- Frontend production build currently passes.
- Docker Compose file is syntactically valid.
- The Python downloader can download a public MP4 and extract `audio.wav` using Python-managed FFmpeg.

## Critical Errors

### ERR-001 - Runtime services are not staying online

Severity: Critical

Observed smoke test result:

```text
frontend_jobs=ERROR Unable to connect to the remote server
frontend_output=ERROR Unable to connect to the remote server
gateway=ERROR Unable to connect to the remote server
python_stream=ERROR Unable to connect to the remote server
```

Port check after the test/build run:

```text
No listeners found on expected ports:
- 3001 frontend
- 3002 API gateway
- 8001 Python API
- 6379 Redis
```

Impact:

- The app can pass build/test but still be unusable after test/build commands.
- Users cannot rely on a stable local dev stack.
- Job creation and output review fail if the services are not manually restarted.

Likely causes:

- Services are started manually via ad-hoc commands, not through a single stable dev command.
- Runtime env is inconsistent between starts.
- Frontend build was run while dev server had been started previously; this has already caused Next cache/runtime instability earlier.
- Redis is not running, so the default Celery/Redis setup is incomplete.

Recommended fix:

- Add a single `dev` orchestration command or script that starts:
  - Python API
  - API Node gateway
  - Frontend
  - Worker
  - Redis or SQLite broker mode
- Add a healthcheck script that fails clearly if any required service is down.

### ERR-002 - Redis is not running, default Celery broker is unavailable

Severity: Critical

Observed command:

```text
celery_broker_available()
```

Observed result:

```text
(False, 'redis_unavailable: Timeout connecting to server')
```

Also observed:

```text
redis-server : The term 'redis-server' is not recognized as the name of a cmdlet...
```

Impact:

- Default job queue cannot work with `.env.example` values:

```text
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2
```

- Creating a Bilibili job may create a DB record, but worker processing will not start unless Redis or an alternate broker is running.

Current workaround tested:

- SQLite Celery broker files exist:

```text
apps/api-python/celery-broker.sqlite
apps/api-python/celery-results.sqlite
```

But this workaround is not encoded in `.env.example` or a durable dev script.

Recommended fix:

- Either run Redis through Docker Compose:

```powershell
docker compose up -d redis
```

- Or document and standardize the SQLite local broker mode:

```text
CELERY_BROKER_URL=sqla+sqlite:///C:/Users/ACER/Desktop/CN2VN/apps/api-python/celery-broker.sqlite
CELERY_RESULT_BACKEND=db+sqlite:///C:/Users/ACER/Desktop/CN2VN/apps/api-python/celery-results.sqlite
```

### ERR-003 - Frontend lint command is broken by ESLint config/version mismatch

Severity: High

Command:

```powershell
npm run lint
```

Location:

`apps/frontend`

Observed output:

```text
> frontend@0.1.0 lint
> eslint

Oops! Something went wrong! :(

ESLint: 8.57.1

Error [ERR_PACKAGE_PATH_NOT_EXPORTED]: Package subpath './config' is not defined by "exports" in C:\Users\ACER\Desktop\CN2VN\apps\frontend\node_modules\eslint\package.json imported from C:\Users\ACER\Desktop\CN2VN\apps\frontend\eslint.config.mjs
    at exportsNotFound (node:internal/modules/esm/resolve:314:10)
    at packageExportsResolve (node:internal/modules/esm/resolve:662:9)
    at packageResolve (node:internal/modules/esm/resolve:774:12)
    at moduleResolve (node:internal/modules/esm/resolve:859:18)
    at defaultResolve (node:internal/modules/esm/resolve:991:11)
    at #cachedDefaultResolve (node:internal/modules/esm/loader:719:20)
    at #resolveAndMaybeBlockOnLoaderThread (node:internal/modules/esm/loader:736:38)
    at ModuleLoader.resolveSync (node:internal/modules/esm/loader:765:52)
    at #resolve (node:internal/modules/esm/loader:701:17)
    at ModuleLoader.getOrCreateModuleJob (node:internal/modules/esm/loader:621:35)
```

Relevant config:

```js
import { defineConfig, globalIgnores } from "eslint/config";
```

Installed packages:

```text
eslint@8.57.1
eslint-config-next@14.2.35
```

Likely cause:

- `eslint.config.mjs` uses the flat-config import path `eslint/config`, but the installed ESLint version does not export that subpath in this environment.

Recommended fix:

- Upgrade frontend ESLint to a compatible ESLint 9 setup, or
- Replace the flat config with a Next-compatible legacy ESLint config for ESLint 8.

### ERR-004 - API Node lint fails with 44 errors and 1 warning

Severity: High

Command:

```powershell
npx eslint "src/**/*.ts"
```

Location:

`apps/api-node`

Summary:

```text
45 problems (44 errors, 1 warning)
43 errors and 0 warnings potentially fixable with the --fix option.
```

Full lint errors:

```text
C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\auth\auth.module.ts
  21:25  error  Replace `·expiresIn:·(config.get<string>('JWT_EXPIRES_IN')·??·'7d')·as·JwtSignOptions['expiresIn']` with formatted multiline version  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\auth\auth.service.spec.ts
  14:71  error  Replace `UnauthorizedException` with multiline formatting  prettier/prettier
  22:74  error  Replace `UnauthorizedException` with multiline formatting  prettier/prettier
  42:69  error  Replace inline JWT payload with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\auth\auth.service.ts
   9:29  error  Replace env fallback expression with multiline formatting  prettier/prettier
  20:17  error  This assertion is unnecessary since it does not change the type of the expression  @typescript-eslint/no-unnecessary-type-assertion
  27:13  error  Replace inline refresh token response with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\auth\jwt.guard.ts
  1:9   error  Replace import list with multiline formatting  prettier/prettier
  9:28  error  Replace `.switchToHttp()` with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\auth\roles.guard.ts
  17:28  error  Replace `.switchToHttp()` with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\common\api-response.ts
  7:23  error  Replace function args with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\jobs\jobs.controller.ts
   1:9   error  Replace import list with multiline formatting  prettier/prettier
   2:9   error  Replace class-validator import list with multiline formatting  prettier/prettier
  93:19  error  Replace transcript patch args with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\jobs\jobs.service.ts
  14:25  error  Insert newline formatting  prettier/prettier
  17:18  error  Replace proxy args with multiline formatting  prettier/prettier
  18:43  error  Replace HTTP request call with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\main.ts
  12:1  warning  Promises must be awaited, ended with .catch/.then rejection handler, or explicitly ignored  @typescript-eslint/no-floating-promises

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\output-videos\output-videos.controller.ts
  1:9  error  Replace import list with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\output-videos\output-videos.service.spec.ts
  15:17  error  Replace publishVideo expectation with multiline formatting  prettier/prettier
  25:17  error  Replace publishVideo expectation with multiline formatting  prettier/prettier
  32:41  error  Replace publishVideo args with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\output-videos\output-videos.service.ts
  12:25  error  Replace Python API URL fallback with multiline formatting  prettier/prettier
  26:19  error  Replace metadata object with multiline formatting  prettier/prettier
  61:16  error  Replace publishVideo args with multiline formatting  prettier/prettier
  77:13  error  Replace publish return object with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\series\series.controller.ts
   1:9   error  Replace import list with multiline formatting  prettier/prettier
   2:9   error  Replace class-validator import list with multiline formatting  prettier/prettier
  81:18  error  Replace confirmEpisode params with multiline formatting  prettier/prettier
  82:30  error  Replace proxy call with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\series\series.service.ts
  14:25  error  Insert newline formatting  prettier/prettier
  17:18  error  Replace proxy args with multiline formatting  prettier/prettier
  18:43  error  Replace HTTP request call with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\sources\sources.controller.ts
  2:9  error  Replace class-validator import list with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\sources\sources.service.ts
  14:25  error  Insert newline formatting  prettier/prettier
  17:18  error  Replace proxy args with multiline formatting  prettier/prettier
  18:43  error  Replace HTTP request call with multiline formatting  prettier/prettier

C:\Users\ACER\Desktop\CN2VN\apps\api-node\src\ws\jobs.gateway.ts
   3:9   error  Replace import list with multiline formatting  prettier/prettier
  25:16  error  Replace `.to(jobId)` with multiline formatting  prettier/prettier
  33:36  error  Replace Redis URL config object with multiline formatting  prettier/prettier
  34:36  error  Replace logger.warn call with multiline formatting  prettier/prettier
  34:99  error  Unsafe member access .message on an `any` value  @typescript-eslint/no-unsafe-member-access
  37:49  error  Replace progress payload type with multiline formatting  prettier/prettier
  40:35  error  This assertion is unnecessary since the receiver accepts the original type of the expression  @typescript-eslint/no-unnecessary-type-assertion
  42:24  error  Replace subscribe error logger message with multiline formatting  prettier/prettier
```

Impact:

- CI would fail if lint is enforced.
- Most errors are formatting, but there are real TypeScript safety issues:
  - `no-floating-promises` in `src/main.ts`
  - unsafe `any.message` access in `src/ws/jobs.gateway.ts`
  - unnecessary assertions in auth/ws code

Recommended fix:

- Run Prettier/ESLint fixes deliberately.
- Then manually fix the remaining TypeScript safety warnings.
- Change `npm run lint` because current script uses `--fix`, which mutates files and is not ideal for CI-only checking.

### ERR-005 - Live Bilibili download is not fully verifiable without a real URL and cookies

Severity: High

What was verified:

- Public MP4 download works.
- Audio extraction works.
- Bilibili cookie/login errors are mapped to a clear message.

Public MP4 smoke result:

```text
video_exists True 1128375
audio_exists True 161870
```

Simulated Bilibili cookie error result:

```text
bilibili_download_requires_cookies: export Bilibili cookies to cookies.txt or set BILIBILI_COOKIE_FILE / BILIBILI_COOKIES_FROM_BROWSER
```

What was not verified:

- A real live Bilibili URL was not tested because no real Bilibili URL/cookie was provided in the test request.

Impact:

- The downloader code path is better than before, but real Bilibili reliability is still unproven.
- Some Bilibili videos require login cookies, region access, or anti-bot handling.

Required next test:

```powershell
cd apps\api-python
python - << manual equivalent:
from pathlib import Path
from pipeline.download import download_video
download_video("REAL_BILIBILI_URL", Path("storage/manual-bilibili-test"))
```

Required cookie options:

```text
apps/api-python/cookies.txt
```

or:

```text
BILIBILI_COOKIE_FILE=C:\path\to\cookies.txt
BILIBILI_COOKIES_FROM_BROWSER=chrome
```

### ERR-006 - `.env.example` ports and runtime ports are inconsistent

Severity: Medium

Observed `.env.example`:

```text
API_NODE_PORT=3000
API_PYTHON_PORT=8000
FRONTEND_PORT=3001
```

Observed runtime setup used during recent app work:

```text
Frontend: 3001
API gateway: 3002
Python API: 8001
```

Impact:

- New users following `.env.example` may start the gateway on `3000`, while frontend has been configured locally to use `3002`.
- Python API moved to `8001` because port `8000` previously became stuck.
- The UI/service badges can become misleading if env values are not centralized.

Recommended fix:

- Update `.env.example` and startup scripts to one canonical local stack.
- Avoid hardcoded fallback ports that disagree between apps.

### ERR-007 - Docker services are not running

Severity: Medium

Docker daemon responds:

```text
docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

No containers are running.

Compose file validates:

```text
docker compose config --quiet
```

Result: PASS.

Impact:

- Redis, Postgres, and MinIO from `docker-compose.yml` are not available.
- The local app currently falls back to SQLite DB for Python, but the designed stack expects Redis and other services.

Recommended fix:

```powershell
docker compose up -d redis postgres minio minio-setup
```

Then start API/worker with Redis env.

### ERR-008 - `ffmpeg` is not available as a shell command

Severity: Medium

Observed:

```text
ffmpeg : The term 'ffmpeg' is not recognized as the name of a cmdlet...
```

Impact:

- Shell-based scripts/tests using `shutil.which("ffmpeg")` skip or fail.
- Python pipeline can still work because `static-ffmpeg` is installed and `pipeline.ffmpeg_utils` adds its paths.
- Non-Python tooling or direct command-line debugging cannot use `ffmpeg`.

Recommended fix:

- Either install FFmpeg globally and add it to PATH, or
- Update all test fixtures/scripts to use `pipeline.ffmpeg_utils.run_ffmpeg()` instead of raw shell `ffmpeg`.

### ERR-009 - No real source discovery integration

Severity: Medium

Current behavior:

- `Source Agent` no longer fabricates Bilibili BV URLs.
- `/sources/search` can return an empty list unless a real discovery backend is implemented or fixture mode is explicitly enabled.

Impact:

- This is safer than fake URLs, but product discovery is not functional yet.
- Users must paste real Bilibili URLs manually in Jobs.

Recommended fix:

- Implement real Bilibili discovery/search integration, or
- Rename the current Discover page to make it clear that it is not production discovery yet.

### ERR-010 - Test artifacts are being created in app directories

Severity: Low

Observed generated artifacts:

```text
apps/api-python/celery-broker.sqlite
apps/api-python/celery-results.sqlite
apps/api-python/storage/test-report-download/
apps/api-python/storage/smoke-download/
logs/
```

Impact:

- Workspace becomes noisy.
- These files can confuse users into thinking they are app data or demo assets.

Recommended fix:

- Add generated test/runtime artifacts to `.gitignore`.
- Prefer a single `tmp/` or `.runtime/` directory for local generated files.

## Test Gaps

These were not fully tested in this run:

1. Real Bilibili download with an actual user-provided URL.
2. Real Bilibili authenticated download with browser cookies.
3. Full end-to-end job from Bilibili URL through ASR, translation, TTS, transform, and output video creation.
4. Live Ollama/OpenAI translation quality.
5. Live YouTube upload, because the app is configured for dry-run/local behavior unless OAuth is provided.
6. Browser-level UI testing with Playwright, because the frontend project does not currently include Playwright.

## Recommended Fix Order

1. Stabilize local runtime startup:
   - one command for frontend, gateway, Python API, worker, Redis
   - healthcheck after startup
2. Fix Redis/broker setup:
   - Docker Redis or documented SQLite broker mode
3. Fix frontend ESLint config/version mismatch.
4. Run API Node Prettier/ESLint cleanup.
5. Standardize ports in `.env.example`.
6. Add a real Bilibili URL + cookie test fixture.
7. Implement real source discovery or clearly mark Discover as unavailable.
8. Add `.gitignore` entries for runtime/test artifacts.

## Bottom Line

The core automated tests and builds are mostly green, but the app is not production-ready locally because:

- runtime services are not stable,
- default queue config depends on Redis that is not running,
- lint is broken/failing in both frontend and API Node,
- live Bilibili download has not been proven with a real URL/cookie,
- and source discovery is not real yet.
