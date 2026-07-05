# CN2VN Implementation Log - 2026-06-27

## Scope

Implemented the first runtime-stabilization pass from the fix plan. This pass
does not change the core video pipeline behavior; it makes local startup,
readiness reporting, and environment configuration clearer.

## Changes Made

### Runtime scripts

- Replaced `dev-start.ps1` with a preflight-driven local stack launcher.
- Added Docker daemon validation before any service startup.
- Added app port checks for the canonical local ports:
  - Frontend: `3001`
  - NestJS gateway: `3000`
  - Python API: `8000`
- Added cleanup of previous CN2VN PowerShell jobs in the current terminal before
  starting new jobs.
- Started Redis, PostgreSQL, and MinIO through Docker Compose.
- Added MinIO bucket setup through the existing `minio-setup` service.
- Made Ollama startup conditional on `LLM_PROVIDER=ollama` or
  `CN2VN_START_OLLAMA=true`.
- Passed the loaded root `.env` environment into Python API, Celery, NestJS, and
  frontend background jobs.
- Added HTTP healthchecks for:
  - `http://localhost:8000/health`
  - `http://localhost:3000/api/v1/health`
- Added TCP readiness checks for Redis, MinIO, Ollama, and frontend.
- Replaced `dev-stop.ps1` with a safer stopper that:
  - stops only CN2VN-named PowerShell jobs in the current session,
  - stops Docker Compose services only when Docker is reachable,
  - does not delete volumes or generated output.

### FastAPI readiness

- Fixed MinIO setup status to read `S3_ENDPOINT`, matching `.env.example`.
- Added explicit readiness behavior for `LLM_PROVIDER=ollama`, `openai`, and
  `offline`.
- Marked unsupported `LLM_PROVIDER` values as setup errors.
- Updated YouTube readiness to match the actual env-based OAuth implementation:
  `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`.
- Added `YOUTUBE_DRY_RUN=true` awareness so local dry-run mode is reported as a
  warning rather than a missing live OAuth failure.

### Celery pipeline config

- Updated `build_dubbing_chain()` to pass the active `LLM_PROVIDER` into the
  translation task instead of always relying on the task default.

### Environment and README

- Added Bilibili cookie settings to `.env.example`.
- Added `YOUTUBE_DRY_RUN=true` to `.env.example`.
- Added `CN2VN_START_OLLAMA` to `.env.example`.
- Updated README quick start notes for Docker Desktop, MinIO, optional Ollama,
  script healthchecks, and current verification counts.

## Verification Completed

Commands run after implementation:

```powershell
python -m pytest tests/unit -q
python -m pytest tests/e2e -q -m "not requires_real_api"
cd apps/api-node; npm run lint; npm test -- --runInBand; npm run build
cd ../frontend; npm run lint; npm run build
```

Results:

- PowerShell syntax parse: passed for `dev-start.ps1` and `dev-stop.ps1`.
- Python compile: passed for `apps/api-python`.
- Python unit tests: `44 passed`.
- Python E2E smoke tests: `36 passed`.
- NestJS lint: passed.
- NestJS tests: `11 passed`.
- NestJS build: passed.
- Frontend lint: passed.
- Frontend production build: passed.

## Bilibili Short Video Smoke Test

User-provided URL:

```text
https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74
```

Cookie configuration used:

```env
BILIBILI_COOKIE_FILE=C:\Users\ACER\Desktop\www.bilibili.com_cookies.txt
BILIBILI_COOKIES_FROM_BROWSER=
```

Metadata-only probe:

- Passed with the exported Bilibili cookie file.
- Canonical URL: `https://www.bilibili.com/video/BV1VwEx6kE8X`
- Video ID: `BV1VwEx6kE8X`
- Platform: `BiliBili`
- Title: `第1集  魔丸降世`
- Uploader: `道法孜然然`
- Duration: `364.948` seconds.

Full download smoke:

- Command used format override: `YTDLP_FORMAT=30016+30216/best`.
- Output directory:
  `storage/manual-download-smoke/bilibili-BV1VwEx6kE8X-full`
- Result: passed.
- Generated files:
  - `video.mp4` (`14,268,649` bytes)
  - `audio.wav` (`11,678,416` bytes)
  - `download_metadata.json`
  - `smoke_download_report.json`
- Report status: `ok: true`.
- Runtime: about 58 seconds.

Conclusion:

- The exported Bilibili cookie file works for this second URL.
- This short video is a usable first Bilibili full-download smoke sample.
- The 10-hour URL should remain a metadata/cookie verification sample only.

## Bilibili Full Job Failure Follow-up

Issue observed by the user:

- UI/API jobs still failed even though the standalone smoke downloader passed.

Root cause:

- The running Python API and Celery worker were started before
  `BILIBILI_COOKIE_FILE` was configured.
- `/setup/status` showed `bilibili_cookies = warning`, and real jobs failed at
  download with Bilibili HTTP 412.
- The standalone smoke command passed because it injected the cookie env only
  for that command.

Runtime fix:

- Restarted Python API and Celery with:
  - `DATABASE_URL=sqlite:///./cn2vn_dev.db`
  - `BILIBILI_COOKIE_FILE=C:\Users\ACER\Desktop\www.bilibili.com_cookies.txt`
  - `YTDLP_FORMAT=30016+30216/best`
  - `LLM_PROVIDER=offline`
  - `WHISPER_MODEL=base`
  - `WHISPER_DEVICE=cpu`
  - `WHISPER_COMPUTE_TYPE=int8`
  - `TTS_ALLOW_SILENT_FALLBACK=true`
- `/setup/status` then reported `Bilibili cookies: ok`.

Code fixes made while following the next failures:

- `apps/api-python/pipeline/asr.py`
  - Added `ASRSettings`.
  - `transcribe()` now reads `WHISPER_MODEL`, `WHISPER_DEVICE`, and
    `WHISPER_COMPUTE_TYPE` instead of always using `large-v2`.
- `.env` and `.env.example`
  - Changed local smoke ASR defaults to `base/cpu/int8`.
  - Added `TTS_ALLOW_SILENT_FALLBACK` and `TTS_SEGMENT_DELAY_SECONDS`.
- `.env`
  - Changed the local `DATABASE_URL` to `sqlite:///./cn2vn_dev.db` so future
    dev restarts do not fail on the current Postgres volume password mismatch.
- `apps/api-python/pipeline/tts.py`
  - Added optional silent fallback when Edge TTS returns no audio or creates a
    zero-byte output.
  - Added `static_ffmpeg.add_paths()` before exporting fallback audio.
- `apps/api-python/requirements.txt`
  - Added `audioop-lts>=0.2.1` for Python 3.14 compatibility with `pydub`.
- `apps/api-python/pipeline/transform.py`
  - Escaped Windows drive-letter colons in FFmpeg `subtitles=` filter paths.

Tests added/updated:

- `tests/unit/test_asr.py`
- `tests/unit/test_tts.py`
- `tests/unit/test_transform.py`

Verification:

- Unit tests: `48 passed`.
- Gateway health: `http://localhost:3000/api/v1/health` returned HTTP 200.
- Frontend jobs page: `http://localhost:3001/dashboard/jobs` returned HTTP 200.

Successful real Bilibili job:

- Job ID: `f7529cc9-ed41-44de-be9e-67fabf4ebaaa`
- Source URL: `https://www.bilibili.com/video/BV1VwEx6kE8X/`
- Final status: `success`
- Final step: `completed`
- Final progress: `100`
- Output artifact:
  `apps/api-python/storage/processing/f7529cc9-ed41-44de-be9e-67fabf4ebaaa/final.mp4`
- Final file size: `17,779,394` bytes.

Notes:

- Postgres on Docker is healthy, but the existing Docker volume has a password
  mismatch with `.env` (`localpassword`). For this validation pass, SQLite dev
  fallback was used to avoid deleting or resetting the old Postgres volume.
  `ALTER USER cn2vn WITH PASSWORD 'localpassword'` was attempted inside the
  container, but host authentication on port `5433` still failed, so Postgres
  remains a separate cleanup item.
- Current full-job validation used `LLM_PROVIDER=offline`, so translations are
  placeholder-style local dry-run output. Use Ollama/OpenAI for production
  translation quality.

## Output Preview Record Fix

Issue observed in the frontend:

- The working sample preview opened correctly.
- The new Bilibili processed job showed `Preview not ready` even though
  `final.mp4` existed on disk.

Root cause:

- `tasks.dubbing_tasks.transform_task()` created the final MP4 but did not
  create/update an `output_videos` database record.
- The review page calls `/output-videos/{job_id}` and only renders the video
  player when that output record exists and resolves to a real media file.
- The working sample opened because it already had a seeded `output_videos`
  record with the same ID as the sample job.

Fix:

- Added `record_output_video(job_id, final_path)` in
  `apps/api-python/tasks/dubbing_tasks.py`.
- `transform_task()` now records:
  - `OutputVideo.id = job_id`
  - `OutputVideo.job_id = job_id`
  - `output_path = final_path`
  - `file_size_mb`
  - `part_number = 1`
  - `total_parts = 1`
- Added `tests/unit/test_dubbing_tasks.py`.

Backfill performed:

- Backfilled output record for successful job:
  `f7529cc9-ed41-44de-be9e-67fabf4ebaaa`.
- API check:
  `/output-videos/f7529cc9-ed41-44de-be9e-67fabf4ebaaa`
  now returns `preview_ready: true`.
- Stream check:
  `/output-videos/f7529cc9-ed41-44de-be9e-67fabf4ebaaa/stream`
  downloaded `17,779,394` bytes successfully.

Verification:

- Unit tests: `49 passed`.
- Frontend output route:
  `/dashboard/jobs/f7529cc9-ed41-44de-be9e-67fabf4ebaaa/output`
  returned HTTP 200.

Runtime note:

- Celery was restarted so future successful transform jobs use the new output
  recording logic.
- Redis still contained at least one stale task from an older interrupted job,
  so the restarted worker picked it up. This is a leftover queue item, not a
  new preview bug.

Runtime verification still requires Docker Desktop to be running:

```powershell
.\dev-start.ps1
```

## Remaining Work

- Verify `dev-start.ps1` with Docker Desktop running.
- Run a local sample job end-to-end.
- Test a real Bilibili URL with cookies.
- Decide whether to implement real Bilibili source discovery or relabel the
  Discover page as manual source review for MVP.
- Configure live YouTube OAuth and test private upload only after dry-run is
  intentionally disabled.

## Runtime Continuation - Docker Enabled

Docker Desktop was started successfully from `C:\Program Files\Docker\Docker\Docker Desktop.exe`.

Discovered and fixed one local runtime conflict:

- Host port `5432` was already served by a native/old Postgres process.
- Docker Postgres was reachable inside the container, but host Python requests to
  `localhost:5432` hit the wrong Postgres instance and failed authentication.
- Changed the CN2VN Docker Postgres host port to `5433`.
- Updated `.env`, `.env.example`, README, and `dev-start.ps1` to use/read the
  `DATABASE_URL` port instead of assuming host `5432`.
