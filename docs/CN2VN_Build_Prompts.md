# CN2VN — Bộ Build Prompts theo Giai đoạn

> Dùng với Claude Code (ECC). Copy từng prompt vào terminal Claude Code.
> Mỗi prompt tự chứa đủ context — không cần nhớ lại từ session trước.
> Thứ tự: Giai đoạn 1 → 2 → 3 → 4 → 5 → 6 → 7

---

## PROMPT 0 — Project Bootstrap (chạy 1 lần duy nhất)

```
Đọc file CLAUDE.md và docs/CN2VN_System_Design_v2.md trước khi làm bất cứ điều gì.

Sau đó khởi tạo monorepo CN2VN với cấu trúc sau:

cn2vn/
├── apps/
│   ├── frontend/          # Next.js 14 - khởi tạo bằng: npx create-next-app@latest
│   ├── api-node/          # NestJS - khởi tạo bằng: nest new api-node
│   └── api-python/        # FastAPI - tạo thủ công
├── vendor/                # git submodules
├── storage/
│   ├── uploads/
│   ├── processing/
│   └── output/
├── tests/
│   ├── e2e/
│   ├── unit/
│   └── fixtures/
├── docs/
│   └── CN2VN_System_Design_v2.md   # copy file thiết kế vào đây
├── assets/
│   ├── logo.png           # placeholder 48x48 màu đỏ
│   └── bgm_free.mp3       # silent 60s placeholder
├── .env.example           # theo Phụ lục C trong system design
├── docker-compose.yml     # theo mục 9.3 trong system design
└── CLAUDE.md              # file này

Các bước cần làm:
1. Tạo cấu trúc thư mục đầy đủ
2. Khởi tạo Next.js 14 với App Router, Tailwind, Shadcn UI
3. Khởi tạo NestJS project
4. Tạo FastAPI project structure (main.py, worker.py, requirements.txt)
5. Thêm git submodules:
   git submodule add https://github.com/lewangdev/autotranslate vendor/autotranslate
   git submodule add https://github.com/ThioJoe/Auto-Synced-Translated-Dubs vendor/auto-synced-dubs
6. Tạo docker-compose.yml (postgres 16, redis 7, minio)
7. Tạo .env.example đầy đủ
8. Tạo README.md với Quick Start

Sau khi xong, chạy @doc-updater để sync README.
```

---

## PROMPT 1 — Giai đoạn 1: CLI Pipeline Script

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 3 (Open-source Repos), mục 4.3 (Dubbing Agent), mục 5.1 (Dubbing Pipeline).

Nhiệm vụ: Build CLI pipeline script hoàn chỉnh tại apps/api-python/pipeline/cli.py

Pipeline cần implement (theo đúng thứ tự trong system design):
1. Download: yt-dlp tải video.mp4 + audio.wav (16kHz mono)
2. ASR: faster-whisper large-v2, force language=zh, word_timestamps=True
3. Validate ASR: cảnh báo nếu avg confidence < 0.7
4. Translate: Ollama + Qwen2-7B (fallback OpenAI GPT-4o-mini), batch=5 segments, có context
5. Validate length: câu Việt không quá 120% câu Trung — retry rút gọn nếu vượt
6. TTS: edge-tts voice=vi-VN-HoaiMyNeural, delay 0.5s giữa các calls
7. Sync: tính speed_factor = raw_ms/desired_ms, clamp [0.75, 1.4], FFmpeg atempo chain
8. Build audio canvas + insert segments tại đúng timestamp (pydub)
9. Mix voiceover: original_volume=0.15, dubbed_volume=1.0
10. Transform: pillarbox (+60px mỗi bên), logo overlay, BGM vol=0.08, burn subtitle
11. Export: final.mp4

CLI interface:
  python cli.py --url "https://bilibili.com/video/BVxxxxx" \
                --mode dubbing \
                --voice vi-VN-HoaiMyNeural \
                --output ./output/ \
                [--model large-v2] \
                [--llm ollama] \
                [--no-transform]

