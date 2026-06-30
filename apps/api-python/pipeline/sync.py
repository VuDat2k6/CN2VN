from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .asr import ASRSegment
from .ffmpeg_utils import atempo_chain, media_duration_ms, run_ffmpeg
from .tts import TTSSegment


@dataclass(frozen=True)
class SyncPlan:
    raw_ms: int
    desired_ms: int
    speed_factor: float
    output_path: Path | None = None


def clamp_speed_factor(raw_ms: int, desired_ms: int, minimum: float = 0.75, maximum: float = 1.4) -> float:
    if desired_ms <= 0:
        raise ValueError("desired_ms must be positive")
    raw_factor = raw_ms / desired_ms
    return max(minimum, min(maximum, raw_factor))


def sync_audio_to_duration(input_audio: Path, output_audio: Path, raw_ms: int, desired_ms: int) -> SyncPlan:
    """Apply FFmpeg atempo chain to fit TTS into the ASR segment duration."""
    speed_factor = clamp_speed_factor(raw_ms, desired_ms)
    output_audio.parent.mkdir(parents=True, exist_ok=True)
    # atempo changes playback speed while preserving pitch.
    run_ffmpeg(["-i", str(input_audio), "-filter:a", atempo_chain(speed_factor), str(output_audio)])
    return SyncPlan(raw_ms=raw_ms, desired_ms=desired_ms, speed_factor=speed_factor, output_path=output_audio)


def sync_tts_segments(
    tts_segments: list[TTSSegment],
    asr_segments: list[ASRSegment],
    output_dir: Path,
) -> list[SyncPlan]:
    """Sync every TTS segment to its desired ASR timestamp duration."""
    output_dir.mkdir(parents=True, exist_ok=True)
    by_index = {segment.index: segment for segment in asr_segments}
    plans: list[SyncPlan] = []
    for tts_segment in tts_segments:
        asr_segment = by_index[tts_segment.index]
        raw_ms = media_duration_ms(tts_segment.audio_path)
        desired_ms = max(1, round((asr_segment.end - asr_segment.start) * 1000))
        output_audio = output_dir / f"segment_{tts_segment.index:04d}.wav"
        plans.append(sync_audio_to_duration(tts_segment.audio_path, output_audio, raw_ms, desired_ms))
    return plans


def build_audio_canvas(
    synced_segments: list[SyncPlan],
    asr_segments: list[ASRSegment],
    output_path: Path,
) -> Path:
    """Create a silent canvas and overlay synced TTS at exact ASR timestamps."""
    from pydub import AudioSegment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(round(segment.end * 1000) for segment in asr_segments) if asr_segments else 0
    canvas = AudioSegment.silent(duration=duration_ms)
    by_index = {index: segment for index, segment in enumerate(asr_segments)}
    for index, plan in enumerate(synced_segments):
        if plan.output_path is None:
            raise ValueError("synced segment is missing output_path")
        start_ms = round(by_index[index].start * 1000)
        audio = AudioSegment.from_file(plan.output_path)
        canvas = canvas.overlay(audio, position=start_ms)
    canvas.export(output_path, format="wav")
    return output_path


def gain_for_volume(volume: float) -> float:
    if volume <= 0:
        return -120.0
    import math

    return 20.0 * math.log10(volume)


def mix_voiceover(
    original_audio: Path,
    dubbed_canvas: Path,
    output_path: Path,
    original_volume: float = 0.15,
    dubbed_volume: float = 1.0,
) -> Path:
    """Mix quiet original audio with full-volume dubbed voiceover."""
    from pydub import AudioSegment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    original = AudioSegment.from_file(original_audio) + gain_for_volume(original_volume)
    dubbed = AudioSegment.from_file(dubbed_canvas) + gain_for_volume(dubbed_volume)
    duration = max(len(original), len(dubbed))
    mixed = AudioSegment.silent(duration=duration).overlay(original).overlay(dubbed)
    mixed.export(output_path, format="wav")
    return output_path