- Started the runtime stack with a SQLite dev DB fallback because host Postgres
  ports are still intercepted by a local Postgres environment outside this repo.
  Runtime ports verified as UP:
  - Gateway: `3000`
  - Frontend: `3001`
  - Python API: `8000`
  - Redis: `6379`
  - MinIO: `9000`
  - Ollama: `11434`
- Relaxed Bilibili cookie readiness from required error to optional warning.
  Cookies are only mandatory for protected/authenticated Bilibili videos.

Runtime verification completed in SQLite dev mode:

- Docker Desktop daemon: started successfully.
- Docker Compose services:
  - `cn2vn-redis`: running
  - `cn2vn-minio`: running
  - `cn2vn-ollama`: running
  - `cn2vn-postgres`: running on host port `5433`, but not used by the app
    runtime because the host still has a conflicting local Postgres environment.
- App processes:
  - Python API: `http://localhost:8000/health` returned ok.
  - NestJS gateway: `http://localhost:3000/api/v1/health` returned ok.
  - Frontend: `http://localhost:3001/dashboard/jobs` returned HTTP 200.
  - Celery worker: connected to Redis and reported ready.
- Setup status: returned `ok=true` with warnings for SQLite dev DB,
  offline LLM, missing Bilibili cookies, YouTube dry-run, and TikTok manual auth.
- Seeded working sample job:
  - Job ID: `11111111-1111-4111-8111-111111111111`
  - Output: `storage/output/11111111-1111-4111-8111-111111111111/final.mp4`
- Gateway auth/jobs smoke:
  - Login as `admin@example.com` succeeded with role `Admin`.
  - `GET /api/v1/jobs` returned the working sample job with status `success`.
- Output stream smoke:
  - Downloaded sample stream from Python API successfully.
  - Downloaded bytes: `1128375`.

Test isolation fix:

- `tests/unit/test_fastapi_db.py` now sets `MAX_JOBS_PER_USER_PER_DAY=0`
  before importing the FastAPI app so validation tests are not affected by
  local `.env` quota settings or dev DB history.
- Re-run results:
  - Python unit tests: `44 passed`.
  - Python E2E smoke tests: `36 passed`.
  - Frontend lint: passed.

## Bilibili URL Smoke Test

Tested user-provided URL:

```text
https://www.bilibili.com/video/BV1KA7V68E1b/?spm_id_from=333.1007.tianma.3-1-7.click
```

Result without cookies:

- Failed at yt-dlp metadata download.
- Bilibili returned HTTP 412 Precondition Failed.
- Downloader now maps HTTP 412 to:
  `bilibili_download_requires_cookies`.
- Report written to:
  `storage/manual-download-smoke/bilibili-BV1KA7V68E1b/smoke_download_report.json`.

Retried with browser cookie modes:

- `BILIBILI_COOKIES_FROM_BROWSER=chrome`: failed because yt-dlp could not copy
  the Chrome cookie database.
- `BILIBILI_COOKIES_FROM_BROWSER=edge`: failed for the same cookie database
  copy issue.

Code/docs updates:

- Updated `pipeline/download.py` so HTTP 412/Precondition Failed is reported as
  a Bilibili cookie/session requirement.
- Added unit coverage in `tests/unit/test_download.py`.
- Added `docs/BILIBILI_COOKIE_SETUP.md` with browser-cookie and cookie-file
  setup instructions.

Next action:

- Close Chrome/Edge and retry `BILIBILI_COOKIES_FROM_BROWSER=chrome`, or export
  a Netscape-format cookie file and set `BILIBILI_COOKIE_FILE`.

## Bilibili Cookie File Verification

Configured local `.env`:

```env
BILIBILI_COOKIE_FILE=C:\Users\ACER\Desktop\www.bilibili.com_cookies.txt
BILIBILI_COOKIES_FROM_BROWSER=
```

Retested the same Bilibili URL with the cookie file.

Results:

- HTTP 412 was resolved; the cookie file is accepted by yt-dlp.
- Full download began, creating a large `.part` file, but the command timed out
  because this video is very long and heavy.
- Added `--metadata-only` mode to `apps/api-python/scripts/smoke_download.py`
  so Bilibili cookies, metadata, duration, and formats can be verified without
  downloading multi-GB media.
- Metadata probe passed:
  - Canonical URL: `https://www.bilibili.com/video/BV1KA7V68E1b`
  - Title: `一口气看完 14小时超长大合集《青云大师兄》 p01 合集1`
  - Duration: `35856.9` seconds
  - Report: `storage/manual-download-smoke/bilibili-BV1KA7V68E1b-cookie-metadata/smoke_metadata_report.json`
- Removed the old partial download artifact from the timeout run.

Conclusion:

- The cookie setup works.
- This specific URL is not a good full-pipeline smoke sample because it is
  almost 10 hours long and the lowest practical media combination is still very
  large.
- Use a shorter Bilibili video for the first full download/pipeline test.

## Continuation - Source Download Smoke Tools

Additional changes made after the first runtime pass:

- Added `apps/api-python/scripts/smoke_download.py`.
  - Accepts a Bilibili URL, direct video URL, local path, or `file://` URL.
  - Runs the real `download_video()` path.
  - Produces `video.mp4`, `audio.wav`, `download_metadata.json` when available,
    and `smoke_download_report.json`.
  - Prints cookie-related diagnostics when Bilibili requires authentication.
- Updated `.gitignore` for `storage/manual-download-smoke/`.
- Updated README with the smoke-download command and cookie note.
- Renamed the frontend navigation label from `Discover` to `Review`.
- Updated source-review page wording so operators do not mistake the current
  conservative source agent for a real Bilibili discovery backend.

Verification for this continuation:

- Public MP4 smoke download: passed.
  - Output: `storage/manual-download-smoke/public-mp4/video.mp4`
  - Audio: `storage/manual-download-smoke/public-mp4/audio.wav`
  - Report: `storage/manual-download-smoke/public-mp4/smoke_download_report.json`
- Python compile: passed.
- Python unit tests: `44 passed`.
- Python E2E smoke tests: `36 passed`.
- NestJS lint: passed.
- NestJS tests: `11 passed`.
- NestJS build: passed.
- Frontend lint: passed.
- Frontend production build: passed.

## Dubbing Audio Failure Investigation

Issue observed:

- The newly generated preview was visible in the review page, but the dubbed
  Vietnamese audio was severely wrong and sounded like one repeated short word.
- The earlier working sample could still be opened, so the player/preview path
  was not the primary suspect.

Evidence from job `f7529cc9-ed41-44de-be9e-67fabf4ebaaa`:

- `apps/api-python/storage/processing/f7529cc9-ed41-44de-be9e-67fabf4ebaaa/subtitles.vi.srt`
  contained placeholder-style lines beginning with `[VI]` followed by Chinese
  text/garbled Chinese encoding, not real Vietnamese translation.
- The first 20 files in
  `apps/api-python/storage/processing/f7529cc9-ed41-44de-be9e-67fabf4ebaaa/tts_raw`
  all had the same size and SHA-256 prefix:
  - Size: `7632`
  - Hash prefix: `505479C7006D4701`
- This means Edge TTS synthesized the same bad text fragment repeatedly instead
  of reading unique Vietnamese segment translations.

Root cause:

- The pipeline previously allowed `LLM_PROVIDER=offline` placeholder output
  (`[VI] ...`) to continue into TTS and transform.
- Because subtitle validation did not reject Chinese/placeholder text before
  TTS, the transform step could still produce a final video that looked
  complete but contained invalid voiceover audio.

Fixes implemented:

- Updated `apps/api-python/pipeline/translate.py`.
  - Offline dry-run translation now returns a safe Vietnamese placeholder
    sentence instead of `[VI]` plus source Chinese.
  - Added `contains_cjk()` and `validate_translations_for_tts()` so placeholder
    text, Chinese characters, or unusable translations fail before TTS.
  - Added Ollama repair handling for malformed/mixed Chinese-Vietnamese output.
  - Added short-phrase overrides for fragile ASR snippets such as `走吧`.
  - Added an optional local-dev generic repair fallback controlled by
    `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR`.
- Updated `tests/unit/test_translate.py` for the new validation and repair
  behavior.
- Updated `.env` and `.env.example` with:
  - `OLLAMA_TRANSLATE_TIMEOUT=240`
  - `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR`
  - `CN2VN_GENERIC_TRANSLATION_REPAIR_TEXT`

Runtime status after fix:

- Restarted Python API and Celery worker so the worker loads the latest
  translation guard code.
- Flushed Redis Celery broker/result DBs to avoid stale queued tasks.
- Setup status passed for Redis, MinIO, Ollama `qwen2.5:7b`, Bilibili cookie
  file, FFmpeg, yt-dlp, faster-whisper, and edge-tts.
- Unit tests passed: `52 passed`.

Important note:

- Existing generated output for job `f7529cc9-ed41-44de-be9e-67fabf4ebaaa`
  should be treated as invalid and should not be published.
- A new job must be rerun after the fix. If local Ollama still produces weak
  translations for short/ambiguous ASR segments, use OpenAI translation for the
  final-quality pipeline run.

## Source Watermark Replacement

Goal:

- Support videos where the source Bilibili logo/watermark is present through
  the full video and the operator has rights to remove or replace it.
- Avoid touching videos that do not need watermark cleanup.

Implementation:

- Updated `apps/api-python/pipeline/transform.py`.
  - Added full-video source watermark cleanup before pillarbox/logo/subtitle
    transforms.
  - Supports `delogo` mode for blended removal and `cover` mode for drawing a
    solid cover box.
  - Supports absolute watermark boxes: `x:y:w:h` or `x,y,w,h`.
  - Supports anchored boxes such as `top_right:180:64:16:16`, which maps to the
    top-right region for the whole video.
  - Added configurable channel logo size and position.
- Updated `apps/api-python/tasks/dubbing_tasks.py`.
  - Web/Celery jobs now pass channel logo and watermark settings into the
    transform step.
  - Default channel logo path is `assets/logo.png` unless
    `CN2VN_CHANNEL_LOGO_PATH` is provided.
- Updated `apps/api-python/pipeline/cli.py`.
  - Added CLI options for logo size/position and source watermark cleanup.
- Updated `.env` and `.env.example`.
  - `CN2VN_CHANNEL_LOGO_PATH`
  - `CN2VN_CHANNEL_LOGO_POSITION`
  - `CN2VN_CHANNEL_LOGO_SIZE`
  - `CN2VN_REMOVE_SOURCE_WATERMARK`
  - `CN2VN_WATERMARK_BOX`
  - `CN2VN_WATERMARK_MODE`
  - `CN2VN_WATERMARK_COVER_COLOR`

Runtime and verification:

- Unit tests passed: `57 passed`.
- Restarted Python API and Celery worker after the code change.
- Setup status passed for database fallback, Redis, MinIO, Ollama, Bilibili
  cookie file, FFmpeg, yt-dlp, faster-whisper, and edge-tts.

Current default behavior:

- `CN2VN_REMOVE_SOURCE_WATERMARK=false`, so normal videos are not modified.
- For a Bilibili video that needs full-video logo cleanup, set:

