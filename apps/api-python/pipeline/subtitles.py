from __future__ import annotations

from pathlib import Path

from .asr import ASRSegment
from .translate import TranslationSegment


def srt_timestamp(seconds: float) -> str:
    millis = max(0, round(seconds * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_srt(asr_segments: list[ASRSegment], translations: list[TranslationSegment], output_path: Path) -> Path:
    """Write UTF-8 SRT subtitles from ASR timings and Vietnamese translations."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    by_index = {item.index: item for item in translations}
    blocks: list[str] = []
    for segment in asr_segments:
        translation = by_index.get(segment.index)
        if translation is None:
            continue
        blocks.append(
            "\n".join(
                [
                    str(segment.index + 1),
                    f"{srt_timestamp(segment.start)} --> {srt_timestamp(segment.end)}",
                    translation.text_vi,
                ]
            )
        )
    output_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return output_path