Files cần tạo:
- apps/api-python/pipeline/cli.py         # Entry point
- apps/api-python/pipeline/download.py    # yt-dlp wrapper
- apps/api-python/pipeline/asr.py         # faster-whisper wrapper (code mẫu trong system design mục 3.1)
- apps/api-python/pipeline/translate.py   # LLM translate wrapper
- apps/api-python/pipeline/tts.py         # edge-tts wrapper
- apps/api-python/pipeline/sync.py        # Auto-Synced logic (code mẫu trong system design mục 3.2)
- apps/api-python/pipeline/transform.py   # FFmpeg transform
- apps/api-python/pipeline/ffmpeg_utils.py
- apps/api-python/requirements.txt        # đầy đủ theo Phụ lục B
- tests/unit/test_asr.py
- tests/unit/test_sync.py
- tests/unit/test_translate.py
- tests/unit/test_ffmpeg_utils.py

Sau khi viết code, dùng @python-reviewer để review.
Sau khi review xong, chạy: pytest tests/unit/ -v
```

---

## PROMPT 2 — Giai đoạn 2: Python FastAPI + Celery Queue

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 2 (Kiến trúc), mục 6 (Database Schema), mục 7 (API Design).

Nhiệm vụ: Build Python FastAPI server + Celery async workers

Phần 1 — Database (PostgreSQL + SQLAlchemy + Alembic):
Tạo SQLAlchemy models cho tất cả bảng trong mục 6.2:
- users, video_sources, risk_assessments, video_jobs
- transcript_segments, output_videos, publish_records
- series_trackers, series_episodes, series_insights
- audit_logs

Files:
- apps/api-python/models/__init__.py
- apps/api-python/models/base.py          # Base, UUID PK mixin
- apps/api-python/models/user.py
- apps/api-python/models/video_source.py
- apps/api-python/models/video_job.py
- apps/api-python/models/transcript.py
- apps/api-python/models/output_video.py
- apps/api-python/models/series.py
- apps/api-python/migrations/             # Alembic setup

Phần 2 — FastAPI routes:
- POST /jobs              → tạo VideoJob, validate risk_score, push Celery task
- GET  /jobs/{id}         → trạng thái + progress_percent
- DELETE /jobs/{id}       → revoke Celery task
- GET  /jobs/{id}/transcript       → danh sách TranscriptSegment
- PATCH /jobs/{id}/transcript/{seg_id} → update text_vi

Phần 3 — Celery tasks (apps/api-python/tasks/):
- dubbing_tasks.py: chain của download → asr → translate → tts_sync → transform
- Mỗi task update job.status và job.progress_percent vào DB
- Mỗi task retry tối đa 3 lần với exponential backoff
- Dùng Celery task states: PENDING → STARTED → SUCCESS/FAILURE

Phần 4 — Progress tracking:
- Mỗi task update Redis key: job_progress:{job_id} = {step, percent}
- API GET /jobs/{id} đọc từ Redis + DB để trả về progress realtime

Constraints quan trọng:
- Queue: Celery + Redis ONLY — không dùng BullMQ
- Storage: MinIO (boto3, S3-compatible endpoint)
- Mọi file path dùng pathlib.Path, không hardcode string

Sau khi xong, dùng @python-reviewer → @database-reviewer.
Chạy: pytest tests/unit/ -v
```

---

## PROMPT 3 — Giai đoạn 3: NestJS API + Next.js Dashboard

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 7 (API Design) và mục 2.1 (Frontend).

Nhiệm vụ: Build NestJS API gateway + Next.js dashboard

Phần 1 — NestJS (apps/api-node/src/):
Tạo các modules theo đúng cấu trúc trong system design:

AuthModule:
- POST /api/v1/auth/login  → JWT token
- POST /api/v1/auth/refresh
- JwtGuard, RolesGuard (Admin/Editor/Viewer)

JobsModule (proxy tới Python FastAPI):
- POST /api/v1/jobs
- GET  /api/v1/jobs
- GET  /api/v1/jobs/:id
- DELETE /api/v1/jobs/:id
- GET  /api/v1/jobs/:id/transcript
- PATCH /api/v1/jobs/:id/transcript/:seg_id

OutputVideosModule:
- GET  /api/v1/output-videos/:id
- PATCH /api/v1/output-videos/:id/metadata
- POST /api/v1/output-videos/:id/approve
- POST /api/v1/output-videos/:id/upload
- POST /api/v1/output-videos/:id/publish  ← validate confirm_reviewed: true BẮT BUỘC

