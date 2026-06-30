from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .translate import TranslationSegment


@dataclass(frozen=True)
class TTSSegment:
    index: int
    audio_path: Path


@dataclass(frozen=True)
class TTSProsody:
    tone: str = "neutral"
    rate: str = "+0%"
    volume: str = "+0%"
    pitch: str = "+0Hz"


def _allow_silent_fallback() -> bool:
    return os.getenv("TTS_ALLOW_SILENT_FALLBACK", "").lower() in {"1", "true", "yes"}


def _segment_delay_seconds() -> float:
    return float(os.getenv("TTS_SEGMENT_DELAY_SECONDS", "0.5"))


def _adaptive_prosody_enabled() -> bool:
    return os.getenv("TTS_ADAPTIVE_PROSODY", "true").lower() in {"1", "true", "yes", "on"}


def _default_voice() -> str:
    return os.getenv("TTS_DEFAULT_VOICE", "vi-VN-HoaiMyNeural")


def infer_prosody(text_vi: str, text_zh: str = "") -> TTSProsody:
    """Infer a conservative Edge TTS prosody from source/translated text."""
    combined = f"{text_vi} {text_zh}".lower()
    compact = combined.replace(" ", "")

    if "!" in combined or any(word in combined for word in ["nhanh", "chạy", "đánh", "tấn công", "tuyệt", "quá tốt"]):
        return TTSProsody("energetic", rate="+8%", volume="+4%", pitch="+18Hz")
    if any(char in compact for char in ["快", "打", "杀", "赢"]):
        return TTSProsody("energetic", rate="+8%", volume="+4%", pitch="+18Hz")

    if "?" in combined or re.search(r"\b(không|sao|gì|à|ư|hả)\b", combined):
        return TTSProsody("question", rate="+0%", volume="+0%", pitch="+16Hz")
    if any(char in compact for char in ["吗", "呢", "哪", "谁", "什么"]):
        return TTSProsody("question", rate="+0%", volume="+0%", pitch="+16Hz")

    if any(word in combined for word in ["chết", "mất", "đau", "buồn", "sợ", "khóc", "khổ"]):
        return TTSProsody("serious", rate="-8%", volume="-2%", pitch="-10Hz")
    if any(char in compact for char in ["死", "痛", "哭", "怕", "惨"]):
        return TTSProsody("serious", rate="-8%", volume="-2%", pitch="-10Hz")

    if any(word in combined for word in ["cảm ơn", "xin lỗi", "yêu", "nhẹ", "dịu"]):
        return TTSProsody("soft", rate="-4%", volume="-3%", pitch="+6Hz")

    return TTSProsody()


def _write_silent_audio(output_path: Path, duration_ms: int = 750) -> Path:
    try:
        import static_ffmpeg

        static_ffmpeg.add_paths()
    except ImportError:
        pass

    from pydub import AudioSegment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    audio_format = output_path.suffix.lstrip(".") or "mp3"
    AudioSegment.silent(duration=duration_ms).export(output_path, format=audio_format)
    return output_path


async def synthesize_segment(
    text: str,
    output_path: Path,
    voice: str | None = None,
    *,
    text_zh: str = "",
    prosody: TTSProsody | None = None,
) -> Path:
    """Create TTS audio using edge-tts and delay callers to avoid rate limits."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    clean_text = " ".join(text.split())
    if not clean_text:
        if _allow_silent_fallback():
            return _write_silent_audio(output_path)
        raise ValueError("tts_text_is_empty")

    import edge_tts

    try:
        selected_voice = voice or _default_voice()
        selected_prosody = prosody or (infer_prosody(clean_text, text_zh) if _adaptive_prosody_enabled() else TTSProsody())
        communicate = edge_tts.Communicate(
            clean_text,
            selected_voice,
            rate=selected_prosody.rate,
            volume=selected_prosody.volume,
            pitch=selected_prosody.pitch,
        )
        await communicate.save(str(output_path))
        if not output_path.exists() or output_path.stat().st_size <= 0:
            raise RuntimeError("tts_output_is_empty")
    except Exception:
        if not _allow_silent_fallback():
            raise
        if output_path.exists() and output_path.stat().st_size <= 0:
            output_path.unlink()
        _write_silent_audio(output_path)
    await asyncio.sleep(_segment_delay_seconds())
    return output_path


async def synthesize_segments(
    translations: list[TranslationSegment],
    output_dir: Path,
    voice: str | None = None,
) -> list[TTSSegment]:
    """Synthesize each translated segment sequentially to respect edge-tts pacing."""
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[TTSSegment] = []
    for translation in translations:
        audio_path = await synthesize_segment(
            translation.text_vi,
            output_dir / f"segment_{translation.index:04d}.mp3",
            voice=voice,
            text_zh=translation.text_zh,
        )
        results.append(TTSSegment(index=translation.index, audio_path=audio_path))
    return results
