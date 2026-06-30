from pathlib import Path

from pipeline.asr import ASRSegment
from pipeline.subtitles import srt_timestamp, write_srt
from pipeline.translate import TranslationSegment


def test_srt_timestamp() -> None:
    assert srt_timestamp(3661.234) == "01:01:01,234"


def test_write_srt(tmp_path: Path) -> None:
    output = write_srt(
        [ASRSegment(0, 0.0, 1.5, "你好", 0.9)],
        [TranslationSegment(0, "你好", "Xin chao")],
        tmp_path / "out.srt",
    )
    assert "00:00:00,000 --> 00:00:01,500" in output.read_text(encoding="utf-8")
    assert "Xin chao" in output.read_text(encoding="utf-8")