WebSocket Gateway:
- /ws/jobs/:id → emit progress events từ Redis pub/sub

Phần 2 — Next.js Dashboard (apps/frontend/app/):
Tạo các trang:

(dashboard)/jobs/page.tsx:
- Danh sách jobs với status badge
- Real-time progress bar qua WebSocket
- Nút cancel job đang chạy

(dashboard)/jobs/[id]/page.tsx:
- Job detail: progress steps visualization
- Transcript editor: bảng segment_index | text_zh | text_vi (editable)
- Preview video player (khi output ready)
- Nút "Re-TTS toàn bộ" sau khi chỉnh transcript

(dashboard)/jobs/[id]/output/page.tsx:
- Metadata editor: title, description, hashtags
- Checklist approve (3 checkbox bắt buộc tick đủ trước khi enable nút Publish)
- Upload to YouTube button
- Status: private → approved → public

(dashboard)/sources/page.tsx:
- Source feed với risk score badge (màu xanh/vàng/đỏ)
- Nút "Tạo job" từ source đã approve

Shadcn components cần dùng:
- Table, Badge, Progress, Dialog, Textarea, Checkbox, Button, Card, Tabs

Sau khi xong:
- @typescript-reviewer cho cả NestJS và Next.js
- @security-reviewer cho AuthModule và publish endpoint
```

---

## PROMPT 4 — Giai đoạn 4: Risk Check Agent + Source Agent

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 4.1 (Source Agent), mục 4.2 (Risk Check Agent), mục 8 (Risk & Safety Design).

Nhiệm vụ: Build Risk Check Agent + Source Agent + UI tích hợp

Phần 1 — Risk Check Agent (apps/api-python/agents/risk_check_agent.py):

Implement đầy đủ:
- classify_flags(description, title, has_watermark) → List[str]
  Flags: watermark_detected, copyrighted_music_suspected, copyrighted_show,
         idol_content, no_added_value, no_permission_signal
- calculate_risk_score(flags) → int (0-10)
  Scoring theo bảng trong system design mục 4.2
- run_risk_check(source_data) → RiskAssessmentResult
  Gọi LLM để phân tích, kết hợp với rule-based scoring
- Hard rules: risk ≥ 9 → status = "blocked", không tạo được job

Celery task: tasks/risk_tasks.py
- async_risk_check(source_id) → chạy risk check, lưu vào DB

API endpoint (FastAPI):
- POST /risk-check     → trigger risk check cho source_id
- GET  /risk-check/{source_id} → lấy kết quả

Phần 2 — Source Agent (apps/api-python/agents/source_agent.py):

Implement:
- search_sources(niche, content_type, platform, max_risk, exclude_music) → List[SourceResult]
  LLM prompt chuyên biệt tìm story/drama series Bilibili
  Filter cứng: loại bỏ has_music=True, risk > max_risk
  Ưu tiên: episode_count > 10, content_type = story_series
- score_source(source_url, description) → ContentScore
  Tính vietnam_fit_score, localization_ease, final_score

Phần 3 — UI tích hợp (Next.js):

(dashboard)/sources/search/page.tsx:
- Form: niche input, content_type dropdown, max_risk slider
- Result cards: hiển thị title, risk badge, score, suggested_treatment
- Nút "Track Series" → tạo SeriesTracker
- Nút "Tạo job ngay" → tạo job từ source

Risk Report Component (dùng trong job detail):
- Risk score gauge (0-10)
- Flag list với icon và mô tả
- Cảnh báo màu theo risk_level (green/yellow/red)
- Checkbox "Tôi đã đọc và xác nhận tiếp tục" — BẮT BUỘC để tạo job
- Nếu risk 6-8: textarea lý do tối thiểu 20 ký tự

Audit log:
- Ghi log mọi action: source_approved, risk_acknowledged, job_created

Tests cần viết:
- tests/unit/test_risk_scoring.py  (theo system design Phụ lục B)
- tests/e2e/test_risk_check_flow.py (7 test cases trong system design mục 11)

Sau khi xong: @python-reviewer → @security-reviewer
```

---

## PROMPT 5 — Giai đoạn 5: Series Tracker Agent

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 4.6 (Series Tracker Agent), mục 6 (DB schema bảng series_*), mục 7.6 (Series API).

