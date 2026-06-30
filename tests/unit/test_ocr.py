import pytest

from pipeline.ocr import OCRFrameResult, OCRSettings, _merge_frame_results, _normalize_ocr_text


def test_normalize_ocr_text_keeps_chinese_subtitle_text() -> None:
    assert _normalize_ocr_text("  第 1 集：你好！ ") == "第1集：你好！"


def test_merge_frame_results_groups_repeated_subtitles() -> None:
    settings = OCRSettings(provider="rapidocr", sample_fps=1.0, crop_bottom_ratio=0.42, min_confidence=0.5)
    results = [
        OCRFrameResult(0.0, "你好", 0.8),
        OCRFrameResult(1.0, "你好", 0.9),
        OCRFrameResult(2.0, "", 0.0),
        OCRFrameResult(3.0, "走吧", 0.85),
    ]

    segments = _merge_frame_results(results, settings)

    assert len(segments) == 2
    assert segments[0].index == 0
    assert segments[0].start == 0.0
    assert segments[0].end == 2.0
    assert segments[0].text_zh == "你好"
    assert segments[0].confidence == pytest.approx(0.85)
    assert segments[1].index == 1
    assert segments[1].start == 3.0
    assert segments[1].end == 4.0
    assert segments[1].text_zh == "走吧"
    assert segments[1].confidence == pytest.approx(0.85)
