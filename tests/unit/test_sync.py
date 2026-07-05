import pytest

from pipeline.asr import ASRSegment
from pipeline.sync import SyncPlan, build_audio_canvas, clamp_speed_factor, gain_for_volume, sync_tts_segments
from pipeline.tts import TTSSegment


def test_clamp_speed_factor_bounds() -> None:
    assert clamp_speed_factor(1000, 1000) == 1.0
    assert clamp_speed_factor(100, 1000) == 0.75
    assert clamp_speed_factor(2000, 1000) == 1.65


def test_clamp_rejects_invalid_duration() -> None:
    with pytest.raises(ValueError):
        clamp_speed_factor(1000, 0)


def test_gain_for_volume() -> None:
    assert gain_for_volume(1.0) == 0.0
    assert gain_for_volume(0.0) == -120.0


def test_build_audio_canvas_trims_segment_overflow(tmp_path, caplog) -> None:
    from pydub import AudioSegment

    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    AudioSegment.silent(duration=1500).export(first, format="wav")
    AudioSegment.silent(duration=500).export(second, format="wav")

    output = build_audio_canvas(
        [
            SyncPlan(raw_ms=1500, desired_ms=1000, speed_factor=1.0, output_path=first),
            SyncPlan(raw_ms=500, desired_ms=1000, speed_factor=1.0, output_path=second),
        ],
        [
            ASRSegment(index=0, start=0.0, end=1.0, text_zh="a", confidence=0.9),
            ASRSegment(index=1, start=1.0, end=2.0, text_zh="b", confidence=0.9),
        ],
        tmp_path / "canvas.wav",
    )

    assert output.exists()
    assert "trimmed" in caplog.text


def test_build_audio_canvas_keeps_custom_timing_without_original_trim(tmp_path, caplog) -> None:
    from pydub import AudioSegment

    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    AudioSegment.silent(duration=1500).export(first, format="wav")
    AudioSegment.silent(duration=500).export(second, format="wav")

    output = build_audio_canvas(
        [
            SyncPlan(raw_ms=1500, desired_ms=1500, speed_factor=1.0, output_path=first, start_ms=0),
            SyncPlan(raw_ms=500, desired_ms=500, speed_factor=1.0, output_path=second, start_ms=1600),
        ],
        [
            ASRSegment(index=0, start=0.0, end=1.0, text_zh="a", confidence=0.9),
            ASRSegment(index=1, start=1.0, end=2.0, text_zh="b", confidence=0.9),
        ],
        tmp_path / "canvas.wav",
    )

    assert output.exists()
    assert "overflows into next segment" not in caplog.text


def test_sync_tts_segments_sequential_does_not_wait_for_late_ocr_timestamp(tmp_path) -> None:
    from pydub import AudioSegment

    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    AudioSegment.silent(duration=1000).export(first, format="wav")
    AudioSegment.silent(duration=1000).export(second, format="wav")

    plans = sync_tts_segments(
        [
            TTSSegment(index=0, audio_path=first),
            TTSSegment(index=1, audio_path=second),
        ],
        [
            ASRSegment(index=0, start=2.0, end=3.0, text_zh="a", confidence=0.9),
            ASRSegment(index=1, start=10.0, end=11.0, text_zh="b", confidence=0.9),
        ],
        tmp_path / "synced",
        timing_mode="sequential",
        max_speed_factor=1.25,
        gap_ms=0,
    )

    assert plans[0].start_ms == 2000
    assert plans[1].start_ms < 10000
