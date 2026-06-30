from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .asr import ASRSegment, average_confidence

TranscriptSource = Literal["asr", "ocr", "hybrid"]


@dataclass(frozen=True)
class TranscriptChoice:
    segments: list[ASRSegment]
    requested_source: TranscriptSource
    used_source: TranscriptSource
    asr_confidence: float | None = None
    ocr_confidence: float | None = None
    warning: str | None = None


def normalize_transcript_source(value: str | None) -> TranscriptSource:
    normalized = (value or "hybrid").strip().lower()
    if normalized in {"asr", "ocr", "hybrid"}:
        return normalized  # type: ignore[return-value]
    raise ValueError(f"unsupported_transcript_source:{value}")


def choose_best_transcript(
    asr_segments: list[ASRSegment],
    ocr_segments: list[ASRSegment],
    requested_source: TranscriptSource = "hybrid",
    ocr_margin: float = 0.0,
    warning: str | None = None,
) -> TranscriptChoice:
    asr_confidence = average_confidence(asr_segments) if asr_segments else None
    ocr_confidence = average_confidence(ocr_segments) if ocr_segments else None

    if requested_source == "asr":
        return TranscriptChoice(asr_segments, requested_source, "asr", asr_confidence, ocr_confidence, warning)
    if requested_source == "ocr":
        return TranscriptChoice(ocr_segments, requested_source, "ocr", asr_confidence, ocr_confidence, warning)

    if ocr_segments and (not asr_segments or (ocr_confidence or 0.0) >= (asr_confidence or 0.0) + ocr_margin):
        return TranscriptChoice(ocr_segments, requested_source, "ocr", asr_confidence, ocr_confidence, warning)
    return TranscriptChoice(asr_segments, requested_source, "asr", asr_confidence, ocr_confidence, warning)
