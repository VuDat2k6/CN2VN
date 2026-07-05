from pathlib import Path
from uuid import UUID

from database import SessionLocal, init_db
from models import OutputVideo, TranscriptSegment, VideoJob
from pipeline.asr import ASRSegment
from pipeline.translate import TranslationSegment
from tasks.dubbing_tasks import (
    _apply_transcript_edits,
    _clamp_volume,
    _env_float,
    _env_int,
    _persist_transcript_segments,
    _should_tts_for_transcript,
    record_output_video,
)


def test_env_int_reads_configured_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_INT", "24")

    assert _env_int("CN2VN_TEST_INT", 12) == 24


def test_env_int_falls_back_for_invalid_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_INT", "bad")

    assert _env_int("CN2VN_TEST_INT", 12) == 12


def test_env_float_reads_configured_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_FLOAT", "0.35")

    assert _env_float("CN2VN_TEST_FLOAT", 0.15) == 0.35


def test_clamp_volume_bounds_values() -> None:
    assert _clamp_volume(None, 0.15, maximum=1.0) == 0.15
    assert _clamp_volume(-1.0, 0.15, maximum=1.0) == 0.0
    assert _clamp_volume(3.0, 0.15, maximum=1.0) == 1.0


def test_ocr_transcript_skips_tts_by_default(monkeypatch) -> None:
    monkeypatch.delenv("CN2VN_TTS_FOR_OCR", raising=False)

    assert not _should_tts_for_transcript({"transcript_source_used": "ocr"})
    assert _should_tts_for_transcript({"transcript_source_used": "asr"})


def test_ocr_transcript_can_enable_tts(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TTS_FOR_OCR", "true")

    assert _should_tts_for_transcript({"transcript_source_used": "ocr"})


def test_record_output_video_uses_job_id_as_output_id(tmp_path: Path) -> None:
    init_db()
    final_path = tmp_path / "final.mp4"
    final_path.write_bytes(b"video")

    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)

    record_output_video(job_id, final_path)

    with SessionLocal() as db:
        output = db.get(OutputVideo, UUID(job_id))
        assert output is not None
        assert str(output.job_id) == job_id
        assert output.output_path == str(final_path)
        assert output.file_size_mb == 0.0


def test_persist_transcript_segments_writes_original_and_translation() -> None:
    init_db()
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)

    segments = [ASRSegment(index=0, start=1.0, end=2.0, text_zh="你好", confidence=0.9)]
    translations = [TranslationSegment(index=0, text_zh="你好", text_vi="Xin chào")]

    _persist_transcript_segments(job_id, segments)
    _persist_transcript_segments(job_id, segments, translations)

    with SessionLocal() as db:
        saved = db.query(TranscriptSegment).filter(TranscriptSegment.job_id == UUID(job_id)).one()
        assert saved.segment_index == 0
        assert saved.text_zh == "你好"
        assert saved.text_vi == "Xin chào"


def test_apply_transcript_edits_uses_manual_vietnamese_text() -> None:
    init_db()
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)

    segments = [ASRSegment(index=0, start=1.0, end=2.0, text_zh="你好", confidence=0.9)]
    translations = [TranslationSegment(index=0, text_zh="你好", text_vi="Xin chào")]
    _persist_transcript_segments(job_id, segments, translations)

    with SessionLocal() as db:
        saved = db.query(TranscriptSegment).filter(TranscriptSegment.job_id == UUID(job_id)).one()
        saved.text_vi = "Chào bạn"
        saved.is_edited = True
        db.commit()

    updated = _apply_transcript_edits(job_id, translations)

    assert updated[0].text_vi == "Chào bạn"
