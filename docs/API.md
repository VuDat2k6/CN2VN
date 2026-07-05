# CN2VN API Reference

## Python FastAPI

All FastAPI responses are wrapped as:

```json
{
  "data": {},
  "error": null,
  "meta": {}
}
```

### Translation Provider

The dubbing pipeline reads the translation provider from environment variables:

- `LLM_PROVIDER=openrouter`: OpenRouter chat-completions API using `OPENROUTER_MODEL`.
- `LLM_PROVIDER=deepseek`: DeepSeek chat-completions API using `DEEPSEEK_MODEL`.
- `LLM_PROVIDER=ollama`: local Ollama using `OLLAMA_MODEL`.
- `LLM_PROVIDER=offline`: local dry-run placeholder translations only.

Recommended hybrid setup:

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-your-key-here
OPENROUTER_MODEL=google/gemma-4-31b-it:free
OPENROUTER_FALLBACK_MODELS=google/gemma-4-26b-a4b-it:free,openrouter/free
OPENROUTER_TRANSLATE_TIMEOUT=90
OPENROUTER_TRANSLATE_TEMPERATURE=0.1
OPENROUTER_MAX_TOKENS=2048
CN2VN_TRANSLATION_FALLBACK=ollama
CN2VN_TRANSLATION_MODE=subtitle
CN2VN_TRANSLATE_BATCH_SIZE=40
CN2VN_TRANSLATION_CONTEXT_WINDOW=10
CN2VN_TRANSLATION_RETRIES=2
CN2VN_BATCH_TRANSLATE_TIMEOUT=90
CN2VN_START_OLLAMA=true
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_REPAIR_MODEL=qwen2.5:3b
```

With this setup, OpenRouter is used first. If the API key is missing, the API
times out, the selected free model is rate-limited, or the request fails, the
translation batch falls back to local Ollama. OpenRouter also tries
`OPENROUTER_FALLBACK_MODELS` before giving up. Offline placeholder fallback is
used only when `CN2VN_ALLOW_PLACEHOLDER_TRANSLATION=true`.

DeepSeek remains available as an optional paid/API provider:

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-your-key-here
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_TRANSLATE_TIMEOUT=60
DEEPSEEK_THINKING=disabled
CN2VN_TRANSLATION_FALLBACK=ollama
CN2VN_TRANSLATION_MODE=subtitle
CN2VN_TRANSLATE_BATCH_SIZE=40
CN2VN_TRANSLATION_CONTEXT_WINDOW=10
```

Local-only video jobs can use Ollama:

```env
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_REPAIR_MODEL=qwen2.5:3b
CN2VN_TRANSLATION_ESCALATION=false
CN2VN_BATCH_TRANSLATE_TIMEOUT=120
```

DeepSeek usage is logged at the end of a translation run when the API returns
token usage fields.

`CN2VN_TRANSLATION_MODE=subtitle` is the recommended default for review quality:
it keeps meaning complete and uses previous/next context. Use
`CN2VN_TRANSLATION_MODE=dubbing` only when generating a TTS-first pass that must
fit segment timing more aggressively.

### Jobs

- `POST /jobs`
- `GET /jobs/{id}`
- `DELETE /jobs/{id}`
- `GET /jobs/{id}/transcript`
- `PATCH /jobs/{id}/transcript/{seg_id}`

Create job request:

```json
{
  "input_url": "https://www.bilibili.com/video/BVxxxxx",
  "mode": "dubbing",
  "tts_voice": "vi-VN-HoaiMyNeural",
  "transcript_source": "hybrid",
  "original_volume": 0.08,
  "dubbed_volume": 1.0,
  "bgm_volume": 0.08,
  "platform_targets": ["youtube", "tiktok"],
  "risk_score": 4
}
```

Audio mix fields:

- `dubbed_volume`: AI Vietnamese voice volume, `0.0` to `2.0`.
- `original_volume`: source audio bed volume, `0.0` to `1.5`; default `0.08`.
- `bgm_volume`: extra BGM volume, `0.0` to `1.0`.

Note: `CN2VN_BG_MODE=demucs` uses vocal separation and keeps the no-vocals bed
under the Vietnamese dub. If Demucs is unavailable and the pipeline falls back
to fast ducking, Bilibili/source audio is one mixed track, so `original_volume`
affects original voice, original music, and effects together.

Transcript source fields:

- `transcript_source`: `asr`, `ocr`, or `hybrid`.
- `asr` uses faster-whisper on the source audio.
- `ocr` reads hard subtitles from sampled video frames and requires an optional
  OCR provider such as `rapidocr_onnxruntime`.
- `hybrid` runs ASR and tries OCR, then uses the transcript with the higher
  average confidence. If OCR is unavailable, hybrid falls back to ASR.

Create job response:

```json
{
  "data": {
    "id": "uuid",
    "status": "queued",
    "current_step": "queued",
    "progress_percent": 0
  },
  "error": null,
  "meta": {
    "task_id": "celery-task-id"
  }
}
```

