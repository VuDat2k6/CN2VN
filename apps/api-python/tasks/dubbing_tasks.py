from __future__ import annotations

import logging
import os
import json
from pathlib import Path
from uuid import UUID

from tasks.progress import set_job_progress
from worker import celery_app

logger = logging.getLogger(__name__)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _optional_existing_path(raw_path: str | None, default_path: Path | None = None) -> Path | None:
    candidate = Path(raw_path) if raw_path else default_path
    if candidate is None:
        return None
    return candidate if candidate.exists() and candidate.stat().st_size > 0 else None


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _exception_message(exc: Exception) -> str:
    message = str(exc).strip()
    return message or exc.__class__.__name__


def _clamp_volume(value: float | None, default: float, minimum: float = 0.0, maximum: float = 2.0) -> float:
    if value is None:
        value = default
    return max(minimum, min(maximum, float(value)))


def _channel_logo_path() -> Path | None:
    configured = os.getenv("CN2VN_CHANNEL_LOGO_PATH", "").strip()
    if configured:
        return _optional_existing_path(configured)
    if _env_bool("CN2VN_USE_DEFAULT_CHANNEL_LOGO"):
        return _optional_existing_path(None, _repo_root() / "assets" / "logo.png")
    return None


def _should_tts_for_transcript(payload: dict) -> bool:
    used_source = str(payload.get("transcript_source_used") or payload.get("transcript_source_requested") or "").strip().lower()
    if used_source == "ocr" and not _env_bool("CN2VN_TTS_FOR_OCR", False):
        return False
    return True


def _tts_timing_mode(payload: dict) -> str:
    used_source = str(payload.get("transcript_source_used") or payload.get("transcript_source_requested") or "").strip().lower()
    if used_source == "ocr":
        return os.getenv("CN2VN_OCR_TTS_TIMING_MODE", "relaxed").strip().lower()
    return os.getenv("CN2VN_TTS_TIMING_MODE", "fixed").strip().lower()


def _write_silent_canvas(segments: list, output_path: Path) -> Path:
    from pydub import AudioSegment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(round(segment.end * 1000) for segment in segments) if segments else 100
    AudioSegment.silent(duration=max(100, duration_ms)).export(output_path, format="wav")
    return output_path


def _persist_transcript_segments(job_id: str, segments: list, translations: list | None = None) -> None:
    from sqlalchemy import delete

    from database import SessionLocal
    from models import TranscriptSegment

    translation_by_index = {translation.index: translation for translation in translations or []}
    with SessionLocal() as db:
        db.execute(delete(TranscriptSegment).where(TranscriptSegment.job_id == UUID(job_id)))
        for segment in segments:
            translation = translation_by_index.get(segment.index)
            db.add(
                TranscriptSegment(
                    job_id=UUID(job_id),
                    segment_index=segment.index,
                    start_time=segment.start,
                    end_time=segment.end,
                    text_zh=segment.text_zh,
                    text_vi=translation.text_vi if translation else None,
                    asr_confidence=segment.confidence,
                )
            )
        db.commit()


def _apply_transcript_edits(job_id: str, translations: list):
    from database import SessionLocal
    from models import TranscriptSegment
    from pipeline.translate import TranslationSegment

    with SessionLocal() as db:
        rows = (
            db.query(TranscriptSegment)
            .filter(TranscriptSegment.job_id == UUID(job_id), TranscriptSegment.is_edited.is_(True))
            .all()
        )
        edited_by_index = {
            int(row.segment_index): str(row.text_vi or "").strip()
            for row in rows
            if str(row.text_vi or "").strip()
        }
    if not edited_by_index:
        return translations
    return [
        TranslationSegment(
            index=translation.index,
            text_zh=translation.text_zh,
            text_vi=edited_by_index.get(translation.index, translation.text_vi),
        )
        for translation in translations
    ]


def update_job_state(job_id: str, step: str, percent: int, status: str = "processing", error: str | None = None) -> None:
    set_job_progress(job_id, step, percent)
    try:
        from database import SessionLocal
        from models import VideoJob

        with SessionLocal() as db:
            job = db.get(VideoJob, UUID(job_id))
            if job is None:
                return
            job.current_step = step
            job.progress_percent = percent
            job.status = status
            if error:
                job.error_message = error
                job.error_code = f"{step.upper()}_FAILED"
                logger.error("Job thất bại job_id=%s bước=%s lỗi=%s", job_id, step, error)
            elif status in {"started", "processing", "success"}:
                job.error_message = None
                job.error_code = None
            db.commit()
    except Exception:
        return


