import pytest

from pipeline.asr import ASRSegment
from pipeline.transcript_source import choose_best_transcript, normalize_transcript_source


def test_normalize_transcript_source_defaults_to_hybrid() -> None:
    assert normalize_transcript_source(None) == "hybrid"


def test_normalize_transcript_source_rejects_unknown_value() -> None:
    with pytest.raises(ValueError, match="unsupported_transcript_source"):
        normalize_transcript_source("subtitle")


def test_hybrid_chooses_higher_confidence_ocr() -> None:
    asr = [ASRSegment(0, 0, 1, "听错了", 0.62)]
    ocr = [ASRSegment(0, 0, 1, "看字幕", 0.91)]

    choice = choose_best_transcript(asr, ocr, requested_source="hybrid")

    assert choice.used_source == "ocr"
    assert choice.segments == ocr


def test_hybrid_falls_back_to_asr_when_ocr_missing() -> None:
    asr = [ASRSegment(0, 0, 1, "声音文本", 0.8)]

    choice = choose_best_transcript(asr, [], requested_source="hybrid", warning="rapidocr_missing")

    assert choice.used_source == "asr"
    assert choice.warning == "rapidocr_missing"
    assert choice.segments == asr