`risk_score >= 9` returns `400 risk_blocked`. `risk_score` from 6 to 8 requires `risk_acknowledged=true` and a `risk_reason` of at least 20 characters.

If `MAX_JOBS_PER_USER_PER_DAY` is set and the daily quota is exceeded, `POST /jobs` returns `429 daily_job_limit_exceeded`.

When `source_id` is supplied, the source must already have a database-backed `RiskAssessment`; otherwise the API returns `400 risk_check_required`. Client-supplied `risk_score` is only accepted for manual jobs without `source_id`.

### Risk

- `POST /risk-check`
- `GET /risk-check/{source_id}`

Risk check request:

```json
{
  "source_id": "uuid",
  "title": "Office story EP.15",
  "description": "Short dialogue drama without music",
  "has_watermark": false
}
```

### Sources

- `POST /sources/search`
- `GET /sources`
- `GET /sources/{source_id}`
- `POST /sources/{source_id}/approve`

Search request:

```json
{
  "niche": "office drama",
  "content_type": "story_series",
  "platform": "bilibili",
  "max_risk": 5,
  "exclude_music": true
}
```

`POST /sources/search` persists each returned source and its current `RiskAssessment`. `POST /sources/{source_id}/approve` returns `400 risk_check_required` if no risk record exists, `400 risk_blocked` for risk `>= 9`, and `400 risk_acknowledgement_required` for risk 6-8 without acknowledgement and reason.

### Series

- `POST /series`
- `GET /series`
- `GET /series/{id}`
- `PATCH /series/{id}/status`
- `POST /series/{id}/check-now`
- `GET /series/{id}/episodes`
- `POST /series/{id}/episodes/{ep_id}/confirm`
- `GET /series/{id}/insights/latest`

Create series request:

```json
{
  "series_name": "Office Workers",
  "series_type": "numbered",
  "cn_channel_url": "https://space.bilibili.com/example",
  "track_keywords": ["office", "drama"],
  "check_interval_hours": 12,
  "auto_create_job": true
}
```

### Output Videos

- `GET /output-videos/{output_id}`
- `PATCH /output-videos/{output_id}/metadata`
- `POST /output-videos/{output_id}/approve`
- `POST /output-videos/{output_id}/upload`
- `POST /output-videos/{output_id}/publish`

Metadata request:

```json
{
  "title": "Office Workers EP.15",
  "description": "Vietnamese dubbed short drama",
  "hashtags": ["cn2vn", "drama"],
  "thumbnail_text": "Tap moi",
  "pinned_comment": "Theo doi de xem tap tiep theo"
}
```

Upload request:

```json
{
  "platform": "youtube",
  "privacy": "private"
}
```

YouTube upload requires `upload_status = approved` and always starts as `private`. TikTok upload returns a manual notification instead of calling an API.

Publish request:

```json
{
  "platform": "youtube",
  "confirm_reviewed": true
}
```

Publish returns `400 confirm_reviewed_required` when the checklist confirmation is missing and `400 upload_private_required` unless the output has been uploaded privately.

### Observability

- `GET /metrics`

Metrics currently exported:

- `job_duration_seconds_avg`
- `job_success_rate`
- `tts_calls_per_minute`

Grafana dashboard export: `docs/grafana-cn2vn-dashboard.json`.

## NestJS Gateway

All gateway routes are prefixed with `/api/v1`.

- `POST /auth/login`
- `POST /auth/refresh`
- `POST /jobs`
- `GET /jobs`
- `GET /jobs/:id`
- `DELETE /jobs/:id`
- `GET /jobs/:id/transcript`
- `PATCH /jobs/:id/transcript/:seg_id`
- `GET /output-videos/:id`
- `PATCH /output-videos/:id/metadata`
- `POST /output-videos/:id/approve`
- `POST /output-videos/:id/upload`
- `POST /output-videos/:id/publish`

Gateway routes except auth require `Authorization: Bearer <jwt>`.

Auth notes:

- `AUTH_DEMO_PASSWORD` controls demo login password. The fallback password is disabled in production.
- `JWT_SECRET` is required in production.
- Refresh verifies the JWT signature before issuing a new access token.

Roles:

- `Admin`: all routes
- `Editor`: create/cancel jobs, edit transcript, update metadata, upload, publish
- `Viewer`: read jobs, transcript, and output video status

`POST /output-videos/:id/publish` requires:

```json
{
  "platform": "youtube",
  "confirm_reviewed": true
}
```

Publishing also requires `upload_status = uploaded_private`; otherwise the gateway returns `400 upload_private_required`.

### WebSocket Progress

Socket.IO namespace:

```text
/ws/jobs
```

Client flow:

```ts
socket.emit("join", jobId)
socket.on("progress", ({ step, percent }) => {})
```

The gateway subscribes to Redis channel `job_progress:{job_id}` and forwards progress events to clients joined to that job room.