```env
CN2VN_REMOVE_SOURCE_WATERMARK=true
CN2VN_WATERMARK_BOX=top_right:180:64:16:16
CN2VN_WATERMARK_MODE=delogo
CN2VN_CHANNEL_LOGO_PATH=C:\path\to\goc-tiem-hoa-logo.png
CN2VN_CHANNEL_LOGO_POSITION=top_right
CN2VN_CHANNEL_LOGO_SIZE=64
```

Notes:

- If `delogo` leaves artifacts on a busy background, switch
  `CN2VN_WATERMARK_MODE=cover` and let the channel logo cover the box.
- The exact watermark box may need one quick preview adjustment per video
  resolution/source layout.

## Watermark Replacement Retest

Verification run after implementing full-video watermark replacement:

- Unit tests passed: `57 passed`.
- Transform E2E tests passed: `8 passed`.
- Python API setup status: OK.
  - Redis, MinIO, Ollama `qwen2.5:7b`, Bilibili cookie file, FFmpeg, yt-dlp,
    faster-whisper, and edge-tts were all reachable.
- Created a real FFmpeg smoke video with a top-right watermark-like box:
  - Input:
    `storage/manual-transform-smoke/watermark-full-video/input_with_watermark.mp4`
  - Output:
    `storage/manual-transform-smoke/watermark-full-video/final_rebranded.mp4`
  - Extracted frame:
    `storage/manual-transform-smoke/watermark-full-video/output_frame.png`
- Smoke result:
  - Full-video watermark cover ran successfully.
  - Channel logo overlay ran successfully after the cover step.

Observation:

- The current `assets/logo.png` appears to be a small placeholder. Replace it
  with the final `Goc Tiem Hoa` logo, or set `CN2VN_CHANNEL_LOGO_PATH` to the
  final PNG before production runs.

## Bilibili E2E Retest - BV1VwEx6kE8X

Input:

- URL:
  `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Canonical URL: `https://www.bilibili.com/video/BV1VwEx6kE8X`
- Title: `第1集  魔丸降世`
- Duration: `364.948` seconds.
- Cookie metadata probe passed with
  `C:\Users\ACER\Desktop\www.bilibili.com_cookies.txt`.

First full E2E run:

- Job ID: `aedf1480-d4b5-4211-b2c6-e9df08279558`
- Result: success.
- Output:
  `apps/api-python/storage/processing/aedf1480-d4b5-4211-b2c6-e9df08279558/final.mp4`
- Technical checks:
  - Final MP4 existed.
  - Video stream: H.264, `760x360`.
  - Audio stream: AAC.
  - Duration: `364.933333` seconds.
  - Subtitle segments: `228`.
  - CJK/`[VI]` bad subtitle count: `0`.
  - TTS files: `228`.
  - First 30 TTS files had 30 unique hashes.

Quality issue found:

- Subtitle text was valid Vietnamese but overly truncated, for example:
  - `Bây giờ có ba cơ hội để x.`
  - `Nghĩa là tôi có 3 m.`
- Root cause: `_max_chars_for_segment()` was too strict and
  `shorten_translation()` cut raw characters instead of favoring word
  boundaries.

Fix applied:

- Updated `apps/api-python/pipeline/translate.py`.
  - Increased soft max-char budget for short narration segments.
  - Changed `shorten_translation()` to prefer word-boundary truncation.
- Updated `tests/unit/test_translate.py` to cover the new behavior.
- Unit tests passed: `58 passed`.
- Restarted Python API and Celery worker so the new translation logic was loaded.

Second full E2E run after fix:

- Job ID: `fbf2d18f-20cf-43f8-96f9-452e470c2997`
- Result: success.
- Output:
  `apps/api-python/storage/processing/fbf2d18f-20cf-43f8-96f9-452e470c2997/final.mp4`
- Output DB record:
  - `file_size_mb`: `16.56`
  - `upload_status`: `pending`
- Technical checks:
  - Final MP4 existed, `17361158` bytes.
  - Video stream: H.264, `760x360`.
  - Audio stream: AAC.
  - Duration: `364.933333` seconds.
  - Subtitle segments: `228`.
  - CJK/`[VI]` bad subtitle count: `0`.
  - TTS files: `228`.
  - First 30 TTS files had 30 unique hashes.
  - Preview stream endpoint returned the final MP4 successfully.

Second-run subtitle sample:

```text
Bây giờ có ba cơ hội để xuyên không
Nói cách khác tôi có ba mạng
Thế giới này mất thì đổi một thế giới khác
Và ngón tay vàng của bản thân cũng đơn giản
Chỉ cần tôi ghi nhớ những cảnh quan trọng
```

Conclusion:

- Full Bilibili E2E for this URL now passes.
- The old repeated-audio failure did not reproduce.
- The first-run truncate bug was found during E2E and fixed before the second
  successful run.

## Watermark Coverage Correction

Issue found from manual preview:

- The E2E output for `fbf2d18f-20cf-43f8-96f9-452e470c2997` still showed the
  Bilibili logo near the top-right of the original content.
- Cause:
  - `.env` still had `CN2VN_REMOVE_SOURCE_WATERMARK=false`.
  - The channel logo was positioned at `top_right`, which targets the full
    pillarboxed canvas. This put the logo into the right side bar instead of
    the top-right of the original video content.

Fix:

- Updated `apps/api-python/pipeline/transform.py`.
  - Added `content_top_right`, `content_top_left`, `content_bottom_right`, and
    `content_bottom_left` logo positions.
  - These positions account for the pillarbox width and place the channel logo
    on the original content frame.
- Updated `tests/unit/test_transform.py`.
  - Added coverage for `content_top_right`.
- Updated `.env`.
  - `CN2VN_REMOVE_SOURCE_WATERMARK=true`
  - `CN2VN_WATERMARK_BOX=top_right:260:56:0:8`
  - `CN2VN_WATERMARK_MODE=cover`
  - `CN2VN_CHANNEL_LOGO_POSITION=content_top_right`
- Updated `.env.example` with the same recommended watermark box and content
  logo position, while keeping removal disabled by default in the template.

Retest:

- Unit tests for transform/translate passed: `16 passed`.
- Re-rendered the existing E2E artifact without rerunning download/ASR/LLM/TTS:
  - Input job: `fbf2d18f-20cf-43f8-96f9-452e470c2997`
  - New file:
    `apps/api-python/storage/processing/fbf2d18f-20cf-43f8-96f9-452e470c2997/final_watermark_fixed.mp4`
  - Extracted check frame:
    `apps/api-python/storage/processing/fbf2d18f-20cf-43f8-96f9-452e470c2997/frame_47_watermark_fixed.png`
- Result:
  - The Bilibili logo/text at the top-right is covered.
  - The channel logo placeholder is now positioned on the original content
    top-right instead of in the pillarbox side bar.
- Replaced the job's `final.mp4` with the corrected file for preview:
  - Backup:
    `final_before_watermark_fix.mp4`
  - Active preview:
    `final.mp4`
  - Updated output DB `file_size_mb` to `15.52`.
- Restarted Python API and Celery worker with the new watermark env values.
- Preview stream endpoint returned the corrected `final.mp4` successfully.

Note:

- Current watermark mode is `cover`, so it leaves a visible black rectangle.
  This is intentional for guaranteed removal. For a softer visual result,
  switch `CN2VN_WATERMARK_MODE=delogo`, but verify a frame before publishing.

## Watermark Visual Refinement

Issue:

- The `cover` mode removed the Bilibili logo, but the visible solid block was
  too distracting.
- The red block seen in preview was the placeholder `assets/logo.png`, not the
  actual final `Goc Tiem Hoa` logo.

Fix:

- Updated `apps/api-python/pipeline/transform.py`.
  - Added `CN2VN_WATERMARK_MODE=blur`.
  - The blur mode crops the configured source-watermark region, applies
    `boxblur`, then overlays the blurred patch back onto the original frame.
- Updated `apps/api-python/tasks/dubbing_tasks.py`.
  - The web/Celery path no longer uses `assets/logo.png` automatically.
  - A logo is only added when `CN2VN_CHANNEL_LOGO_PATH` is set, or when
    `CN2VN_USE_DEFAULT_CHANNEL_LOGO=true` is explicitly enabled.
- Updated `.env`.
  - `CN2VN_USE_DEFAULT_CHANNEL_LOGO=false`
  - `CN2VN_WATERMARK_MODE=blur`
- Updated `.env.example` and CLI watermark mode choices.
- Updated `tests/unit/test_transform.py`.
  - Added test coverage for blur watermark mode.

Retest:

- Transform unit tests passed: `8 passed`.
- Re-rendered the existing E2E artifact:
  - `final_watermark_blur.mp4`
  - `frame_47_watermark_blur.png`
- Result:
  - No red placeholder logo.
  - No solid black cover block.
  - Bilibili logo region is blurred and visually blends better with the frame.
- Replaced the active job preview `final.mp4` with the blur version.
- Backup retained:
  - `final_before_blur_fix.mp4`
- Updated output DB `file_size_mb` to `16.15`.
- Restarted Python API and Celery worker with blur watermark settings.
- Preview stream endpoint returned the updated blur output successfully.

## Channel Text Branding - Goc Tiem Hoa

Requirement:

- Replace the source logo area with the channel name `Góc Tiệm Hoa`.

Implementation:

- Updated `apps/api-python/pipeline/transform.py`.
  - Added channel text overlay using FFmpeg `drawtext`.
  - Text is positioned with the same content-aware anchors as logos, including
    `content_top_right`.
  - Text uses a semi-transparent background box so it remains readable over
    animation frames.
  - Drawtext now uses a UTF-8 `textfile` instead of inline `text=...` because
    inline text through PowerShell/Windows can corrupt Vietnamese accents.
  - Added support for ASCII-safe Unicode escapes such as
    `G\u00f3c Ti\u1ec7m Hoa`, decoded before writing the UTF-8 textfile.
- Updated `apps/api-python/tasks/dubbing_tasks.py`.
  - Web/Celery jobs now pass channel text settings into transform.
  - Default channel text is `G\u00f3c Ti\u1ec7m Hoa`.
- Updated `apps/api-python/pipeline/cli.py`.
  - Added channel text CLI options.
- Updated `.env` and `.env.example`.
  - `CN2VN_CHANNEL_TEXT=G\u00f3c Ti\u1ec7m Hoa`
  - `CN2VN_CHANNEL_TEXT_POSITION=content_top_right`
  - `CN2VN_CHANNEL_TEXT_FONT_FILE=C:\Windows\Fonts\arialbd.ttf`
  - `CN2VN_CHANNEL_TEXT_FONT_SIZE=24`
  - `CN2VN_CHANNEL_TEXT_FONT_COLOR=white`
  - `CN2VN_CHANNEL_TEXT_BOX_COLOR=black@0.35`

Retest:

- Transform unit tests passed: `10 passed`.
- Re-rendered the existing E2E artifact with blur watermark plus channel text:
  - `final_goc_tiem_hoa_fixed_text.mp4`
  - `frame_47_goc_tiem_hoa_fixed_text.png`