Nhiệm vụ: Build Series Tracker Agent hoàn chỉnh

Phần 1 — Series Tracker Agent (apps/api-python/agents/series_tracker_agent.py):

Implement theo đúng spec trong system design:

detect_episode_number(title: str) → Optional[int]:
  Dùng EPISODE_PATTERNS regex list (第N集, EP.N, S01E07...)

check_narrative_continuation(series_id, known_episodes, new_video) → ContinuationResult:
  LLM prompt với context (code prompt mẫu trong system design mục 4.6)
  confidence >= 0.85: tự động thêm
  confidence 0.60-0.84: needs_confirmation = True
  confidence < 0.60: bỏ qua

calculate_series_score(cn_score, vn_trend, health) → float:
  Công thức: cn*0.35 + vn_trend*0.40 + health*0.25

generate_series_insight(series_id) → SeriesInsight:
  Thu thập CN metrics từ Bilibili API (public endpoints)
  Thu thập VN metrics từ YouTube Data API
  LLM tạo insights bằng tiếng Việt
  Recommendation: continue / review_manually / pause

Phần 2 — Celery Beat Scheduler (apps/api-python/tasks/beat_schedule.py):
- Check tất cả active series mỗi check_interval_hours
- Xử lý song song: mỗi series là 1 Celery task riêng
- Nếu auto_create_job=True VÀ series_score >= 7 VÀ risk < 6:
  → Tạo VideoSource + VideoJob tự động
  → Job status = "pending" (không skip Risk Check)
- next_check_at = last_checked_at + interval
- Watchdog: nếu Celery Beat chết → alert (log ERROR + optional email)

Phần 3 — Series API (FastAPI):
Implement đầy đủ 7 endpoints trong system design mục 7.6

Phần 4 — Next.js UI:

(dashboard)/series/page.tsx:
- Series list với health badge (strong=green, stable=yellow, declining=red)
- Hiển thị: series_name, total_episodes CN vs VN, next_check_at
- Pending episodes count badge
- Nút Pause/Resume

(dashboard)/series/[id]/page.tsx:
- Tabs: Episodes | Insights | Settings
- Episodes tab: timeline 2 cột CN vs VN
- Insights tab:
  - Recharts LineChart: views CN vs VN theo từng tập
  - LLM insights cards
  - Recommendation banner (continue/pause)
- Pending confirmation panel: list tập cần confirm thủ công
- Settings tab: chỉnh check_interval, auto_create_job, job_defaults

Tests:
- tests/unit/test_series_detection.py (theo Phụ lục B)
- tests/e2e/test_series_tracker_flow.py (10 test cases trong mục 11)

Sau khi xong: @python-reviewer → @database-reviewer → @e2e-runner
```

---

## PROMPT 6 — Giai đoạn 6: YouTube Publishing

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 4.7 (Publishing Agent), mục 7.5 (Output Video API), mục 8 (Safety Design).

Nhiệm vụ: Build YouTube upload workflow + publish UI

Phần 1 — YouTube OAuth Setup:
File: apps/api-python/publishing/youtube_auth.py
- get_youtube_credentials() → đọc refresh_token từ .env
- Nếu token hết hạn: tự refresh bằng google-auth-oauthlib
- Không lưu token vào DB — chỉ .env

Phần 2 — Publishing Agent (apps/api-python/agents/publishing_agent.py):
upload_to_youtube(output_video_id, metadata, privacy="private"):
  - Lấy credentials
  - youtube.videos().insert() với privacyStatus="private" BẮT BUỘC
  - MediaFileUpload với resumable=True (hỗ trợ file lớn)
  - Lưu platform_video_id + platform_url vào publish_records
  - Retry 3 lần nếu network error
  - Nếu quota exceeded: queue lại sau 1 giờ

publish_youtube(platform_video_id, privacy="public"):
  - youtube.videos().update() → chuyển privacyStatus
  - Chỉ gọi khi có confirm_reviewed=True từ API

tiktok_file_ready_notification(output_video_id):
  - Không upload API
  - Trả về: {type: "manual_required", file_path, instructions}

Phần 3 — NestJS: enforce confirm_reviewed
PublishingService.publishVideo():
  Validate: if (!dto.confirm_reviewed) throw BadRequestException("confirm_reviewed_required")
  Validate: output video phải có upload_status = "uploaded_private" trước khi publish
  Log audit: {action: "video_published", user_id, platform_video_id, timestamp}

Phần 4 — Next.js Publish UI:

(dashboard)/jobs/[id]/output/page.tsx — phần publish:
- Upload YouTube button → spinner → "Uploaded (private)"
- Platform preview link: "Xem trên YouTube Studio →"
- Publish checklist (3 checkbox BẮT BUỘC):
  ☐ Tôi đã xem preview video trên YouTube Studio
  ☐ Nội dung không vi phạm Terms of Service
  ☐ Tôi chịu trách nhiệm về nội dung này
- Nút "Publish" chỉ enable khi đủ 3 checkbox
- TikTok section: hiển thị đường dẫn file + hướng dẫn upload thủ công

Tests:
- tests/e2e/test_publishing_flow.py (6 test cases trong mục 11)

Sau khi xong: @security-reviewer (focus vào OAuth và confirm_reviewed enforcement)
```

