from __future__ import annotations

import importlib.util
import json
import uuid
import os
import shutil
import socket
import urllib.error
import urllib.parse
import urllib.request
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.risk_check_agent import run_risk_check
from agents.series_tracker_agent import generate_series_insight
from agents.source_agent import search_sources
from agents.publishing_agent import publish_youtube, tiktok_file_ready_notification, upload_to_youtube
from database import get_db, init_db
from metrics import prometheus_text
from models import AuditLog, OutputVideo, PublishRecord, RiskAssessment, SeriesEpisode, SeriesInsight, SeriesTracker, TranscriptSegment, VideoJob, VideoSource
from schemas import (
    CreateJobRequest,
    OutputMetadataUpdate,
    OutputPublishRequest,
    OutputUploadRequest,
    RiskCheckRequest,
    SeriesCreateRequest,
    SeriesStatusUpdate,
    SourceApproveRequest,
    SourceSearchRequest,
    TranscriptUpdate,
    ok,
)
from tasks.progress import get_job_progress, set_job_progress

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except Exception:
    pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CN2VN Python API", version="0.2.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "api-python"}


def setup_item(key: str, label: str, status: str, detail: str, required: bool = True) -> dict:
    return {
        "key": key,
        "label": label,
        "status": status,
        "detail": detail,
        "required": required,
    }


def tcp_reachable(host: str, port: int, timeout: float = 0.75) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def endpoint_from_url(url: str, default_port: int) -> tuple[str, int]:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or "localhost"
    port = parsed.port or default_port
    return host, port


def http_json(url: str, timeout: float = 2.0) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError):
        return None


def package_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def bilibili_cookie_status() -> dict:
    cookie_file = os.getenv("BILIBILI_COOKIE_FILE") or os.getenv("YTDLP_COOKIE_FILE")
    browser = os.getenv("BILIBILI_COOKIES_FROM_BROWSER") or os.getenv("YTDLP_COOKIES_FROM_BROWSER")
    if cookie_file:
        path = Path(cookie_file).expanduser()
        if path.exists() and path.is_file():
            return setup_item("bilibili_cookies", "Bilibili cookies", "ok", f"Cookie file ready: {path}")
        return setup_item("bilibili_cookies", "Bilibili cookies", "error", f"Cookie file not found: {path}")
    if browser:
        return setup_item("bilibili_cookies", "Bilibili cookies", "ok", f"Browser cookie source configured: {browser}")
    return setup_item(
        "bilibili_cookies",
        "Bilibili cookies",
        "warning",
        "Set BILIBILI_COOKIE_FILE or BILIBILI_COOKIES_FROM_BROWSER for protected Bilibili downloads.",
        required=False,
    )