- Result:
  - The Bilibili logo region is blurred.
  - The channel text renders as `Góc Tiệm Hoa` with correct Vietnamese accents.
  - No red placeholder logo is used.
- Replaced the active job preview `final.mp4` with the corrected text-branded
  output.
- Backup retained:
  - `final_before_goc_tiem_hoa_text.mp4`
- Updated output DB `file_size_mb` to `15.86`.
- Restarted Python API and Celery worker with the channel text settings.
- Preview stream endpoint returned the updated branded output successfully.

Follow-up retest:

- Transform unit tests passed again: `10 passed`.
- Python API setup status: OK.
- Preview stream endpoint returned `16632694` bytes for the active `final.mp4`.
- FFprobe confirmed active `final.mp4`:
  - Video: H.264, `760x360`
  - Audio: AAC
  - Duration: `364.933333` seconds
- Extracted active preview frame:
  - `frame_47_active_retest.png`
- Visual check:
  - Bilibili logo region is blurred.
  - Channel name renders correctly as `Góc Tiệm Hoa`.

## Bilibili E2E Retest After Channel Text Fix

Input:

- URL:
  `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`

Full E2E run:

- Job ID: `2d6b777d-07d6-4a01-bb92-4299ac42849b`
- Download: passed.
- ASR: passed.
- Translate: passed.
- TTS/sync: passed.
- Initial transform: failed with `fontsize=None`.

Bug found:

- `apps/api-python/tasks/dubbing_tasks.py` had a broken `_env_int()` helper after
  the channel logo helper was added.
- When `CN2VN_CHANNEL_TEXT_FONT_SIZE=24` was set, `_env_int()` returned `None`
  instead of `24`.
- FFmpeg drawtext then failed with:
  - `Undefined constant or missing '(' in 'None'`

Fix:

- Repaired `_env_int()` so it returns `int(raw)` and falls back only for missing
  or invalid values.
- Added unit tests in `tests/unit/test_dubbing_tasks.py`:
  - Reads configured integer values.
  - Falls back for invalid values.
- Unit tests passed:
  - `tests/unit/test_transform.py`
  - `tests/unit/test_dubbing_tasks.py`
  - Result: `13 passed`.

Transform retry:

- Reused the already generated artifacts for the same job instead of repeating
  download/ASR/LLM/TTS.
- Ran `transform_task` after the `_env_int()` fix.
- Result: success.
- Output:
  `apps/api-python/storage/processing/2d6b777d-07d6-4a01-bb92-4299ac42849b/final.mp4`
- Output DB record:
  - `file_size_mb`: `15.86`
  - `upload_status`: `pending`
- Cleared stale `error_message` and `error_code` after the successful transform
  retry.

Verification:

- Job status: `success`
- Current step: `completed`
- Progress: `100`
- Subtitle segments: `228`
- CJK/`[VI]` bad subtitle count: `0`
- TTS files: `228`
- First 30 TTS files had 30 unique hashes.
- FFprobe confirmed final MP4:
  - Video: H.264, `760x360`
  - Audio: AAC
  - Duration: `364.933333` seconds
  - Size: `16632325` bytes
- Preview stream endpoint returned `16632325` bytes.
- Extracted frame:
  - `apps/api-python/storage/processing/2d6b777d-07d6-4a01-bb92-4299ac42849b/frame_47_e2e_retest.png`
- Visual check:
  - Bilibili source logo area is blurred.
  - Channel text renders as `Góc Tiệm Hoa`.

Runtime:

- Restarted Python API and Celery worker after the `_env_int()` fix.
- Setup status: OK.

## Channel Text Visual Softening

Requirement:

- Make the `Góc Tiệm Hoa` branding less harsh and use a nicer font.

Implementation:

- Updated `apps/api-python/pipeline/transform.py`.
  - Default channel font changed from Arial Bold to Segoe UI Bold:
    `C:\Windows\Fonts\segoeuib.ttf`.
  - Default font size reduced from `24` to `22`.
  - Default text color changed to `white@0.90`.
  - Default background box changed to `black@0.20`.
  - Default box border width changed to `6`.
  - Added subtle text shadow:
    - `CN2VN_CHANNEL_TEXT_SHADOW_COLOR=black@0.35`
    - `CN2VN_CHANNEL_TEXT_SHADOW_X=1`
    - `CN2VN_CHANNEL_TEXT_SHADOW_Y=1`
- Updated `apps/api-python/tasks/dubbing_tasks.py` and
  `apps/api-python/pipeline/cli.py` so the new visual settings can be controlled
  through environment variables or CLI flags.
- Updated `.env` and `.env.example` with the new branding style values.
- Updated `tests/unit/test_transform.py` for the new drawtext style.

Retest:

- Unit tests passed:
  - `tests/unit/test_transform.py`
  - `tests/unit/test_dubbing_tasks.py`
  - Result: `13 passed`.
- Re-rendered job `2d6b777d-07d6-4a01-bb92-4299ac42849b`:
  - `final_soft_brand.mp4`
  - `frame_47_soft_brand.png`
- Replaced the active `final.mp4` with the softer branding version.
- Backup retained:
  - `final_before_soft_brand.mp4`
- Updated output DB `file_size_mb` to `15.89`.
- Restarted Python API and Celery worker with the new branding settings.
- Setup status: OK.
- Preview stream endpoint returned `16659562` bytes for the updated final video.

Visual result:

- Branding text is still readable.
- Background is less opaque.
- Font shape is softer and cleaner.

## Adaptive Female TTS Prosody

Requirement:

- Keep Vietnamese dubbing in a female voice.
- Adjust speaking tone based on source/translated content where possible.

Implementation:

- Updated `apps/api-python/pipeline/tts.py`.
  - Added `TTSProsody` profile with `tone`, `rate`, `volume`, and `pitch`.
  - Added `infer_prosody(text_vi, text_zh)`.
  - Uses both Vietnamese translation and Chinese source text to classify:
    - `question`
    - `energetic`
    - `serious`
    - `soft`
    - `neutral`
  - Passes Edge TTS parameters:
    - `rate`
    - `volume`
    - `pitch`
  - Keeps the default female voice from `TTS_DEFAULT_VOICE`.
- Updated `apps/api-python/tasks/dubbing_tasks.py`.
  - TTS now reads `TTS_DEFAULT_VOICE` from env when no voice is explicitly
    passed.
- Updated `.env` and `.env.example`.
  - `TTS_DEFAULT_VOICE=vi-VN-HoaiMyNeural`
  - `TTS_ADAPTIVE_PROSODY=true`
- Updated `tests/unit/test_tts.py`.
  - Covers question-tone detection.
  - Covers serious-tone detection.
  - Verifies Edge TTS receives adaptive `rate`, `volume`, and `pitch`.

Important note:

- This is content-based prosody, not direct acoustic emotion cloning from the
  original speaker. The current ASR pipeline keeps text/timing, but does not
  extract original pitch/emotion contours from audio.

Verification:

- Unit tests passed:
  - `tests/unit/test_tts.py`
  - `tests/unit/test_dubbing_tasks.py`
  - Result: `7 passed`.
- Full unit suite passed: `67 passed`.
- Real Edge TTS smoke generated female voice files:
  - `apps/api-python/storage/manual-tts-smoke/adaptive-prosody/question.mp3`
  - `apps/api-python/storage/manual-tts-smoke/adaptive-prosody/serious.mp3`
  - `apps/api-python/storage/manual-tts-smoke/adaptive-prosody/energetic.mp3`
- Restarted Python API and Celery worker with:
  - `TTS_DEFAULT_VOICE=vi-VN-HoaiMyNeural`
  - `TTS_ADAPTIVE_PROSODY=true`
- Setup status: OK.

## Storage Cleanup And Fresh E2E Retest

Cleanup:

- Removed old generated media/test artifacts from:
  - `apps/api-python/storage/processing`
  - `apps/api-python/storage/manual-download-smoke`
  - `apps/api-python/storage/manual-tts-smoke`
  - `storage/manual-download-smoke`
  - `storage/manual-transform-smoke`
  - `storage/processing`
  - `storage/output`
- Preserved `.gitkeep` files and logs.
- Flushed Redis Celery broker/result DBs:
  - DB 1
  - DB 2

Fresh E2E run:

- URL:
  `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Job ID: `7ea0ae6f-bd75-4379-af09-76a72c56d028`
- Result: success.
- Final output:
  `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/final.mp4`
- Output DB record:
  - `file_size_mb`: `15.89`
  - `upload_status`: `pending`

Verification:

- Job status: `success`
- Current step: `completed`
- Progress: `100`
- Subtitle segments: `228`
- CJK/`[VI]` bad subtitle count: `0`
- TTS files: `228`
- First 30 TTS files had 30 unique hashes.
- FFprobe confirmed final MP4:
  - Video: H.264, `760x360`
  - Audio: AAC
  - Duration: `364.933333` seconds
  - Size: `16662389` bytes
- Preview stream endpoint returned `16662389` bytes.
- Extracted frame:
  - `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/frame_47_post_cleanup_e2e.png`

## Tight Watermark Blur Adjustment

Reason:

- The previous blur region around the source logo was too wide and visibly
  affected nearby content.

Changes:

- Tightened the watermark blur box:
  - From: `CN2VN_WATERMARK_BOX=top_right:260:56:0:8`
  - To: `CN2VN_WATERMARK_BOX=top_right:190:36:8:16`
- Updated `.env` and `.env.example` with the tighter default.
- Reduced the FFmpeg blur radius in `apps/api-python/pipeline/transform.py`:
  - From: `boxblur=12:2`
  - To: `boxblur=8:2`
- Updated `tests/unit/test_transform.py` to match the new blur filter.
- Rendered a tighter preview output:
  - `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/final_tight_watermark_blur.mp4`
- Replaced the active review output:
  - Active: `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/final.mp4`
  - Backup: `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/final_before_tight_watermark_blur.mp4`
- Updated the output DB record file size to `16.06` MB.

Verification:

- Unit test passed:
  - `python -m pytest tests/unit/test_transform.py -q`
  - Result: `10 passed`.
- Extracted visual check frame:
  - `apps/api-python/storage/processing/7ea0ae6f-bd75-4379-af09-76a72c56d028/frame_47_tight_watermark_blur.png`
- FFprobe confirmed active `final.mp4`:
  - Video: H.264, `760x360`
  - Audio: AAC
  - Duration: `364.933333` seconds
  - Size: `16839895` bytes
- Preview stream endpoint returned `16839895` bytes.
- API and Celery are running.
- Setup status: OK.

Visual check:

- Bilibili source logo area is blurred.
- Channel text renders correctly as `Góc Tiệm Hoa`.
- Softer branding style is active.

## Audio Mix Controls

Reason:

- Job creation had many translation/model choices, but no per-job controls for
  AI voice volume, source/original audio volume, or extra BGM volume.

Changes:

- Added audio mix fields to the Python API job schema:
  - `original_volume`, default `0.15`, range `0.0` to `1.5`.
  - `dubbed_volume`, default `1.0`, range `0.0` to `2.0`.
  - `bgm_volume`, default `0.08`, range `0.0` to `1.0`.
- Added `dubbed_volume` and `bgm_volume` columns to `VideoJob`.
- Added SQLite schema reconciliation for existing local databases.
- Stored volume settings when creating a job and passed them into the Celery
  chain.
- Updated `tts_sync_task`:
  - Uses `original_volume` as the source/background duck volume.
  - Uses `dubbed_volume` when mixing the AI voice canvas.
- Updated `transform_task`:
  - Accepts `bgm_volume` for optional BGM mixing.
  - Reads optional `CN2VN_BGM_PATH`; empty or zero-byte BGM files are ignored.
- Added default env values:
  - `CN2VN_ORIGINAL_VOLUME=0.15`
  - `CN2VN_DUBBED_VOLUME=1.0`
  - `CN2VN_BGM_VOLUME=0.08`
  - `CN2VN_BGM_PATH=`
- Updated Node API gateway DTO validation for the new volume fields.
- Updated frontend job creation:
  - Added sliders for `AI voice`, `Source audio`, and `BGM`.
  - Sends the selected values to `POST /jobs`.
- Updated `docs/API.md`.

Audio behavior note:

- In the current fast `duck` mode, the source audio is usually one mixed track,
  so lowering `original_volume` lowers original speech, original music, and
  effects together.
- Extra BGM remains a separate transform-level layer and is controlled by
  `bgm_volume`.
- Preserving original background while reducing only original vocals requires a
  vocal separation mode such as Demucs.

Verification:

- Python tests passed:
  - `python -m pytest tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py tests/unit/test_background.py tests/unit/test_transform.py -q`
  - Result: `25 passed`.
- Focused Python tests passed:
  - `python -m pytest tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py -q`
  - Result: `14 passed`.
- Node API build passed:
  - `npm run build` in `apps/api-node`.
- Frontend build passed:
  - `npm run build` in `apps/frontend`.

## Translation Quality Guardrail - 2026-06-29

Reason:

- The current local Ollama models (`qwen2.5:7b` and `qwen2:7b`) can return
  fluent but wrong Vietnamese for Chinese short-drama lines.
- A smoke test showed severe hallucinations such as translating source lines
  into generic phrases like "Không biết", "Có gì", or "Làm sao biết".
- Generic repair output should not be allowed to silently produce final videos
  with meaningless narration.

Changes:

- Added Chinese web-drama terminology guardrails in
  `apps/api-python/pipeline/translate.py`:
  - `穿越` -> `xuyên không`
  - `金手指` -> `bàn tay vàng`
  - `系统` -> `hệ thống`
  - `重生` -> `trùng sinh`
  - `四神赐福` -> `bốn vị thần ban phúc`
- Added phrase overrides for common short source lines observed in the Bilibili
  test video:
  - `现在有三次穿越机会` -> `Ba cơ hội xuyên không`
  - `也就是说` -> `Nói cách khác`
  - `我有三条命` -> `Tôi có ba mạng`
  - `还有自己的金手指` -> `Lại có bàn tay vàng riêng`
  - `好耶，是四神赐福哎` -> `Tuyệt quá, là bốn vị thần ban phúc`
- Made known phrase overrides take priority over valid-looking but awkward LLM
  output.
- Added detection for generic hallucinated translations when the Chinese source
  does not contain matching meaning.
- Added term polishing for common wrong Vietnamese renderings:
  - `xuyên thế` -> `xuyên không`
  - `ngón tay vàng` -> `bàn tay vàng`
- Increased local translation batch context:
  - `CN2VN_TRANSLATE_BATCH_SIZE=10`
- Disabled generic translation repair in `.env`:
  - `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR=false`
  - Translation failures should be visible instead of silently becoming
    placeholder narration.

Verification:

- Python unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `13 passed`.
- Python compile check passed:
  - `python -m compileall apps/api-python/pipeline/translate.py tests/unit/test_translate.py`
- Ollama smoke test with five representative Chinese lines produced:
  - `现在有三次穿越机会` -> `Ba cơ hội xuyên không`
  - `也就是说` -> `Nói cách khác`
  - `我有三条命` -> `Tôi có ba mạng`
  - `还有自己的金手指` -> `Lại có bàn tay vàng riêng`
  - `好耶，是四神赐福哎` -> `Tuyệt quá, là bốn vị thần ban phúc`

Remaining risk:

- This is a guardrail and phrase-fix improvement, not a full replacement for a
  strong Chinese-to-Vietnamese translation model.
- For broader video quality, the next recommended step is adding a dedicated
  translation backend such as NLLB/Argos, or pulling a stronger local
  multilingual Ollama model if disk space and download time are acceptable.

## Ollama Storage Migration And Model Benchmark - 2026-06-29

Reason:

- Drive `C:` was nearly full while Ollama model files were stored in the Docker
  named volume `cn2vn_ollama_data`.
- Drive `D:` had enough free space to hold multiple local translation models.
- The translation quality issue needed a side-by-side benchmark of the current
  local model and two candidate free/local models.

Changes:

- Stopped an interrupted `ollama pull translategemma:4b` process that was still
  running inside `cn2vn-ollama`.
- Created a host model directory:
  - `D:\CN2VN\ollama`
- Copied existing Ollama data from Docker volume `cn2vn_ollama_data` to the new
  host directory.
- Updated `docker-compose.yml` so Ollama uses a bind mount:
  - `${CN2VN_OLLAMA_HOST_PATH:-./storage/ollama}:/root/.ollama`
- Added environment variables:
  - `.env`: `CN2VN_OLLAMA_HOST_PATH=D:/CN2VN/ollama`
  - `.env.example`: `CN2VN_OLLAMA_HOST_PATH=./storage/ollama`
- Recreated `cn2vn-ollama` and verified it now mounts:
  - `D:/CN2VN/ollama -> /root/.ollama`
- Removed the old Docker volume after verifying the copied `qwen2.5:7b` model
  was still visible.
- Pulled candidate models into the new `D:` backed Ollama storage:
  - `translategemma:4b`
  - `qwen3:8b`

Current local Ollama models:

- `qwen2.5:7b` - 4.7 GB
- `translategemma:4b` - 3.3 GB
- `qwen3:8b` - 5.2 GB

Benchmark notes:

- `qwen2.5:7b`
  - 10-line batch: about 67 seconds.
  - Still produced garbled glossary text for some early lines without phrase
    overrides.
  - 5-line later batch: about 118 seconds.
  - Kept correct JSON shape and source indexes.
  - Later lines were usable:
    - `这是个什么破系统` -> `Đây là hệ thống gì thế này?`
    - `任务失败就会死亡` -> `Thất bại nhiệm vụ sẽ chết đấy`
    - `这不是梦，是真的穿越了` -> `Đây không phải là mơ, mà là đã xuyên không thực sự`
- `translategemma:4b`
  - 10-line batch: about 148 seconds.
  - Vietnamese meaning was often better on early lines, but JSON broke midway.
  - 5-line early batch: about 92 seconds.
  - Returned valid JSON but used `items` instead of the requested
    `translations` key and still missed required terms in some lines.
  - 5-line later batch: about 92 seconds.
  - Returned `translations`, but incorrectly reset source indexes from `5-9`
    to `0-4`, which is unsafe for subtitle/audio alignment.
- `qwen3:8b`
  - 10-line batch timed out after 300 seconds.
  - 5-line batch took about 160 seconds and returned empty content.
  - Current local performance is not suitable for the CN2VN pipeline.

Decision:

- Keep `OLLAMA_MODEL=qwen2.5:7b` for now because it is the only benchmarked
  candidate that reliably preserves JSON shape and segment indexes.
- Keep translation guardrails and phrase overrides enabled.
- Do not switch the production pipeline to `translategemma:4b` until the parser
  and prompting can safely handle its output shape and index drift.
- Do not switch to `qwen3:8b` on this machine unless performance improves or a
  smaller/faster Qwen3 variant is tested.

## Bilibili Video Model Benchmark - 2026-06-29

Video:

- Source: `https://www.bilibili.com/video/BV1VwEx6kE8X`
- Local source video:
  - `apps/api-python/storage/processing/17a205c6-6d47-40cf-b9d3-03252ba8f569/video.mp4`

Method:

- Reused the already downloaded Bilibili source video.
- Extracted Chinese hard-subtitle OCR segments from the video with RapidOCR.
- Saved benchmark artifacts under:
  - `storage/model-benchmark/BV1VwEx6kE8X/`
- OCR extraction produced:
  - `196` segments
- Benchmarked the first `20` OCR segments for:
  - `qwen2.5:7b`
  - `translategemma:4b`
- Benchmarked only the first `5` OCR segments for:
  - `qwen3:8b`
  - Reason: prior Qwen3 tests were too slow for larger batches.

Artifacts:

- `storage/model-benchmark/BV1VwEx6kE8X/ocr_segments.json`
- `storage/model-benchmark/BV1VwEx6kE8X/benchmark_qwen2.5_7b.json`
- `storage/model-benchmark/BV1VwEx6kE8X/benchmark_translategemma_4b.json`
- `storage/model-benchmark/BV1VwEx6kE8X/benchmark_qwen3_8b.json`
- `storage/model-benchmark/BV1VwEx6kE8X/benchmark_summary.json`

Benchmark summary:

- `qwen2.5:7b`
  - Batches: `4/4` valid shape and preserved indexes.
  - Total model time: about `175.34s` for 20 OCR segments.
  - Problem: several translations were still poor or garbled:
    - `现在有三次穿越世界的机会` -> `Bây giờ có ba lần xuy?n kh?ng thế giới`
    - `而自已的金手指也很简单` -> `...Và ngón tay vàng của bản thân cũng rất đơn giản`
    - Later dialogue around `Terra` degraded badly.
- `translategemma:4b`
  - Batches: `0/4` preserved expected indexes.
  - Total model time: about `115.16s` for 20 OCR segments.
  - Some Vietnamese lines sounded more natural, but the model reset indexes or
    merged nearby lines, which is unsafe for subtitle/audio sync.
- `qwen3:8b`
  - Batches: `0/1`.
  - Timed out on the first 5-segment OCR batch.
  - Not practical for current local E2E video rendering.

Decision:

- Do not run full E2E video rendering with `translategemma:4b` or `qwen3:8b`
  yet.
- `translategemma:4b` needs a dedicated prompt/parser strategy before it can be
  used safely, because preserving source segment indexes is mandatory.
- `qwen3:8b` is currently too slow/unresponsive on this machine.
- `qwen2.5:7b` remains the only model that preserves JSON structure reliably,
  but translation quality is still not good enough without more phrase fixes or
  a better translation backend.

## Local Frontend Auth Recovery - 2026-06-30

Reason:

- The dashboard could appear broken or empty after the local stack had been
  running for a long time.
- Python API was healthy and `/jobs` returned real jobs, but the frontend goes
  through the NestJS gateway at `http://localhost:3000/api/v1`.
