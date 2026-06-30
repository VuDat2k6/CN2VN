# CN2VN Video Agent — Project CLAUDE.md

> Đây là file cấu hình project cho Claude Code (ECC).
> Đặt file này tại root của project: `cn2vn/CLAUDE.md`

---

## Project Overview

CN2VN Video Agent là hệ thống bản địa hóa story series / drama ngắn từ Trung Quốc (Bilibili) sang tiếng Việt (YouTube / TikTok). Pipeline: `yt-dlp → faster-whisper ASR → Ollama dịch → edge-tts TTS → Auto-Synced sync → FFmpeg transform → YouTube upload`.

**Tài liệu thiết kế chính:** `docs/CN2VN_System_Design_v2.md`
Đọc tài liệu này trước khi bắt đầu bất kỳ task nào.

---

## Tech Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14 (App Router), Tailwind CSS, Shadcn UI |
| Backend API | NestJS (Node.js + TypeScript) |
| Python API | FastAPI + Uvicorn |
| Task Queue | Celery + Redis (Python only — không dùng BullMQ) |
| ASR | faster-whisper large-v2 (local GPU/CPU) |
| Translation | Ollama + Qwen2-7B (local) hoặc OpenAI GPT-4o-mini |
| TTS | edge-tts (Microsoft, miễn phí) |
| Audio Sync | Auto-Synced-Translated-Dubs (git submodule) |
| Video | FFmpeg |
| Database | PostgreSQL 16 |
| Storage | MinIO (local, S3-compatible) |
| Download | yt-dlp |

---

## Monorepo Structure

```
cn2vn/
├── apps/
│   ├── frontend/          # Next.js 14
│   ├── api-node/          # NestJS
│   └── api-python/        # FastAPI + Celery workers
├── vendor/
│   ├── autotranslate/     # git submodule: lewangdev/autotranslate
│   └── auto-synced-dubs/  # git submodule: ThioJoe/Auto-Synced-Translated-Dubs
├── storage/               # MinIO local mount
├── tests/                 # E2E test suite (pytest)
├── docs/                  # System design documents
└── docker-compose.yml
```

---

## Agent Delegation Rules

Khi nhận task, delegate theo loại công việc:

| Task | Agent |
|---|---|
| Thiết kế feature mới | `@planner` → `@architect` |
| Viết Python pipeline code | `@python-reviewer` sau khi code xong |
| Viết TypeScript/NestJS | `@typescript-reviewer` sau khi code xong |
| Viết Next.js frontend | `@typescript-reviewer` |
| Database schema / query | `@database-reviewer` |
| Security check | `@security-reviewer` |
| Fix build error Python | `@build-error-resolver` |
| Viết/chạy E2E test | `@e2e-runner` |
| Refactor / dead code | `@refactor-cleaner` |
| Update docs sau khi code | `@doc-updater` |

---

## Coding Standards

### Python (apps/api-python/)
- Python 3.11+, type hints bắt buộc
- Async-first: dùng `async/await` cho I/O (HTTP, file, DB)
- Dùng `pydantic` cho data validation
- Mọi Celery task phải có `bind=True, max_retries=3`
- FFmpeg calls: dùng `subprocess.run(..., check=True, capture_output=True)`
- Không hardcode paths — dùng `pathlib.Path` và config từ `.env`

### TypeScript (apps/api-node/, apps/frontend/)
- Strict mode bật (`"strict": true` trong tsconfig)
- NestJS: mỗi feature là 1 module riêng (module/controller/service/dto)
- Không dùng `any` — dùng `unknown` nếu cần
- DTO validation bằng `class-validator`
- API response luôn wrap trong `{ data, error, meta }`

### Database
- Migration bằng Alembic (Python) — không sửa schema trực tiếp
- Mọi query nặng phải có index tương ứng
- Không dùng `SELECT *` trong production code
- UUID cho tất cả primary key

### FFmpeg
- Luôn thêm `-y` flag để overwrite output
- Capture stderr để debug: `capture_output=True`
- Dùng stream copy (`-c copy`) khi không cần re-encode
- Test FFmpeg command bằng `ffprobe` trước khi run

---

## Security Rules

- Không commit API keys, tokens vào git
- Mọi secret phải qua `.env` → `python-dotenv` hoặc `@nestjs/config`
- YouTube OAuth token lưu trong `.env` dạng refresh_token — không DB
- Risk Check Agent là bắt buộc — không được bypass trong bất kỳ flow nào
- Không implement tính năng xóa watermark
- `confirm_reviewed: true` bắt buộc trong publish API — validate ở cả controller và service

---

## TDD Requirements

- Unit test trước khi viết implementation (TDD)
- Coverage tối thiểu 80% cho `pipeline/` và `agents/`
- Mỗi Agent phải có unit test cho: happy path, edge case, error case
- E2E test cho 7 flow chính (xem `docs/CN2VN_System_Design_v2.md` mục 11)
- Chạy test trước khi commit: `pytest tests/unit/ -v`

---

## Git Workflow

```
main          # production-ready only
develop       # integration branch
feature/xxx   # feature branches
fix/xxx       # bug fix branches
```

Commit format: `type(scope): message`
- `feat(dubbing): add edge-tts retry logic`
- `fix(sync): clamp speed_factor to [0.75, 1.4]`
- `test(risk): add unit tests for music detection`
- `docs(readme): update quick start guide`

---

## Environment Setup

Xem `Phụ lục F` trong `docs/CN2VN_System_Design_v2.md` để setup đầy đủ.
Tóm tắt nhanh:

```bash
# 1. Clone với submodules
git clone --recurse-submodules https://github.com/your-org/cn2vn.git

# 2. Copy env
cp .env.example .env

# 3. Start services
docker-compose up -d postgres redis minio

# 4. Python setup
cd apps/api-python && pip install -r requirements.txt
alembic upgrade head

# 5. Verify tools
ffmpeg -version
ollama list  # phải có qwen2:7b
python -c "from faster_whisper import WhisperModel; print('OK')"
python -c "import edge_tts; print('OK')"
```

---

## Important Constraints

1. **Không auto-publish** — mọi video phải qua người dùng approve
2. **Celery only** cho queue — không dùng BullMQ cho Python tasks
3. **Local-first storage** — MinIO cho dev, S3-compatible khi scale
4. **TikTok** — upload thủ công, không qua API
5. **Bilibili only** cho nguồn — không scrape Douyin
6. **edge-tts** là TTS primary — delay 0.5s giữa các calls để tránh rate limit
7. **Risk score ≥ 9** → hard block, chỉ Admin unlock
8. **speed_factor** phải trong [0.75, 1.4] — retry nếu ngoài khoảng