---

## PROMPT 7 — Giai đoạn 7: Video Transform Agent + E2E Test Suite

```
Đọc docs/CN2VN_System_Design_v2.md, tập trung mục 4.4 (Video Transform Agent), mục 5.4 (Transform pipeline), mục 11 (E2E Test Suite).

Nhiệm vụ: Hoàn thiện Transform Agent + Chạy đầy đủ E2E test suite

Phần 1 — Transform Agent (apps/api-python/agents/transform_agent.py):
Implement đúng 4 bước FFmpeg trong system design mục 4.4:

apply_pillarbox(input, output, color="#1a1a2e", width_each_side=60)
apply_logo_overlay(input, output, logo_path, position="top_right", size=48)
apply_bgm(input, output, bgm_path, volume=0.08)
  → BGM loop nếu ngắn hơn video: dùng -stream_loop -1
burn_subtitles(input, output, srt_path, font_size=18)
  → Xử lý encoding: luôn convert SRT sang UTF-8 trước khi burn

apply_full_transform(input, output, options: TransformOptions) → TransformResult:
  Chạy tuần tự 4 bước, dùng temp files giữa các bước
  Cleanup temp files sau khi xong
  Nếu bất kỳ bước nào fail: rollback (xóa partial output), raise TransformError

Guard: không cho apply transform 2 lần trên cùng job (check DB trước khi run)

Phần 2 — Storage Cleanup Job (apps/api-python/tasks/cleanup_tasks.py):
Celery Beat task, chạy hàng ngày lúc 3:00 AM:
- Xóa /storage/processing/{job_id}/ nếu job.completed_at > 7 ngày
- Giữ /storage/output/{job_id}/ (90 ngày)
- Log số file và dung lượng đã xóa

Phần 3 — Chạy đầy đủ E2E Test Suite:
Tạo test fixtures cần thiết:
- Dùng FFmpeg tạo synthetic test videos (không cần real Bilibili video):
  ffmpeg -f lavfi -i testsrc=duration=30:size=1080x1920:rate=30 \
         -f lavfi -i sine=frequency=440:duration=30 \
         -c:v libx264 -c:a aac tests/fixtures/sample_zh_drama_5min.mp4

Implement conftest.py đầy đủ theo system design Phụ lục B.

Chạy từng test file, fix lỗi, báo cáo kết quả:
  pytest tests/e2e/test_dubbing_flow.py -v
  pytest tests/e2e/test_risk_check_flow.py -v
  pytest tests/e2e/test_series_tracker_flow.py -v
  pytest tests/e2e/test_publishing_flow.py -v
  pytest tests/e2e/test_transform_flow.py -v
  pytest tests/e2e/test_transcript_edit_flow.py -v
  pytest tests/e2e/test_error_recovery_flow.py -v

Target: tất cả test PASS hoặc SKIP (không có FAIL)

Phần 4 — Production Hardening:
- Prometheus metrics: job_duration, job_success_rate, tts_calls_per_minute
- Grafana dashboard JSON export
- Rate limiting: MAX_JOBS_PER_USER_PER_DAY từ .env
- Error alerting: log ERROR khi job fail, optional email notification

Sau khi xong:
- @e2e-runner để chạy và xác nhận toàn bộ test suite
- @refactor-cleaner để dọn dead code
- @doc-updater để cập nhật README với coverage report
```