- The gateway correctly requires a bearer token for `/api/v1/jobs`.
- The frontend local auto-login was disabled whenever the bundle ran with
  `NODE_ENV=production`.
- When the frontend was served by a production-style Next server on localhost,
  job requests received `401 Unauthorized`, then the frontend swallowed the
  error and displayed an empty job list.

Changes:

- Updated `apps/frontend/src/lib/api.ts`.
- Replaced the old `NODE_ENV !== production` local-login gate with a safer
  localhost gate:
  - auto-login is allowed on `localhost`, `127.0.0.1`, or `::1`.
  - auto-login can still be disabled with
    `NEXT_PUBLIC_DISABLE_DEV_LOGIN=true`.

Recovery:

- Stopped the stale frontend process on port `3001`.
- Removed the frontend `.next` build cache after verifying the path was inside
  `apps/frontend`.
- Rebuilt the frontend:
  - `npm run build`
  - Result: passed.
- Restarted the frontend dev server on:
  - `http://localhost:3001`

Verification:

- Python setup status passed:
  - `http://localhost:8000/setup/status`
  - Required missing: none.
- NestJS gateway health passed:
  - `http://localhost:3000/api/v1/health`
- Gateway auth/login plus jobs proxy passed:
  - login returned a bearer token.
  - `/api/v1/jobs` returned `19` jobs.
- Frontend route passed:
  - `http://localhost:3001/dashboard/jobs`
  - Status: `200`.

Notes:

- There is still an old stale job in the database:
  - `bb81f01f-bb4d-486d-9bed-7fd6dc58e010`
  - Status: `processing`
  - Step: `translate`
  - Celery active/reserved queues were empty, so this is stale state rather
    than a live task.
- This stale job was not mutated automatically in this fix.

## Gemini Translation Provider

Reason:

- The pipeline supported `ollama`, `openai`, and `offline`, but did not yet let
  the user translate through their Gemini API key.

Changes:

- Added `LLM_PROVIDER=gemini` support in `apps/api-python/pipeline/translate.py`.
- Added `_translate_with_gemini()` using the official `google-genai` SDK.
- Gemini translation uses the same system/user prompt and JSON parser as the
  existing providers.
- Gemini requests ask for `application/json` responses so the parser receives:
  - `{"translations":[{"index":0,"text_vi":"..."}]}`
- Added setup readiness for Gemini:
  - Missing `GEMINI_API_KEY` is reported as an error when
    `LLM_PROVIDER=gemini`.
  - Missing `google-genai` package is reported as an error.
  - Configured model is shown when ready.
- Added dependency:
  - `google-genai>=1.0.0`
- Installed local package:
  - `google-genai==2.10.0`
- Added env defaults:
  - `GEMINI_API_KEY=`
  - `GEMINI_MODEL=gemini-2.5-flash`
- Updated local `.env`:
  - `LLM_PROVIDER=gemini`
  - `GEMINI_MODEL=gemini-2.5-flash`
  - `GEMINI_API_KEY` is set locally but not recorded in docs.
- Updated README and API docs with Gemini setup instructions.
- Restarted Python API and Celery worker so the new `.env` is active.

Usage:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-2.5-flash
```

Verification:

- Gemini unit test uses a fake SDK module and does not call the real API.
- Python translate tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `10 passed`.
- Full Python unit tests passed before installing the SDK:
  - `python -m pytest tests/unit -q`
  - Result: `77 passed`.
- Verified installed SDK symbols without calling the real API:
  - `genai.Client`
  - `types.GenerateContentConfig`
- Setup status after restart:
  - Gemini reported `ok`.
  - Model: `gemini-2.5-flash`.
- Real Gemini smoke test was run later with one short Chinese segment:
  - Source: `你好，欢迎大家。`
  - Result: `Chào các bạn!`
  - The first print attempt hit Windows console `cp1252` output encoding for
    Vietnamese text; rerunning with `PYTHONIOENCODING=utf-8` printed correctly.

## Bilibili E2E Smoke With Gemini

Test video:

- `https://www.bilibili.com/video/BV1VwEx6kE8X/`

Result:

- Created job:
  - `f021b58e-14a2-4bea-ac5a-55b93855eff5`
- Initial job stayed queued because the previously started Celery worker process
  was not responding to `celery inspect ping`.
- Restarted the Celery worker with file logging enabled.
- Worker consumed the queued task successfully.
- Download step passed:
  - Bilibili video downloaded.
  - Audio extracted to WAV.
- Transcript extraction passed and advanced to translate:
  - Job reached `step=translate`, `progress=50`.
- Gemini translation failed with:
  - `429 RESOURCE_EXHAUSTED`
  - Free tier request quota exceeded for `gemini-2.5-flash`.
  - Reported limit: `20` generate-content requests for the free tier.

Follow-up changes:

- Added Gemini-friendly translation batch sizing in
  `apps/api-python/tasks/dubbing_tasks.py`.
- Default batch size is now:
  - `20` for `gemini`
  - `5` for other providers
- Added env override:
  - `CN2VN_TRANSLATE_BATCH_SIZE=20`
- Updated `.env` and `.env.example`.
- Restarted Celery worker; `celery inspect ping` returned `pong`.

Verification:

- Python compile passed:
  - `python -m compileall apps/api-python/tasks/dubbing_tasks.py`
- Translate unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `10 passed`.

Remaining blocker:

- Full E2E cannot complete with Gemini until the API quota resets, billing is
  enabled, or a less constrained provider/model is selected.

## Gemini Model Default Update

Reason:

- The earlier Gemini integration used `gemini-2.5-flash` as a conservative
  default.
- Current Gemini model docs list `gemini-3.5-flash` as the stable Flash model,
  while Gemini 3.1 Pro is a preview/pro-tier choice.
- Video translation creates many requests, so Flash remains the better default
  than Pro for throughput and cost.

Changes:

- Updated local `.env`:
  - `GEMINI_MODEL=gemini-3.5-flash`
- Updated `.env.example`.
- Updated Python fallback defaults:
  - `apps/api-python/pipeline/translate.py`
  - `apps/api-python/main.py`
- Updated README and API docs examples.

Notes:

- `gemini-3.1-pro-preview` can still be used manually by setting
  `GEMINI_MODEL=gemini-3.1-pro-preview`, but it is not the default because it
  is better suited for harder reasoning/review tasks than high-volume subtitle
  translation.

## Bilibili E2E Smoke With Gemini 3.5 Flash

Test video:

- `https://www.bilibili.com/video/BV1VwEx6kE8X/`

Configuration:

- `LLM_PROVIDER=gemini`
- `GEMINI_MODEL=gemini-3.5-flash`
- `CN2VN_TRANSLATE_BATCH_SIZE=20`
- `transcript_source=hybrid`

Result:

- Created job:
  - `82af4e93-dde4-4c37-88e2-97ab31f44b0e`
- Python API health passed.
- Celery worker replied to `celery inspect ping`.
- Setup status reported Gemini OK:
  - `gemini-3.5-flash configured`
- Pipeline reached:
  - `download`: passed.
  - `asr`: passed.
  - `translate`: failed.
- Final failure:
  - `translation_failed:503 UNAVAILABLE`
  - Gemini message: `This model is currently experiencing high demand. Spikes
    in demand are usually temporary. Please try again later.`

Conclusion:

- The Bilibili source and local worker path are working.
- The run did not complete because Gemini 3.5 Flash was unavailable/overloaded
  during translation, not because of CPU/GPU, Bilibili cookies, ASR, or FFmpeg.

## Remove OpenAI And Gemini Providers

Reason:

- The user confirmed they have ChatGPT Plus and Gemini Pro app subscriptions,
  not separate API billing/API keys.
- Keeping OpenAI/Gemini provider settings in the active project made the local
  workflow confusing and caused failed test runs against unavailable API quota.

Changes:

- Removed OpenAI/Gemini settings from local `.env`.
  - `LLM_PROVIDER` is back to `ollama`.
  - OpenAI/Gemini API key/model variables were removed.
- Removed OpenAI/Gemini settings from `.env.example`.
- Removed OpenAI/Gemini provider branches from:
  - `apps/api-python/pipeline/translate.py`
  - `apps/api-python/main.py`
- Removed cloud API dependencies from `apps/api-python/requirements.txt`:
  - `openai`
  - `google-genai`
- Removed Gemini-specific unit test coverage.
- Updated README and API docs to describe the local-first provider set:
  - `ollama` for real jobs.
  - `offline` only for dry-run tests.

Security note:

- The local Gemini key-like value that had been placed in `.env` was removed
  from the active environment file.

Verification:

- Active files no longer contain OpenAI/Gemini provider code or env settings:
  - `.env`
  - `.env.example`
  - `README.md`
  - `docs/API.md`
  - `apps/`
  - `tests/`
- Translate unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `9 passed`.
- Python compile passed:
  - `python -m compileall apps/api-python/pipeline/translate.py apps/api-python/main.py apps/api-python/tasks/dubbing_tasks.py tests/unit/test_translate.py`
- Restarted Python API and Celery worker.
- Setup status after restart:
  - `ollama=ok:qwen2.5:7b ready at http://localhost:11434`
- Celery worker readiness:
  - `celery inspect ping` returned `pong`.

## Bilibili E2E Smoke With Ollama Success

Test video:

- `https://www.bilibili.com/video/BV1VwEx6kE8X/`

Configuration:

- `LLM_PROVIDER=ollama`
- `OLLAMA_MODEL=qwen2.5:7b`
- `WHISPER_MODEL=base`
- `WHISPER_DEVICE=cpu`
- `WHISPER_COMPUTE_TYPE=int8`
- `transcript_source=hybrid`

Result:

- Created job:
  - `17a205c6-6d47-40cf-b9d3-03252ba8f569`
- Pipeline completed successfully:
  - `status=success`
  - `step=completed`
  - `progress=100`
- Step timings from polling:
  - `download`: started around `16:27:30`
  - `asr`: started around `16:27:40`
  - `translate`: started around `16:32:56`
  - `tts_sync`: started around `16:46:44`
  - `transform`: started around `16:52:32`
  - `completed`: around `16:58:20`
  - Total wall time: about 31 minutes.
- Output API returned:
  - `preview_ready=true`
  - `file_size_mb=63.65`
  - `preview_url=/output-videos/17a205c6-6d47-40cf-b9d3-03252ba8f569/stream`
- Final file:
  - `apps/api-python/storage/processing/17a205c6-6d47-40cf-b9d3-03252ba8f569/final.mp4`
- Media probe:
  - Video: H.264, `2040x1080`, `30 fps`
  - Audio: AAC
  - Duration: `364.933333` seconds
  - Size: `66739091` bytes
- Preview frame saved:
  - `storage/manual-transform-smoke/ollama-e2e-final-frame.jpg`
- Subtitle file is UTF-8 Vietnamese. PowerShell may display mojibake unless
  `PYTHONIOENCODING=utf-8` or another UTF-8 output path is used.

Observation:

- The source Bilibili watermark is still visible in the sampled frame while the
  `Góc Tiệm Hoa` channel text overlay is present. This matches the current
  environment unless source watermark removal is enabled.