def record_output_video(job_id: str, final_path: Path) -> None:
    from database import SessionLocal
    from models import OutputVideo

    job_uuid = UUID(job_id)
    file_size_mb = round(final_path.stat().st_size / (1024 * 1024), 2) if final_path.exists() else None
    with SessionLocal() as db:
        output = db.get(OutputVideo, job_uuid)
        if output is None:
            output = OutputVideo(id=job_uuid, job_id=job_uuid, upload_status="pending")
            db.add(output)
        output.job_id = job_uuid
        output.output_path = str(final_path)
        output.file_size_mb = file_size_mb
        output.part_number = 1
        output.total_parts = 1
        db.commit()


@celery_app.task(bind=True, max_retries=3)
def download_task(self, job_id: str, url: str, output_dir: str) -> dict:
    """Retry strategy: Celery retries transient downloader failures up to 3 times."""
    try:
        update_job_state(job_id, "download", 10, "started")
        from pipeline.download import download_video

        result = download_video(url, Path(output_dir))
        update_job_state(job_id, "download", 20)
        return {"video_path": str(result.video_path), "audio_path": str(result.audio_path)}
    except Exception as exc:
        update_job_state(job_id, "download", 10, "failed", _exception_message(exc))
        if self.request.retries >= self.max_retries:
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries)