---

## PROMPT 8 — Bugfix & Iteration Template

> Dùng khi gặp lỗi cụ thể trong quá trình build

```
Tôi đang build CN2VN Video Agent (xem CLAUDE.md và docs/CN2VN_System_Design_v2.md).

Giai đoạn hiện tại: [ĐIỀN SỐ GIAI ĐOẠN]

Lỗi gặp phải:
[DÁN ERROR LOG VÀO ĐÂY]

File liên quan:
[LIỆT KÊ FILES]

Yêu cầu:
1. Đọc error message và traceback cẩn thận
2. Identify root cause — không fix symptom
3. Fix theo đúng pattern trong system design (không tự ý thay đổi architecture)
4. Viết unit test để prevent regression
5. Chạy lại test để confirm fix

Constraints:
- Không thay đổi API interface đã có
- Không thay đổi DB schema nếu không có migration
- Không bypass Risk Check hoặc confirm_reviewed validation
```

---

## PROMPT 9 — Code Review Sweep (chạy sau mỗi giai đoạn)

```
Đọc CLAUDE.md để biết coding standards.

Thực hiện code review toàn diện cho giai đoạn [ĐIỀN SỐ]:

1. @python-reviewer cho tất cả files trong apps/api-python/ vừa thêm
2. @typescript-reviewer cho apps/api-node/ và apps/frontend/
3. @database-reviewer cho SQLAlchemy models và Alembic migrations mới
4. @security-reviewer với focus vào:
   - Không có hardcoded secrets
   - Risk Check không bị bypass
   - confirm_reviewed được enforce đúng chỗ
   - Input validation đủ ở tất cả API endpoints
5. @e2e-runner: chạy tests/unit/ và report coverage

Tổng hợp issues theo priority:
- CRITICAL: security issues, data loss risks
- HIGH: incorrect business logic, missing validation
- MEDIUM: code quality, missing tests
- LOW: style, naming

Fix tất cả CRITICAL và HIGH trước khi chuyển giai đoạn tiếp theo.
```

---

## PROMPT 10 — Documentation Sync

> Chạy sau khi hoàn thành mỗi giai đoạn

```
Dùng @doc-updater để cập nhật documentation sau giai đoạn [ĐIỀN SỐ]:

1. README.md:
   - Cập nhật "Tính năng đã có" checklist
   - Cập nhật Quick Start nếu có thay đổi setup
   - Cập nhật Known Issues nếu có

2. docs/API.md:
   - Sync tất cả endpoint mới vừa thêm
   - Thêm request/response examples

3. Code comments:
   - Mỗi Agent phải có docstring mô tả nhiệm vụ, input, output
   - Mỗi Celery task phải có comment về retry strategy
   - FFmpeg commands phải có comment giải thích từng flag

4. Changelog (CHANGELOG.md):
   - Thêm entry cho giai đoạn vừa hoàn thành
   - Format: ## [Giai đoạn X] - YYYY-MM-DD

Không sửa docs/CN2VN_System_Design_v2.md — đây là source of truth gốc.
```

---

## Quick Reference — Các lệnh thường dùng trong Claude Code

```bash
# Chạy toàn bộ services
docker-compose up -d

# Chạy Python API
cd apps/api-python && uvicorn main:app --reload --port 8000

# Chạy Celery worker
cd apps/api-python && celery -A worker worker --loglevel=info

# Chạy Celery Beat (scheduler cho Series Tracker)
cd apps/api-python && celery -A worker beat --loglevel=info

# Chạy NestJS
cd apps/api-node && npm run start:dev

# Chạy Next.js
cd apps/frontend && npm run dev

# Database migration
cd apps/api-python && alembic upgrade head

# Unit tests
cd apps/api-python && pytest tests/unit/ -v --tb=short

# E2E tests (cần full stack)
pytest tests/e2e/ -v -m "not requires_real_api" --timeout=1800

# CLI pipeline test nhanh
cd apps/api-python && python pipeline/cli.py \
  --url "https://www.bilibili.com/video/BVxxxxx" \
  --mode dubbing --output ./output/

# Check submodules
git submodule status

# Update submodules
git submodule update --remote --merge
```