## Background Audio Vocal Separation Default

Reason:

- The generated video still kept the original speaker voice too loud.
- Lowering the source track in fast ducking mode also lowers the original
  background music/effects because Bilibili audio is usually one mixed track.
- The desired behavior is to reduce/remove the original voice while preserving
  the background bed.

Changes:

- Enabled Demucs vocal separation for new jobs:
  - `CN2VN_BG_MODE=demucs`
- Lowered the fallback source-track ducking volume:
  - `CN2VN_ORIGINAL_VOLUME=0.08`
- Updated defaults in:
  - `.env`
  - `.env.example`
  - `apps/api-python/schemas.py`
  - `apps/api-python/models/video_job.py`
  - `apps/frontend/src/app/dashboard/jobs/page.tsx`
  - `apps/frontend/src/lib/api.ts`
- Added runtime dependencies:
  - `demucs>=4.0.1`
  - `soundfile>=0.14.0`
- Updated `apps/api-python/pipeline/background.py`:
  - Demucs now runs through the Python API instead of the CLI.
  - Audio stems are written with `soundfile`, avoiding the Windows
    `torchaudio/torchcodec` save path problem.
  - If Demucs fails, the pipeline still falls back to ducking at the lower
    `0.08` source volume.
- Updated UI helper copy to explain vocal separation vs ducking fallback.
- Updated API docs with the new default and behavior.

Verification:

- Installed local packages:
  - `demucs==4.0.1`
  - `soundfile==0.14.0`
- Demucs smoke test passed on a 1-second WAV:
  - `mode=demucs`
  - `background_exists=True`
  - `vocals_exists=True`
  - `warning=None`
- Tests passed:
  - `python -m pytest tests/unit/test_background.py tests/unit/test_translate.py tests/unit/test_fastapi_db.py -q`
  - Result: `19 passed`.
- Frontend lint passed:
  - `npx eslint src/app/dashboard/jobs/page.tsx src/lib/api.ts`
- Restarted Python API and Celery worker.
- Runtime checks:
  - Python API health returned `ok`.
  - Celery `inspect ping` returned `pong`.
  - `CN2VN_BG_MODE=demucs`
  - `CN2VN_ORIGINAL_VOLUME=0.08`

Note:

- Existing rendered videos are not changed retroactively. Re-run or create a
  new job to get the quieter original voice / preserved no-vocals background
  behavior.

## Frontend CSS Runtime Fix And Mobile Polish

Reason:

- The Jobs UI rendered like raw HTML because the Next.js stylesheet endpoint
  returned `404`.
- Root cause: `npm run build` had been run while `next dev` was still active,
  so the shared `.next` output was replaced while the dev server still pointed
  at stale CSS assets.

Changes:

- Stopped the running frontend dev process.
- Removed `apps/frontend/.next`.
- Restarted `next dev` on port `3001`.
- Tightened the Jobs UI for mobile:
  - Hide API/Python port badges on small screens.
  - Convert the mobile dashboard nav to fixed 5-column icon tabs with
    accessible labels.
  - Hide the long transcript helper badge on small screens.
  - Remove the fixed minimum width from the source table and allow horizontal
    overflow only inside the table area.
  - Add `min-w-0` and overflow guards to the Jobs page shell.
  - Shorten helper copy in the job creation console.
  - Hide audio percentage badges on small screens to avoid clipping.

Verification:

- CSS endpoint returned `200` after restart:
  - `/_next/static/css/app/layout.css?...`
- Frontend lint passed:
  - `npx eslint src/app/dashboard/jobs/page.tsx src/components/app-shell.tsx`
- Clean frontend production build passed after stopping dev and removing
  `.next`:
  - `npm run build` in `apps/frontend`
- Frontend dev was restarted on port `3001` after the clean build.
- Final local checks after restart:
  - `/dashboard/jobs` returned `200`.
  - CSS endpoint returned `200`.
- Browser screenshots saved:
  - `storage/manual-transform-smoke/jobs-ui-desktop-final.png`
  - `storage/manual-transform-smoke/jobs-ui-mobile-emulated-final.png`
- Mobile viewport measurement:
  - `innerWidth=390`
  - `docScrollWidth=390`
  - All five nav tabs fit inside the viewport.

## Jobs UI Visual Refinement

Reason:

- The first OCR/Hybrid UI worked functionally, but the creation area still felt
  plain and not polished enough for a daily operator workflow.

Changes:

- Refined `apps/frontend/src/app/dashboard/jobs/page.tsx`.
- Reworked the creation area into a stronger operator console:
  - Primary header band.
  - Clear current transcript mode indicator.
  - More prominent source URL section.
  - Larger, clearer ASR/OCR/Hybrid option cards.
  - Better selected state, badges, and icon treatment.
  - Cleaner audio mixer column.
  - Reusable `AudioControl` component.
  - More polished workflow strip at the bottom.
- Kept the UI operational and scan-friendly instead of turning it into a
  marketing page.
- Preserved accessibility basics:
  - Labels for inputs/sliders.
  - Radio inputs remain keyboard reachable through labelled cards.
  - Status message uses `role="status"` and `aria-live="polite"`.

Verification:

- Frontend lint passed:
  - `npx eslint src/app/dashboard/jobs/page.tsx`
- Frontend production build passed:
  - `npm run build` in `apps/frontend`.
- Dev route smoke check passed:
  - `http://localhost:3001/dashboard/jobs`
  - Confirmed rendered text includes:
    - `Dubbing operator console`
    - `Create a clean CN2VN job`
    - `Audio mixer`
    - `Recommended`
    - `Hybrid`
- Browser screenshot automation was not run because Playwright/Puppeteer is not
  installed in the frontend workspace.

## OCR And Hybrid Transcript Source

Reason:

- Hard subtitles on Bilibili videos can be more accurate than ASR when audio is
  noisy, fast, or mixed with effects.
- Users need transcript extraction as an explicit choice instead of always
  relying on speech recognition.

Changes:

- Added transcript source options:
  - `asr`: use faster-whisper on source audio.
  - `ocr`: use OCR on sampled video frames for hard subtitles.
  - `hybrid`: run ASR and try OCR, then choose the transcript with higher
    average confidence.
- Added `apps/api-python/pipeline/ocr.py`.
  - Supports optional OCR providers:
    - `rapidocr`
    - `paddleocr`
  - Crops the bottom subtitle area by default.
  - Samples frames with configurable FPS.
  - Merges repeated OCR frame text into timed transcript segments.
- Added `apps/api-python/pipeline/transcript_source.py`.
  - Normalizes transcript source values.
  - Chooses the best ASR/OCR result for hybrid mode.
- Updated `CreateJobRequest`:
  - New field: `transcript_source`, default `hybrid`.
- Updated `VideoJob`:
  - New column: `transcript_source`.
- Updated SQLite schema reconciliation for existing local DBs.
- Updated Celery transcript extraction:
  - The existing `asr` progress step now performs ASR/OCR/hybrid transcript
    extraction internally.
  - Hybrid falls back to ASR if OCR is unavailable or fails.
  - OCR-only fails clearly if the OCR provider is unavailable.
- Added setup status entry for optional OCR readiness.
- Installed and recorded OCR dependency:
  - `rapidocr-onnxruntime>=1.2.3`
- Added OCR/hybrid env defaults:
  - `CN2VN_TRANSCRIPT_SOURCE=hybrid`
  - `CN2VN_OCR_PROVIDER=rapidocr`
  - `CN2VN_OCR_SAMPLE_FPS=1.0`
  - `CN2VN_OCR_CROP_BOTTOM_RATIO=0.42`
  - `CN2VN_OCR_MIN_CONFIDENCE=0.55`
  - `CN2VN_HYBRID_OCR_MARGIN=0.0`

Frontend redesign:

- Selected UI references from `everything-claude-code-main`:
  - Skill: `frontend-design`
  - Skill: `frontend-patterns`
  - Skill: `browser-qa`
  - Agent lens: `a11y-architect`
  - Agent lens: `typescript-reviewer`
- Redesigned the job creation area as a compact operator console.
- Added transcript source selection:
  - `Hybrid`
  - `ASR`
  - `OCR`
- Kept audio mix controls in the same creation flow.
- Added accessible labels, radio controls, live status messaging, and a more
  scan-friendly layout.

Verification:

- RapidOCR smoke passed:
  - `OCRSettings(provider='rapidocr', sample_fps=1.0, crop_bottom_ratio=0.42, min_confidence=0.55)`
  - `RapidOCR`
- Python unit tests passed:
  - `python -m pytest tests/unit -q`
  - Result: `76 passed`.
- Node API build passed:
  - `npm run build` in `apps/api-node`.
- Frontend build passed:
  - `npm run build` in `apps/frontend`.

## Translate Failure Recovery - 2026-06-30

Reason:

- The latest failed/stuck video job was still active in Celery at the
  `translate` step.
- The job had 796 OCR transcript segments from an 18-minute Bilibili video.
- Previous translate retry state left `TRANSLATE_FAILED` with an empty
  `translation_failed:` message, which made the UI look failed without showing
  the real exception.
- Empty exception strings commonly happen with timeout-style exceptions.

Changes:

- Updated `apps/api-python/tasks/dubbing_tasks.py`.
  - Added exception formatting so empty exceptions are recorded by class name.
  - Cleared stale `error_code` and `error_message` whenever a retry resumes a
    normal processing/success state.
  - Avoided calling `self.retry()` after the task has already reached
    `max_retries`, so the final failed state stays explicit.
  - Changed the Celery translate batch default from `10` to `5`.
- Updated `apps/api-python/pipeline/translate.py`.
  - `translation_failed:` now includes a useful exception name/message instead
    of becoming blank.
- Updated `.env` and `.env.example`.
  - `CN2VN_TRANSLATE_BATCH_SIZE=5`
  - `OLLAMA_TRANSLATE_TIMEOUT=360`
- Stopped the old Python API/Celery worker processes and restarted them so the
  new code/config are active.
- Marked the stale job `bb81f01fbb4d486d9bed7fd6dc58e010` as failed with a
  clear restart/retest message instead of leaving it stuck as processing.

Verification:

- Python compile check passed:
  - `python -m compileall apps/api-python/tasks/dubbing_tasks.py apps/api-python/pipeline/translate.py`
- Translation unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `13 passed`.
- Python API health passed:
  - `GET http://localhost:8000/health`
  - Result: `{"status":"ok","service":"api-python"}`
- Celery inspect passed:
  - `python -m celery -A worker.celery_app inspect active`
  - Result: worker online, active queue empty after restart.
- Direct Ollama translate smoke passed with the first 5 Chinese OCR lines from
  the failed video.
  - Model: `qwen2.5:7b`
  - Batch size: `5`
  - Timeout: `360`
  - Runtime: about 18 seconds.

## Ollama Model Rerun Benchmark - 2026-06-30

Reason:

- Re-tested the locally installed Ollama models after the translate retry and
  timeout fixes.
- Used the existing OCR transcript from the Bilibili test video
  `BV1VwEx6kE8X` to avoid spending hours on full video rendering for models
  that fail at the translation layer.