@celery_app.task(bind=True, max_retries=3)
def asr_task(self, payload: dict, job_id: str, transcript_source: str = "hybrid") -> dict:
    """Retry strategy: transcript extraction failures retry with exponential backoff."""
    try:
        update_job_state(job_id, "asr", 35)
        from pipeline.asr import transcribe
        from pipeline.ocr import OCRUnavailableError, extract_ocr_segments
        from pipeline.transcript_source import choose_best_transcript, normalize_transcript_source

        requested_source = normalize_transcript_source(transcript_source)
        asr_segments = transcribe(Path(payload["audio_path"])) if requested_source in {"asr", "hybrid"} else []
        ocr_segments = []
        warning = None
        if requested_source in {"ocr", "hybrid"}:
            try:
                ocr_segments = extract_ocr_segments(Path(payload["video_path"]), Path(payload["video_path"]).parent / "ocr")
            except OCRUnavailableError as exc:
                if requested_source == "ocr":
                    raise
                warning = str(exc)
            except Exception as exc:
                if requested_source == "ocr":
                    raise
                warning = f"ocr_fallback:{exc}"

        choice = choose_best_transcript(
            asr_segments,
            ocr_segments,
            requested_source=requested_source,
            ocr_margin=_env_float("CN2VN_HYBRID_OCR_MARGIN", 0.0),
            warning=warning,
        )
        if not choice.segments:
            raise ValueError(f"transcript_source_empty:{requested_source}")
        work_dir = Path(payload["video_path"]).parent
        payload["segments"] = [segment.__dict__ for segment in choice.segments]
        payload["transcript_source_requested"] = choice.requested_source
        payload["transcript_source_used"] = choice.used_source
        payload["asr_confidence"] = choice.asr_confidence
        payload["ocr_confidence"] = choice.ocr_confidence
        payload["transcript_warning"] = choice.warning
        (work_dir / "transcript_segments.json").write_text(
            json.dumps(payload["segments"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (work_dir / "transcript_choice.json").write_text(
            json.dumps(
                {
                    "requested_source": choice.requested_source,
                    "used_source": choice.used_source,
                    "asr_confidence": choice.asr_confidence,
                    "ocr_confidence": choice.ocr_confidence,
                    "warning": choice.warning,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        _persist_transcript_segments(job_id, choice.segments)
        return payload
    except Exception as exc:
        update_job_state(job_id, "asr", 35, "failed", _exception_message(exc))
        if self.request.retries >= self.max_retries:
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries)


@celery_app.task(bind=True, max_retries=3)
def translate_task(
    self,
    payload: dict,
    job_id: str,
    provider: str = "ollama",
    batch_size: int | None = None,
) -> dict:
    """Retry strategy: LLM translation retries transient local/API errors."""
    try:
        import asyncio

        update_job_state(job_id, "translate", 50)
        from pipeline.asr import ASRSegment
        from pipeline.translate import TranslationSegment, translate_segments

        segments = [ASRSegment(**segment) for segment in payload["segments"]]
        resolved_batch_size = batch_size or _env_int("CN2VN_TRANSLATE_BATCH_SIZE", 20)

        def on_translate_progress(event: dict) -> None:
            total_batches = max(1, int(event.get("total_batches") or 1))
            batch_number = max(1, int(event.get("batch_number") or 1))
            completed_batches = int(event.get("completed_batches") or 0)
            if event.get("event") == "batch_done":
                completed_batches = batch_number
            percent = min(74, 50 + round((completed_batches / total_batches) * 24))
            update_job_state(job_id, f"translate {min(batch_number, total_batches)}/{total_batches}", percent)

        payload["translations"] = [
            item.__dict__
            for item in asyncio.run(
                translate_segments(
                    segments,
                    provider=provider,
                    batch_size=resolved_batch_size,
                    progress_callback=on_translate_progress,
                )
            )
        ]
        translations = [TranslationSegment(**item) for item in payload["translations"]]
        work_dir = Path(payload["video_path"]).parent
        (work_dir / "translations.json").write_text(
            json.dumps(payload["translations"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        _persist_transcript_segments(job_id, segments, translations)
        return payload
    except Exception as exc:
        update_job_state(job_id, "translate", 50, "failed", _exception_message(exc))
        if self.request.retries >= self.max_retries:
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries)


@celery_app.task(bind=True, max_retries=3)
def tts_sync_task(
    self,
    payload: dict,
    job_id: str,
    voice: str | None = None,
    original_volume: float | None = None,
    dubbed_volume: float | None = None,
) -> dict:
    """Retry strategy: edge-tts/sync failures retry with exponential backoff."""
    try:
        import asyncio

        update_job_state(job_id, "tts_sync", 75)
        from pipeline.asr import ASRSegment
        from pipeline.background import prepare_background_audio
        from pipeline.subtitles import write_srt
        from pipeline.sync import build_audio_canvas, mix_voiceover, sync_tts_segments
        from pipeline.translate import TranslationSegment
        from pipeline.tts import synthesize_segments

        work_dir = Path(payload["audio_path"]).parent
        segments = [ASRSegment(**segment) for segment in payload["segments"]]
        translations = [TranslationSegment(**item) for item in payload["translations"]]
        translations = _apply_transcript_edits(job_id, translations)
        payload["translations"] = [translation.__dict__ for translation in translations]
        original_volume_value = _clamp_volume(original_volume, _env_float("CN2VN_ORIGINAL_VOLUME", 0.15), maximum=1.5)
        dubbed_volume_value = _clamp_volume(dubbed_volume, _env_float("CN2VN_DUBBED_VOLUME", 1.0), maximum=2.0)
        if _should_tts_for_transcript(payload):
            timing_mode = _tts_timing_mode(payload)
            tts_segments = asyncio.run(
                synthesize_segments(
                    translations,
                    work_dir / "tts_raw",
                    voice=voice or os.getenv("TTS_DEFAULT_VOICE", "vi-VN-HoaiMyNeural"),
                    timing_segments=segments,
                    fit_to_timing=timing_mode == "fixed",
                )
            )
            synced = sync_tts_segments(
                tts_segments,
                segments,
                work_dir / "tts_synced",
                timing_mode=timing_mode,
                max_lag_ms=_env_int("CN2VN_OCR_TTS_MAX_LAG_MS", 600),
                max_speed_factor=_env_float("CN2VN_OCR_TTS_MAX_SPEED", 1.4),
                gap_ms=_env_int("CN2VN_OCR_TTS_GAP_MS", 80),
            )
            canvas = build_audio_canvas(synced, segments, work_dir / "dubbed_canvas.wav")
            payload["tts_mode"] = "voiceover"
            payload["tts_timing_mode"] = timing_mode
            background = prepare_background_audio(
                Path(payload["audio_path"]),
                work_dir / "background",
                mode=os.getenv("CN2VN_BG_MODE", "duck"),
                duck_volume=original_volume_value,
            )
            mixed = mix_voiceover(
                background.background_path,
                canvas,
                work_dir / "mixed_voiceover.wav",
                original_volume=1.0,
                dubbed_volume=dubbed_volume_value,
            )
            payload["voiceover_audio_path"] = str(mixed)
            payload["background_mode"] = background.mode
            payload["background_warning"] = background.warning
        else:
            logger.info("Nguồn transcript là OCR; bỏ qua TTS và chỉ ghi phụ đề dịch.")
            payload["tts_mode"] = "subtitle_only"
            payload["voiceover_audio_path"] = None
            payload["background_mode"] = "original"
            payload["background_warning"] = None
        subtitles = write_srt(segments, translations, work_dir / "subtitles.vi.srt")
        payload["subtitle_path"] = str(subtitles)
        payload["original_volume"] = original_volume_value
        payload["dubbed_volume"] = dubbed_volume_value
        return payload
    except Exception as exc:
        update_job_state(job_id, "tts_sync", 75, "failed", _exception_message(exc))
        if self.request.retries >= self.max_retries:
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries)


@celery_app.task(bind=True, max_retries=3)
def transform_task(self, payload: dict, job_id: str, output_path: str, bgm_volume: float | None = None) -> dict:
    """Retry strategy: FFmpeg transform errors retry before marking job failed."""
    try:
        update_job_state(job_id, "transform", 90)
        from pipeline.transform import TransformOptions, apply_standard_transform

        final_path = apply_standard_transform(
            Path(payload["video_path"]),
            Path(output_path),
            TransformOptions(
                logo_path=_channel_logo_path(),
                logo_position=os.getenv("CN2VN_CHANNEL_LOGO_POSITION", "content_top_right"),
                logo_size=_env_int("CN2VN_CHANNEL_LOGO_SIZE", 80),
                channel_text=os.getenv("CN2VN_CHANNEL_TEXT", "G\\u00f3c Ti\\u1ec7m Hoa").strip() or None,
                channel_text_position=os.getenv("CN2VN_CHANNEL_TEXT_POSITION", "content_top_right"),
                channel_text_font_file=_optional_existing_path(os.getenv("CN2VN_CHANNEL_TEXT_FONT_FILE"), Path("C:/Windows/Fonts/segoeuib.ttf")),
                channel_text_font_size=_env_int("CN2VN_CHANNEL_TEXT_FONT_SIZE", 24),
                channel_text_font_color=os.getenv("CN2VN_CHANNEL_TEXT_FONT_COLOR", "white@0.90"),
                channel_text_box_color=os.getenv("CN2VN_CHANNEL_TEXT_BOX_COLOR", "black@0.20"),
                channel_text_box_border_width=_env_int("CN2VN_CHANNEL_TEXT_BOX_BORDER_WIDTH", 6),
                channel_text_shadow_color=os.getenv("CN2VN_CHANNEL_TEXT_SHADOW_COLOR", "black@0.35"),
                channel_text_shadow_x=_env_int("CN2VN_CHANNEL_TEXT_SHADOW_X", 1),
                channel_text_shadow_y=_env_int("CN2VN_CHANNEL_TEXT_SHADOW_Y", 1),
                voiceover_audio_path=Path(payload["voiceover_audio_path"]) if payload.get("voiceover_audio_path") else None,
                bgm_path=_optional_existing_path(os.getenv("CN2VN_BGM_PATH"), _repo_root() / "assets" / "bgm_free.mp3"),
                bgm_volume=_clamp_volume(bgm_volume, _env_float("CN2VN_BGM_VOLUME", 0.08), maximum=1.0),
                subtitle_path=Path(payload["subtitle_path"]) if payload.get("subtitle_path") else None,
                source_subtitle_blur=_env_bool("CN2VN_BLUR_SOURCE_SUBTITLE", True),
                source_subtitle_blur_ratio=_env_float("CN2VN_SOURCE_SUBTITLE_BLUR_RATIO", 0.12),
                source_subtitle_blur_strength=_env_int("CN2VN_SOURCE_SUBTITLE_BLUR_STRENGTH", 10),
                source_subtitle_dim_color=os.getenv("CN2VN_SOURCE_SUBTITLE_DIM_COLOR", "black@0.12"),
                watermark_box=os.getenv("CN2VN_WATERMARK_BOX") if _env_bool("CN2VN_REMOVE_SOURCE_WATERMARK") else None,
                watermark_mode=os.getenv("CN2VN_WATERMARK_MODE", "delogo"),
                watermark_cover_color=os.getenv("CN2VN_WATERMARK_COVER_COLOR", "black@1"),
            ),
        )
        record_output_video(job_id, final_path)
        update_job_state(job_id, "completed", 100, "success")
        payload["final_path"] = str(final_path)
        payload["bgm_volume"] = _clamp_volume(bgm_volume, _env_float("CN2VN_BGM_VOLUME", 0.08), maximum=1.0)
        return payload
    except Exception as exc:
        update_job_state(job_id, "transform", 90, "failed", _exception_message(exc))
        if self.request.retries >= self.max_retries:
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries)


def build_dubbing_chain(
    job_id: str,
    url: str,
    output_dir: str,
    transcript_source: str = "hybrid",
    batch_size: int | None = None,
    original_volume: float | None = None,
    dubbed_volume: float | None = None,
    bgm_volume: float | None = None,
):
    final_path = str(Path(output_dir) / "final.mp4")
    provider = os.getenv("LLM_PROVIDER", "ollama")
    return (
        download_task.s(job_id, url, output_dir)
        | asr_task.s(job_id, transcript_source)
        | translate_task.s(job_id, provider=provider, batch_size=batch_size)
        | tts_sync_task.s(job_id, None, original_volume, dubbed_volume)
        | transform_task.s(job_id, final_path, bgm_volume)
    )