@app.get("/setup/status")
def setup_status() -> dict:
    items: list[dict] = []

    database_url = os.getenv("DATABASE_URL", "sqlite:///./cn2vn_dev.db")
    if database_url.startswith("sqlite"):
        items.append(setup_item("database", "Database", "warning", f"Using local SQLite fallback: {database_url}", required=False))
    else:
        db_host, db_port = endpoint_from_url(database_url, 5432)
        db_ok = tcp_reachable(db_host, db_port)
        items.append(setup_item("database", "PostgreSQL", "ok" if db_ok else "error", f"{db_host}:{db_port} {'reachable' if db_ok else 'not reachable'}"))

    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_host, redis_port = endpoint_from_url(redis_url, 6379)
    redis_ok = tcp_reachable(redis_host, redis_port)
    items.append(setup_item("redis", "Redis", "ok" if redis_ok else "error", f"{redis_host}:{redis_port} {'reachable' if redis_ok else 'not reachable'}"))

    minio_endpoint = os.getenv("S3_ENDPOINT") or os.getenv("MINIO_ENDPOINT") or "http://localhost:9000"
    minio_host, minio_port = endpoint_from_url(minio_endpoint, 9000)
    minio_ok = tcp_reachable(minio_host, minio_port)
    items.append(setup_item("minio", "MinIO", "ok" if minio_ok else "warning", f"{minio_host}:{minio_port} {'reachable' if minio_ok else 'not reachable'}", required=False))

    llm_provider = os.getenv("LLM_PROVIDER", "offline").strip().lower()
    ollama_base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

    def ollama_setup_item(key: str = "ollama", label: str = "Ollama model", required: bool = True) -> dict:
        ollama_tags = http_json(f"{ollama_base}/api/tags")
        model_names = {model.get("name") for model in (ollama_tags or {}).get("models", []) if isinstance(model, dict)}
        if ollama_tags is None:
            return setup_item(key, "Ollama", "error", f"Ollama API not reachable at {ollama_base}", required=required)
        if ollama_model not in model_names:
            return setup_item(
                key,
                label,
                "error",
                f"{ollama_model} is not pulled. Available: {', '.join(sorted(model_names)) or 'none'}",
                required=required,
            )
        return setup_item(key, label, "ok", f"{ollama_model} ready at {ollama_base}", required=required)

    if llm_provider == "ollama":
        items.append(ollama_setup_item())
    elif llm_provider == "offline":
        items.append(setup_item("llm_offline", "LLM", "warning", "LLM_PROVIDER=offline is only suitable for tests/local dry runs.", required=False))
    elif llm_provider == "deepseek":
        deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
        fallback_provider = os.getenv("CN2VN_TRANSLATION_FALLBACK", "offline").strip().lower()
        if os.getenv("DEEPSEEK_API_KEY", "").strip():
            items.append(setup_item("deepseek", "DeepSeek API", "ok", f"{deepseek_model} configured."))
        elif fallback_provider == "ollama":
            items.append(
                setup_item(
                    "deepseek",
                    "DeepSeek API",
                    "warning",
                    "DEEPSEEK_API_KEY is not set; translation jobs will fall back to Ollama.",
                    required=False,
                )
            )
        elif fallback_provider == "offline":
            items.append(
                setup_item(
                    "deepseek",
                    "DeepSeek API",
                    "warning",
                    "DEEPSEEK_API_KEY is not set; translation jobs can use offline fallback only.",
                    required=False,
                )
            )
        else:
            items.append(setup_item("deepseek", "DeepSeek API", "error", "Set DEEPSEEK_API_KEY before using LLM_PROVIDER=deepseek."))
        if fallback_provider == "ollama":
            items.append(ollama_setup_item("ollama_fallback", "Ollama fallback"))
    elif llm_provider == "openrouter":
        openrouter_model = os.getenv("OPENROUTER_MODEL", "google/gemma-4-31b-it:free")
        fallback_provider = os.getenv("CN2VN_TRANSLATION_FALLBACK", "offline").strip().lower()
        if os.getenv("OPENROUTER_API_KEY", "").strip():
            items.append(setup_item("openrouter", "OpenRouter API", "ok", f"{openrouter_model} configured."))
        elif fallback_provider == "ollama":
            items.append(
                setup_item(
                    "openrouter",
                    "OpenRouter API",
                    "warning",
                    "OPENROUTER_API_KEY is not set; translation jobs will fall back to Ollama.",
                    required=False,
                )
            )
        elif fallback_provider == "offline":
            items.append(
                setup_item(
                    "openrouter",
                    "OpenRouter API",
                    "warning",
                    "OPENROUTER_API_KEY is not set; translation jobs can use offline fallback only.",
                    required=False,
                )
            )
        else:
            items.append(setup_item("openrouter", "OpenRouter API", "error", "Set OPENROUTER_API_KEY before using LLM_PROVIDER=openrouter."))
        if fallback_provider == "ollama":
            items.append(ollama_setup_item("ollama_fallback", "Ollama fallback"))
    else:
        items.append(setup_item("llm_provider", "LLM", "error", f"Unsupported LLM_PROVIDER={llm_provider}"))

    items.append(bilibili_cookie_status())

    try:
        import static_ffmpeg

        static_ffmpeg.add_paths()
    except Exception:
        pass
    ffmpeg_path = shutil.which("ffmpeg")
    items.append(setup_item("ffmpeg", "FFmpeg", "ok" if ffmpeg_path else "error", ffmpeg_path or "ffmpeg not found on PATH"))

    for key, label, package in [
        ("yt_dlp", "yt-dlp", "yt_dlp"),
        ("asr", "faster-whisper", "faster_whisper"),
        ("tts", "edge-tts", "edge_tts"),
    ]:
        available = package_available(package)
        items.append(setup_item(key, label, "ok" if available else "error", f"Python package {package} {'installed' if available else 'missing'}"))

    ocr_provider = os.getenv("CN2VN_OCR_PROVIDER", "rapidocr").strip().lower()
    ocr_packages = {
        "rapidocr": "rapidocr_onnxruntime",
        "paddleocr": "paddleocr",
    }
    ocr_package = ocr_packages.get(ocr_provider)
    ocr_available = package_available(ocr_package) if ocr_package else False
    ocr_detail = (
        f"Python package {ocr_package} installed"
        if ocr_available
        else f"Optional OCR provider {ocr_provider} is not ready. Hybrid jobs fall back to ASR; OCR-only jobs require an OCR engine."
    )
    items.append(setup_item("ocr", "OCR subtitles", "ok" if ocr_available else "warning", ocr_detail, required=False))

    youtube_dry_run = os.getenv("YOUTUBE_DRY_RUN", "true").lower() in {"1", "true", "yes"}
    youtube_values = {
        "YOUTUBE_CLIENT_ID": os.getenv("YOUTUBE_CLIENT_ID"),
        "YOUTUBE_CLIENT_SECRET": os.getenv("YOUTUBE_CLIENT_SECRET"),
        "YOUTUBE_REFRESH_TOKEN": os.getenv("YOUTUBE_REFRESH_TOKEN"),
    }
    youtube_missing = [key for key, value in youtube_values.items() if not value]
    youtube_ready = not youtube_missing
    youtube_status = "warning" if youtube_dry_run else "ok" if youtube_ready else "error"
    youtube_detail = (
        "YOUTUBE_DRY_RUN=true; uploads use the local dry-run client."
        if youtube_dry_run
        else "YouTube OAuth settings ready."
        if youtube_ready
        else f"Missing YouTube OAuth settings: {', '.join(youtube_missing)}"
    )
    items.append(
        setup_item(
            "youtube_oauth",
            "YouTube OAuth",
            youtube_status,
            youtube_detail,
            required=not youtube_dry_run,
        )
    )

    tiktok_ready = bool(os.getenv("TIKTOK_SESSION_FILE") or os.getenv("TIKTOK_COOKIES_FILE"))
    items.append(
        setup_item(
            "tiktok_auth",
            "TikTok auth",
            "ok" if tiktok_ready else "warning",
            "TikTok auth configured." if tiktok_ready else "TikTok publishing is not automated until session/cookies are configured.",
            required=False,
        )
    )

    required_missing = [item["key"] for item in items if item["required"] and item["status"] == "error"]
    return ok(
        {
            "ok": not required_missing,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "items": items,
            "required_missing": required_missing,
        }
    )