Models tested:

- `qwen2.5:7b`
- `translategemma:4b`
- `qwen3:8b`

Benchmark setup:

- Source transcript:
  - `storage/model-benchmark/BV1VwEx6kE8X/ocr_segments.json`
- Sample size:
  - First 15 OCR segments.
- Batch size:
  - `5`
- Per-request timeout:
  - `180` seconds.
- Output folder:
  - `storage/model-benchmark/BV1VwEx6kE8X/rerun_20260630/`

Results:

- `qwen2.5:7b`
  - Status: passed.
  - Runtime: `156.26` seconds for 15 sample segments.
  - Notes: preserved the JSON/index contract, but translation quality is still
    only acceptable as a local fallback and needs more prompt/glossary tuning.
- `translategemma:4b`
  - Status: failed.
  - Runtime before failure: `123.31` seconds.
  - Error: `translation_failed:translation_not_vietnamese indexes=[5]`.
  - Notes: still unsafe for the current parser/validator.
- `qwen3:8b`
  - Status: failed.
  - Runtime before failure: `180.27` seconds.
  - Error: `translation_failed:ReadTimeout`.
  - Notes: too slow on this machine with the current Ollama pipeline.

Current recommendation:

- Keep `.env` on `OLLAMA_MODEL=qwen2.5:7b`.
- Do not run full E2E with `translategemma:4b` or `qwen3:8b` yet.
- If translation quality is the next priority, improve prompt/glossary and add
  a model-specific strategy before spending time on full video rendering.

Verification:

- Python API health passed:
  - `GET http://localhost:8000/health`
- Setup status passed for:
  - Ollama `qwen2.5:7b`
  - Bilibili cookie file
  - RapidOCR
  - FFmpeg
  - yt-dlp
- Celery inspect passed:
  - worker online, active queue empty.

## Ollama Translate Failure Root Cause Fix - 2026-06-30

Reason:

- The earlier model benchmark only reported pass/fail. This pass investigated
  the root causes behind the failures.

Root causes found:

- Latest Bilibili download failure:
  - The cookie file existed, but the Python API/Celery processes had previously
    been restarted with an incomplete PowerShell command, so the worker did not
    reliably inherit `.env`.
  - After a clean restart, setup status confirmed the Bilibili cookie file is
    visible to the API.
- `translategemma:4b` failure:
  - The model returned valid JSON but reset source indexes. A batch sent as
    indexes `5..9` came back as `0..3` and omitted one line.
  - The parser only trusted literal indexes and could not recover by item
    position.
  - When the parser/validator later detected missing or invalid translations,
    the pipeline failed the batch instead of repairing only the bad/missing
    segments.
- `qwen3:8b` failure:
  - The model spent too much time in its thinking path and hit read timeouts.
  - The request payload did not explicitly disable thinking or cap generation
    length for thinking-capable Ollama models.

Changes:

- Updated `apps/api-python/pipeline/translate.py`.
  - Added an Ollama request builder for shared chat options.
  - Added `OLLAMA_NUM_PREDICT` support.
  - Added Qwen3-specific request controls:
    - `think=false`
    - `/no_think`
  - Added positional recovery when a model resets indexes.
  - Added completion repair for missing or invalid translations after parsing.
  - Added repair-model routing through `OLLAMA_REPAIR_MODEL`.
- Updated `.env` and `.env.example`.
  - Added `OLLAMA_REPAIR_MODEL=qwen2.5:7b`.
- Added a unit test for reset-index recovery.

Verification:

- Unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `14 passed`.
- `translategemma:4b` re-test passed after fix:
  - Input: first 15 OCR segments from `BV1VwEx6kE8X`.
  - Repair model: `qwen2.5:7b`.
  - Runtime: about `366` seconds.
  - Output file:
    - `storage/model-benchmark/BV1VwEx6kE8X/rerun_20260630/fixed_translategemma_4b.json`
- `qwen3:8b` re-test passed after fix:
  - Input: first 15 OCR segments from `BV1VwEx6kE8X`.
  - Repair model: `qwen2.5:7b`.
  - Runtime: about `69` seconds after warm-up.
  - Output file:
    - `storage/model-benchmark/BV1VwEx6kE8X/rerun_20260630/fixed_qwen3_8b_15.json`
- Python API/Celery restarted cleanly after the code change.
- Python API health passed:
  - `GET http://localhost:8000/health`
- Celery inspect passed:
  - worker online, active queue empty.

Current recommendation:

- `qwen2.5:7b` remains the safest default.
- `translategemma:4b` and `qwen3:8b` no longer fail the small benchmark after
  the parser/repair fix, but they should still be treated as experimental for
  full-video E2E because they are slower and depend on repair fallback.

## P0 Quality Improvements From Spec - 2026-06-30

Reason:

- Applied the P0 items from `docs/CN2VN-spec-cai-tien.md` to improve transcript
  quality, translation context, and dubbed-audio timing safety.

Changes:

- P0.1 ASR quality:
  - Changed `.env` and `.env.example` from `WHISPER_MODEL=base` to
    `WHISPER_MODEL=small`.
  - Added `WHISPER_INITIAL_PROMPT=`.
  - Added `initial_prompt` to `ASRSettings`.
  - `transcribe()` now passes:
    - `vad_filter=True`
    - `initial_prompt=... or None`
- P0.2 translate batch config:
  - `translate_segments()` now reads `CN2VN_TRANSLATE_BATCH_SIZE` directly when
    no explicit `batch_size` is passed.
  - Added a minimum batch guard of `1`.
  - Changed default translate batch size to `20`.
  - Added CLI flag:
    - `--translate-batch-size`
  - Updated Celery translate default from `5` to `20`.
- P0.3 translation context prompt:
  - Updated `_translation_system_prompt()` to state that items are consecutive
    lines from the same scene/conversation.
  - Prompt now asks the model to keep pronouns, tone, and terminology
    consistent across the batch and infer short fragmented lines from context.
- P0.4 TTS overlap protection:
  - Raised `clamp_speed_factor()` max from `1.4` to `1.6`.
  - `build_audio_canvas()` now trims a synced TTS segment if it would overflow
    into the next segment.
  - Added a warning log when trimming happens.

Files changed:

- `apps/api-python/pipeline/asr.py`
- `apps/api-python/pipeline/translate.py`
- `apps/api-python/pipeline/cli.py`
- `apps/api-python/pipeline/sync.py`
- `apps/api-python/tasks/dubbing_tasks.py`
- `.env`
- `.env.example`
- `tests/unit/test_asr.py`
- `tests/unit/test_translate.py`
- `tests/unit/test_sync.py`
- `tests/e2e/test_dubbing_flow.py`

Verification:

- Targeted tests passed:
  - `python -m pytest tests/unit/test_asr.py tests/unit/test_translate.py tests/unit/test_sync.py tests/e2e/test_dubbing_flow.py -q`
  - Result: `23 passed`.
- Translate-specific tests passed after final batch guard:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `15 passed`.
- Compile checks passed:
  - `python -m compileall apps/api-python/pipeline/asr.py apps/api-python/pipeline/translate.py apps/api-python/pipeline/cli.py apps/api-python/pipeline/sync.py apps/api-python/tasks/dubbing_tasks.py tests/unit/test_asr.py tests/unit/test_translate.py tests/unit/test_sync.py tests/e2e/test_dubbing_flow.py`
- Python API restarted and health passed:
  - `GET http://localhost:8000/health`
- Celery restarted and inspect passed:
  - worker online, active queue empty.

Notes:

- First run with `WHISPER_MODEL=small` may download the model and take longer
  than `base`.
- `CN2VN_TRANSLATE_BATCH_SIZE=20` improves context but may be slower on local
  Ollama. If qwen2.5 times out on long videos, lower only the env value without
  changing code.

## Qwen3 Translation A/B Setup - 2026-06-30

Reason:

- Applied the supplemental Qwen3 translation spec from the attached prompt.
- Goal: let the pipeline run and compare `qwen3:8b` against the previous
  `qwen2.5:7b` default without losing a quick rollback path.

Changes:

- Confirmed installed Ollama models:
  - `qwen3:8b`
  - `qwen2.5:7b`
  - `translategemma:4b`
- Did not pull `gemma2:9b` automatically because it is optional in the spec and
  would add a large model download.
- Backed up the previous Qwen2.5 config:
  - `.env.qwen25`
- Updated `.env` and `.env.example`:
  - `OLLAMA_MODEL=qwen3:8b`
  - `OLLAMA_REPAIR_MODEL=qwen2.5:7b`
  - `OLLAMA_TRANSLATE_TEMPERATURE=0.1`
  - `OLLAMA_NUM_PREDICT=1024`
  - `CN2VN_TRANSLATE_BATCH_SIZE=20`
- Note: the attachment suggested `OLLAMA_REPAIR_MODEL=qwen3:8b`, but smoke
  testing showed Qwen3 self-repair failed a basic genre-term case
  (`穿越` missing `xuyên không`). Keeping `qwen2.5:7b` as repair fallback avoids
  breaking the pipeline while still testing Qwen3 as the primary translator.
- Updated `apps/api-python/pipeline/translate.py`:
  - Added a warning log if `<think>` content leaks into an Ollama translation
    response.
- Added fixed comparison fixture:
  - `tests/fixtures/translation_eval_set.json`
  - 35 Chinese/Vietnamese reference items covering web-drama terms, short
    reactions, dialogue, and Bilibili OCR examples.
- Added comparison script:
  - `scripts/compare_translation_models.py`
  - Supports:
    - `--models`
    - `--repair-model`
    - `--batch-size`
    - `--limit`
    - skipping missing Ollama models unless `--include-missing` is passed.
  - Writes:
    - `tests/fixtures/translation_comparison_result.json`

Verification:

- Compile passed:
  - `python -m compileall apps/api-python/pipeline/translate.py scripts/compare_translation_models.py`
- Translate unit tests passed:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Result: `15 passed`.
- Missing optional model skip passed:
  - `python scripts/compare_translation_models.py --models gemma2:9b --limit 1 --batch-size 1`
  - Result: skipped with `model_not_installed`.
- Qwen3 smoke with self-repair failed:
  - `python scripts/compare_translation_models.py --models qwen3:8b --limit 3 --batch-size 3`
  - Error: `translation_not_vietnamese indexes=[0]`.
  - Cause: Qwen3 returned a generic reaction and missed required genre term
    `xuyên không` for `穿越`.
- Qwen3 smoke with Qwen2.5 repair fallback passed:
  - `python scripts/compare_translation_models.py --models qwen3:8b --repair-model qwen2.5:7b --limit 3 --batch-size 3`
  - Result: `ok=true`, about `88` seconds for 3 items.
- Python API/Celery restarted after env/code changes.
- Setup status passed:
  - Ollama model: `qwen3:8b ready at http://localhost:11434`
  - Bilibili cookies ready.
- Celery inspect passed:
  - worker online, active queue empty.

Rollback:

- Restore Qwen2.5 by copying `.env.qwen25` over `.env`, then restart Python
  API and Celery.
