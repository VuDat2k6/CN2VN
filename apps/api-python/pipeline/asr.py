from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ASRSegment:
    index: int
    start: float
    end: float
    text_zh: str
    confidence: float


def average_confidence(segments: list[ASRSegment]) -> float:
    if not segments:
        return 0.0
    return sum(segment.confidence for segment in segments) / len(segments)


@dataclass(frozen=True)
class ASRSettings:
    model_name: str
    device: str
    compute_type: str
    initial_prompt: str


def asr_settings() -> ASRSettings:
    return ASRSettings(
        model_name=os.getenv("WHISPER_MODEL", "large-v2"),
        device=os.getenv("WHISPER_DEVICE", "auto"),
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "default"),
        initial_prompt=os.getenv("WHISPER_INITIAL_PROMPT", ""),
    )


def transcribe(
    audio_path: Path,
    model_name: str | None = None,
    device: str | None = None,
    compute_type: str | None = None,
    initial_prompt: str | None = None,
) -> list[ASRSegment]:
    """Transcribe Chinese audio with faster-whisper word timestamps enabled."""
    from faster_whisper import WhisperModel

    settings = asr_settings()
    resolved_model = model_name or settings.model_name
    resolved_device = device or settings.device
    resolved_compute_type = compute_type or settings.compute_type
    resolved_initial_prompt = settings.initial_prompt if initial_prompt is None else initial_prompt

    model_kwargs = {}
    if resolved_device and resolved_device != "auto":
        model_kwargs["device"] = resolved_device
    if resolved_compute_type and resolved_compute_type != "default":
        model_kwargs["compute_type"] = resolved_compute_type

    model = WhisperModel(resolved_model, **model_kwargs)
    raw_segments, _ = model.transcribe(
        str(audio_path),
        language="zh",
        word_timestamps=True,
        vad_filter=True,
        initial_prompt=resolved_initial_prompt or None,
    )
    segments: list[ASRSegment] = []
    for index, segment in enumerate(raw_segments):
        avg_probability = getattr(segment, "avg_logprob", 0.0)
        confidence = max(0.0, min(1.0, 1.0 + float(avg_probability)))
        segments.append(
            ASRSegment(
                index=index,
                start=float(segment.start),
                end=float(segment.end),
                text_zh=str(segment.text).strip(),
                confidence=confidence,
            )
        )
    return segments


def validate_asr_confidence(segments: list[ASRSegment], threshold: float = 0.7) -> list[str]:
    avg = average_confidence(segments)
    return [f"ASR average confidence {avg:.2f} is below {threshold:.2f}"] if avg < threshold else []