def serialize(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    return value


def model_dict(model: Any) -> dict:
    return {column.name: serialize(getattr(model, column.name)) for column in model.__table__.columns}


def resolve_media_path(path_value: str | None) -> Path | None:
    if not path_value:
        return None
    raw = Path(path_value)
    candidates = [raw] if raw.is_absolute() else [Path.cwd() / raw, Path.cwd().parents[1] / raw]
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.exists() and resolved.is_file():
            return resolved
    return None


def media_type_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".webm":
        return "video/webm"
    if suffix == ".mov":
        return "video/quicktime"
    return "video/mp4"


def log_audit(db: Session, action: str, entity_type: str | None = None, entity_id: uuid.UUID | None = None, payload: dict | None = None) -> None:
    db.add(AuditLog(action=action, entity_type=entity_type, entity_id=entity_id, payload=payload or {}))


def ensure_source(db: Session, source_id: uuid.UUID | None, input_url: str | None = None) -> VideoSource | None:
    if source_id is None:
        return None
    source = db.get(VideoSource, source_id)
    if source is not None:
        return source
    source = VideoSource(
        id=source_id,
        source_url=input_url or f"manual:{source_id}",
        source_platform="manual",
        status="suggested",
    )
    db.add(source)
    db.flush()
    return source


def latest_risk_score(db: Session, source_id: uuid.UUID | None, fallback: int) -> int:
    risk_score = latest_risk_score_or_none(db, source_id)
    return risk_score if risk_score is not None else fallback


def latest_risk_score_or_none(db: Session, source_id: uuid.UUID | None) -> int | None:
    if source_id is None:
        return None
    risk = db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.source_id == source_id)
        .order_by(RiskAssessment.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return int(risk.risk_score) if risk and risk.risk_score is not None else None


def enforce_daily_job_limit(db: Session) -> None:
    max_jobs = int(os.getenv("MAX_JOBS_PER_USER_PER_DAY", "0"))
    if max_jobs <= 0:
        return
    since = datetime.now(timezone.utc) - timedelta(days=1)
    recent_jobs = db.execute(select(VideoJob).where(VideoJob.created_at >= since)).scalars().all()
    if len(recent_jobs) >= max_jobs:
        raise HTTPException(status_code=429, detail="daily_job_limit_exceeded")


def celery_broker_available() -> tuple[bool, str | None]:
    broker_url = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    if not broker_url.startswith("redis://") and not broker_url.startswith("rediss://"):
        return True, None
    try:
        import redis

        client = redis.Redis.from_url(broker_url, socket_connect_timeout=0.5, socket_timeout=0.5)
        client.ping()
        return True, None
    except Exception as exc:
        return False, f"redis_unavailable: {exc}"


def persist_series_insight(db: Session, series_id: uuid.UUID) -> SeriesInsight:
    insight = generate_series_insight(str(series_id))
    record = SeriesInsight(
        series_id=series_id,
        series_score=insight.series_score,
        series_health=insight.series_health,
        vn_trend=insight.vn_trend,
        insights=insight.insights,
        recommendation=insight.recommendation,
        raw_data=insight.raw_data,
    )
    db.add(record)
    tracker = db.get(SeriesTracker, series_id)
    if tracker is not None:
        tracker.series_score = insight.series_score
        tracker.series_health = insight.series_health
        tracker.last_checked_at = datetime.now(timezone.utc)
        tracker.next_check_at = tracker.last_checked_at + timedelta(hours=int(tracker.check_interval_hours or 12))
    db.commit()
    db.refresh(record)
    return record


@app.post("/jobs")
def create_job(payload: CreateJobRequest, db: Session = Depends(get_db)) -> dict:
    enforce_daily_job_limit(db)
    if payload.source_id is not None:
        risk_from_db = latest_risk_score_or_none(db, payload.source_id)
        if risk_from_db is None:
            raise HTTPException(status_code=400, detail="risk_check_required")
        risk_score = risk_from_db
    else:
        risk_score = payload.risk_score
    if risk_score >= 9:
        raise HTTPException(status_code=400, detail="risk_blocked")
    if risk_score >= 6 and (not payload.risk_acknowledged or not payload.risk_reason or len(payload.risk_reason) < 20):
        raise HTTPException(status_code=400, detail="risk_acknowledgement_required")

    ensure_source(db, payload.source_id, payload.input_url)
    job = VideoJob(
        source_id=payload.source_id,
        input_url=payload.input_url,
        mode=payload.mode,
        tts_voice=payload.tts_voice,
        voiceover_mode=payload.voiceover_mode,
        transcript_source=payload.transcript_source,
        original_volume=payload.original_volume,
        dubbed_volume=payload.dubbed_volume,
        bgm_volume=payload.bgm_volume,
        platform_targets=payload.platform_targets,
        auto_split=payload.auto_split,
        status="pending",
        current_step="queued",
        progress_percent=0,
    )
    db.add(job)
    db.flush()
    if risk_score >= 6:
        log_audit(db, "risk_acknowledged", "video_job", job.id, {"risk_score": risk_score, "reason": payload.risk_reason})
    log_audit(db, "job_created", "video_job", job.id, {"risk_score": risk_score, "source_id": str(payload.source_id) if payload.source_id else None})
    db.commit()
    db.refresh(job)
    set_job_progress(str(job.id), "queued", 0)

    task_id: str | None = None
    if payload.input_url:
        queue_ready, queue_error = celery_broker_available()
        if not queue_ready:
            job.status = "blocked"
            job.current_step = "queue"
            job.error_code = "QUEUE_UNAVAILABLE"
            job.error_message = queue_error
            db.commit()
        else:
            try:
                from tasks.dubbing_tasks import build_dubbing_chain

                output_dir = Path("storage") / "processing" / str(job.id)
                async_result = build_dubbing_chain(
                    str(job.id),
                    payload.input_url,
                    str(output_dir),
                    transcript_source=payload.transcript_source,
                    original_volume=payload.original_volume,
                    dubbed_volume=payload.dubbed_volume,
                    bgm_volume=payload.bgm_volume,
                ).apply_async()
                task_id = async_result.id
                job.worker_id = task_id
                job.status = "queued"
                db.commit()
            except Exception as exc:
                job.status = "blocked"
                job.current_step = "queue"
                job.error_code = "QUEUE_UNAVAILABLE"
                job.error_message = f"queue_unavailable: {exc}"
                db.commit()

    return ok(model_dict(job), {"task_id": task_id})


@app.post("/sources/search")
def search_video_sources(payload: SourceSearchRequest, db: Session = Depends(get_db)) -> dict:
    results = search_sources(
        niche=payload.niche,
        content_type=payload.content_type,
        platform=payload.platform,
        max_risk=payload.max_risk,
        exclude_music=payload.exclude_music,
    )
    sources: list[VideoSource] = []
    for result in results:
        existing = db.execute(select(VideoSource).where(VideoSource.source_url == result.source_url)).scalar_one_or_none()
        if existing:
            if latest_risk_score_or_none(db, existing.id) is None:
                db.add(
                    RiskAssessment(
                        source_id=existing.id,
                        risk_score=result.risk_score,
                        risk_level="low" if result.risk_score < 6 else "medium" if result.risk_score < 9 else "high",
                        music_detected=result.has_music,
                        flags={"items": []},
                        recommendation="allow" if result.risk_score < 6 else "review" if result.risk_score < 9 else "block",
                        explanation=result.suggested_treatment_reason,
                        requires_manual_review=result.risk_score >= 6,
                    )
                )
            sources.append(existing)
            continue
        source = VideoSource(
            source_url=result.source_url,
            source_platform=result.platform,
            content_type=result.content_type,
            topic=result.title,
            niche=payload.niche,
            summary=result.description,
            has_music=result.has_music,
            viral_score=min(10, max(0, round(result.final_score))),
            vietnam_fit_score=min(10, max(0, round(result.final_score))),
            localization_ease=8 if not result.has_music else 4,
            final_score=result.final_score,
            suggested_treatment=result.suggested_treatment,
            title_ideas=[result.title],
            status="suggested",
        )
        db.add(source)
        db.flush()
        db.add(
            RiskAssessment(
                source_id=source.id,
                risk_score=result.risk_score,
                risk_level="low" if result.risk_score < 6 else "medium" if result.risk_score < 9 else "high",
                music_detected=result.has_music,
                flags={"items": []},
                recommendation="allow" if result.risk_score < 6 else "review" if result.risk_score < 9 else "block",
                explanation=result.suggested_treatment_reason,
                requires_manual_review=result.risk_score >= 6,
            )
        )
        sources.append(source)
    log_audit(db, "source_search", "video_source", None, payload.model_dump())
    db.commit()
    return ok([model_dict(source) for source in sources])


@app.get("/sources")
def list_sources(db: Session = Depends(get_db)) -> dict:
    sources = db.execute(select(VideoSource).order_by(VideoSource.created_at.desc())).scalars().all()
    return ok([model_dict(source) for source in sources])


@app.get("/sources/{source_id}")
def get_source(source_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    source = db.get(VideoSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="source_not_found")
    return ok(model_dict(source))


@app.post("/sources/{source_id}/approve")
def approve_source(source_id: uuid.UUID, payload: SourceApproveRequest, db: Session = Depends(get_db)) -> dict:
    source = db.get(VideoSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="source_not_found")
    latest_risk = latest_risk_score_or_none(db, source_id)
    if latest_risk is None:
        raise HTTPException(status_code=400, detail="risk_check_required")
    if latest_risk >= 9:
        raise HTTPException(status_code=400, detail="risk_blocked")
    if latest_risk >= 6 and (not payload.acknowledged or not payload.reason or len(payload.reason) < 20):
        raise HTTPException(status_code=400, detail="risk_acknowledgement_required")
    source.status = "approved"
    log_audit(
        db,
        "source_approved",
        "video_source",
        source.id,
        {"risk_score": latest_risk, "reason": payload.reason},
    )
    db.commit()
    db.refresh(source)
    return ok(model_dict(source))


@app.get("/jobs")
def list_jobs(db: Session = Depends(get_db)) -> dict:
    jobs = db.execute(select(VideoJob).order_by(VideoJob.created_at.desc())).scalars().all()
    return ok([model_dict(job) | {"progress": get_job_progress(str(job.id))} for job in jobs])


@app.get("/jobs/{job_id}")
def get_job(job_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    job = db.get(VideoJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job_not_found")
    progress = get_job_progress(str(job_id))
    return ok(model_dict(job) | {"progress": progress})


@app.delete("/jobs/{job_id}")
def cancel_job(job_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    job = db.get(VideoJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job_not_found")
    if job.worker_id:
        try:
            from worker import celery_app

            celery_app.control.revoke(job.worker_id, terminate=True)
        except Exception:
            pass
    job.status = "cancelled"
    job.current_step = "cancelled"
    db.commit()
    set_job_progress(str(job_id), "cancelled", int(job.progress_percent or 0))
    return ok(model_dict(job))


@app.get("/jobs/{job_id}/transcript")
def get_transcript(job_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from pipeline.translate import TranslationSegment, translation_review_reasons

    def with_review_flags(item: dict) -> dict:
        translation = TranslationSegment(
            index=int(item.get("segment_index", 0)),
            text_zh=str(item.get("text_zh") or ""),
            text_vi=str(item.get("text_vi") or ""),
        )
        reasons = translation_review_reasons(translation)
        return item | {"needs_review": bool(reasons), "review_reasons": reasons}

    segments = db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.job_id == job_id)
        .order_by(TranscriptSegment.segment_index.asc())
    ).scalars().all()
    if segments:
        return ok([with_review_flags(model_dict(segment)) for segment in segments])

    work_dir = Path("storage") / "processing" / str(job_id)
    transcript_path = work_dir / "transcript_segments.json"
    translations_path = work_dir / "translations.json"
    if not transcript_path.exists():
        return ok([])
    transcript_items = json.loads(transcript_path.read_text(encoding="utf-8"))
    translation_items = []
    if translations_path.exists():
        translation_items = json.loads(translations_path.read_text(encoding="utf-8"))
    translation_by_index = {int(item.get("index", -1)): item for item in translation_items}
    return ok(
        [
            with_review_flags(
                {
                    "id": None,
                    "job_id": str(job_id),
                    "segment_index": int(item.get("index", offset)),
                    "start_time": item.get("start"),
                    "end_time": item.get("end"),
                    "text_zh": item.get("text_zh"),
                    "text_vi": translation_by_index.get(int(item.get("index", offset)), {}).get("text_vi"),
                    "asr_confidence": item.get("confidence"),
                    "is_edited": False,
                }
            )
            for offset, item in enumerate(transcript_items)
        ]
    )


@app.patch("/jobs/{job_id}/transcript/{seg_id}")
def update_transcript(job_id: uuid.UUID, seg_id: uuid.UUID, payload: TranscriptUpdate, db: Session = Depends(get_db)) -> dict:
    segment = db.get(TranscriptSegment, seg_id)
    if segment is None or segment.job_id != job_id:
        raise HTTPException(status_code=404, detail="segment_not_found")
    segment.text_vi = payload.text_vi
    segment.is_edited = True
    db.commit()
    db.refresh(segment)
    return ok(model_dict(segment))


@app.post("/risk-check")
def risk_check(payload: RiskCheckRequest, db: Session = Depends(get_db)) -> dict:
    ensure_source(db, payload.source_id)
    result = run_risk_check(payload.model_dump())
    assessment = RiskAssessment(
        source_id=payload.source_id,
        risk_score=result.risk_score,
        risk_level=result.risk_level,
        music_detected="copyrighted_music_suspected" in result.flags,
        flags={"items": result.flags},
        recommendation=result.recommendation,
        explanation=result.explanation,
        requires_manual_review=result.risk_score >= 6,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return ok(model_dict(assessment) | {"status": result.status})


@app.get("/risk-check/{source_id}")
def get_risk_check(source_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    assessment = db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.source_id == source_id)
        .order_by(RiskAssessment.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return ok(model_dict(assessment) if assessment else None)


@app.post("/series")
def create_series(payload: SeriesCreateRequest, db: Session = Depends(get_db)) -> dict:
    tracker = SeriesTracker(
        series_name=payload.series_name,
        series_type=payload.series_type,
        cn_channel_url=payload.cn_channel_url,
        track_keywords=payload.track_keywords,
        check_interval_hours=payload.check_interval_hours,
        auto_create_job=payload.auto_create_job,
        status="active",
        next_check_at=datetime.now(timezone.utc) + timedelta(hours=payload.check_interval_hours),
    )
    db.add(tracker)
    db.commit()
    db.refresh(tracker)
    return ok(model_dict(tracker))


@app.get("/series")
def list_series(db: Session = Depends(get_db)) -> dict:
    trackers = db.execute(select(SeriesTracker).order_by(SeriesTracker.created_at.desc())).scalars().all()
    return ok([model_dict(tracker) for tracker in trackers])


@app.get("/series/{series_id}")
def get_series(series_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    tracker = db.get(SeriesTracker, series_id)
    if tracker is None:
        raise HTTPException(status_code=404, detail="series_not_found")
    return ok(model_dict(tracker))


@app.patch("/series/{series_id}/status")
def update_series_status(series_id: uuid.UUID, payload: SeriesStatusUpdate, db: Session = Depends(get_db)) -> dict:
    tracker = db.get(SeriesTracker, series_id)
    if tracker is None:
        raise HTTPException(status_code=404, detail="series_not_found")
    tracker.status = payload.status
    db.commit()
    db.refresh(tracker)
    return ok(model_dict(tracker))


@app.post("/series/{series_id}/check-now")
def check_series_now(series_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    if db.get(SeriesTracker, series_id) is None:
        raise HTTPException(status_code=404, detail="series_not_found")
    return ok(model_dict(persist_series_insight(db, series_id)))


@app.get("/series/{series_id}/episodes")
def get_series_episodes(series_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    episodes = db.execute(
        select(SeriesEpisode)
        .where(SeriesEpisode.series_id == series_id)
        .order_by(SeriesEpisode.episode_number.asc())
    ).scalars().all()
    return ok([model_dict(episode) for episode in episodes])


@app.post("/series/{series_id}/episodes/{ep_id}/confirm")
def confirm_episode(series_id: uuid.UUID, ep_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    episode = db.get(SeriesEpisode, ep_id)
    if episode is None or episode.series_id != series_id:
        raise HTTPException(status_code=404, detail="episode_not_found")
    episode.needs_confirmation = False
    episode.status = "confirmed"
    episode.confirmed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(episode)
    return ok(model_dict(episode))


@app.get("/series/{series_id}/insights/latest")
def get_latest_insight(series_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    if db.get(SeriesTracker, series_id) is None:
        raise HTTPException(status_code=404, detail="series_not_found")
    insight = db.execute(
        select(SeriesInsight)
        .where(SeriesInsight.series_id == series_id)
        .order_by(SeriesInsight.generated_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if insight is None:
        insight = persist_series_insight(db, series_id)
    return ok(model_dict(insight))


@app.get("/output-videos/{output_id}")
def get_output_video(output_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    output = db.get(OutputVideo, output_id)
    if output is None:
        raise HTTPException(status_code=404, detail="output_video_not_found")
    latest_record = db.execute(
        select(PublishRecord)
        .where(PublishRecord.output_video_id == output_id)
        .order_by(PublishRecord.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    data = model_dict(output)
    if latest_record is not None:
        data["latest_publish_record"] = model_dict(latest_record)
    media_path = resolve_media_path(output.output_path)
    data["preview_ready"] = media_path is not None
    data["preview_url"] = f"/output-videos/{output_id}/stream" if media_path is not None else None
    return ok(data)


@app.get("/output-videos/{output_id}/stream")
def stream_output_video(output_id: uuid.UUID, db: Session = Depends(get_db)) -> FileResponse:
    output = db.get(OutputVideo, output_id)
    if output is None:
        raise HTTPException(status_code=404, detail="output_video_not_found")
    media_path = resolve_media_path(output.output_path)
    if media_path is None:
        raise HTTPException(status_code=404, detail="output_file_not_found")
    return FileResponse(media_path, media_type=media_type_for_path(media_path), filename=media_path.name)


@app.patch("/output-videos/{output_id}/metadata")
def update_output_metadata(output_id: uuid.UUID, payload: OutputMetadataUpdate, db: Session = Depends(get_db)) -> dict:
    output = db.get(OutputVideo, output_id)
    if output is None:
        output = OutputVideo(id=output_id, upload_status="pending")
        db.add(output)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(output, field, value)
    output.metadata_edited = True
    db.commit()
    db.refresh(output)
    return ok(model_dict(output))


@app.post("/output-videos/{output_id}/approve")
def approve_output_video(output_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    output = db.get(OutputVideo, output_id)
    if output is None:
        output = OutputVideo(id=output_id, upload_status="pending")
        db.add(output)
    output.upload_status = "approved"
    log_audit(db, "output_approved", "output_video", output_id)
    db.commit()
    db.refresh(output)
    return ok(model_dict(output))


@app.post("/output-videos/{output_id}/upload")
def upload_output_video(output_id: uuid.UUID, payload: OutputUploadRequest, db: Session = Depends(get_db)) -> dict:
    output = db.get(OutputVideo, output_id)
    if output is None or output.upload_status != "approved":
        raise HTTPException(status_code=400, detail="output_approval_required")
    if payload.platform == "tiktok":
        return ok(tiktok_file_ready_notification(str(output_id), Path(output.output_path or f"storage/output/{output_id}/final.mp4")))

    result = upload_to_youtube(
        str(output_id),
        {
            "title": output.title or "CN2VN Video",
            "description": output.description or "",
            "tags": output.hashtags or [],
        },
        privacy=payload.privacy,
        file_path=output.output_path,
        db=db,
    )
    return ok(result.__dict__)


@app.post("/output-videos/{output_id}/publish")
def publish_output_video(output_id: uuid.UUID, payload: OutputPublishRequest, db: Session = Depends(get_db)) -> dict:
    if not payload.confirm_reviewed:
        raise HTTPException(status_code=400, detail="confirm_reviewed_required")
    output = db.get(OutputVideo, output_id)
    if output is None or output.upload_status != "uploaded_private":
        raise HTTPException(status_code=400, detail="upload_private_required")
    record = db.execute(
        select(PublishRecord)
        .where(PublishRecord.output_video_id == output_id, PublishRecord.platform == payload.platform)
        .order_by(PublishRecord.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if record is None or not record.platform_video_id:
        raise HTTPException(status_code=400, detail="publish_record_missing")
    result = publish_youtube(
        record.platform_video_id,
        privacy="public",
        confirm_reviewed=payload.confirm_reviewed,
        db=db,
        output_video_id=str(output_id),
    )
    log_audit(
        db,
        "video_published",
        "output_video",
        output_id,
        {"platform": payload.platform, "platform_video_id": result.platform_video_id},
    )
    db.commit()
    return ok(result.__dict__)


@app.get("/metrics")
def metrics() -> str:
    return prometheus_text()
