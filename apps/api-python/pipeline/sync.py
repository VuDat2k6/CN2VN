from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from .asr import ASRSegment
from .ffmpeg_utils import atempo_chain, media_duration_ms, run_ffmpeg
from .tts import TTSSegment

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncPlan:
    raw_ms: int
    desired_ms: int
    speed_factor: float
    output_path: Path | None = None
    start_ms: int | None = None


def clamp_speed_factor(raw_ms: int, desired_ms: int, minimum: float = 0.75, maximum: float = 1.65) -> float:
    """Clamp TTS speed to fit the segment while preserving pitch via FFmpeg atempo."""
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


def sync_audio_relaxed(
    input_audio: Path,
    output_audio: Path,
    raw_ms: int,
    desired_ms: int,
    *,
    max_speed_factor: float = 1.2,
    start_ms: int | None = None,
) -> SyncPlan:
    """Convert TTS audio while avoiding aggressive speed-up for OCR voiceover."""
    output_audio.parent.mkdir(parents=True, exist_ok=True)
    speed_factor = 1.0
    if desired_ms > 0 and raw_ms > desired_ms:
        speed_factor = max(1.0, min(max_speed_factor, raw_ms / desired_ms))
    if abs(speed_factor - 1.0) < 0.01:
        run_ffmpeg(["-i", str(input_audio), str(output_audio)])
    else:
        run_ffmpeg(["-i", str(input_audio), "-filter:a", atempo_chain(speed_factor), str(output_audio)])
    return SyncPlan(
        raw_ms=raw_ms,
        desired_ms=desired_ms,
        speed_factor=speed_factor,
        output_path=output_audio,
        start_ms=start_ms,
    )


def sync_tts_segments(
    tts_segments: list[TTSSegment],
    asr_segments: list[ASRSegment],
    output_dir: Path,
    *,
    timing_mode: str = "fixed",
    max_lag_ms: int = 2500,
    max_speed_factor: float = 1.2,
    gap_ms: int = 80,
) -> list[SyncPlan]:
    """Sync every TTS segment to its desired ASR timestamp duration."""
    output_dir.mkdir(parents=True, exist_ok=True)
    by_index = {segment.index: segment for segment in asr_segments}
    normalized_mode = timing_mode.strip().lower()
    plans: list[SyncPlan] = []
    cursor_ms = 0

    items: list[tuple[TTSSegment, ASRSegment, int, int]] = []
    for tts_segment in tts_segments:
        asr_segment = by_index[tts_segment.index]
        raw_ms = media_duration_ms(tts_segment.audio_path)
        desired_ms = max(1, round((asr_segment.end - asr_segment.start) * 1000))
        items.append((tts_segment, asr_segment, raw_ms, desired_ms))

    global_speed_factor = 1.0
    if normalized_mode in {"relaxed", "sequential"} and items:
        source_end_ms = max(round(segment.end * 1000) for segment in asr_segments) if asr_segments else 0
        normalized_gap_ms = max(0, gap_ms)

        def scheduled_end_ms(speed_factor: float) -> int:
            cursor = 0
            last_end = 0
            for position, (_, segment, raw_ms, _) in enumerate(items):
                target_start_ms = round(segment.start * 1000)
                if normalized_mode == "sequential" and position > 0:
                    start_ms = cursor
                else:
                    start_ms = max(target_start_ms, cursor)
                duration_ms = max(1, round(raw_ms / max(speed_factor, 0.001)))
                last_end = start_ms + duration_ms
                cursor = last_end + normalized_gap_ms
            return last_end

        if scheduled_end_ms(1.0) > source_end_ms:
            low = 1.0
            high = max(1.0, max_speed_factor)
            if scheduled_end_ms(high) <= source_end_ms:
                for _ in range(12):
                    mid = (low + high) / 2
                    if scheduled_end_ms(mid) <= source_end_ms:
                        high = mid
                    else:
                        low = mid
                global_speed_factor = high
            else:
                global_speed_factor = high

    for tts_segment, asr_segment, raw_ms, desired_ms in items:
        output_audio = output_dir / f"segment_{tts_segment.index:04d}.wav"
        if normalized_mode in {"relaxed", "sequential"}:
            target_start_ms = round(asr_segment.start * 1000)
            if normalized_mode == "sequential" and plans:
                start_ms = cursor_ms
            else:
                start_ms = max(target_start_ms, cursor_ms)
            if global_speed_factor > 1.0:
                relaxed_desired_ms = max(1, round(raw_ms / global_speed_factor))
            else:
                relaxed_desired_ms = desired_ms + max(0, max_lag_ms)
            plan = sync_audio_relaxed(
                tts_segment.audio_path,
                output_audio,
                raw_ms,
                relaxed_desired_ms,
                max_speed_factor=max_speed_factor,
                start_ms=start_ms,
            )
            synced_ms = media_duration_ms(output_audio)
            cursor_ms = start_ms + synced_ms + max(0, gap_ms)
            plans.append(plan)
        else:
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
    plan_by_index = {index: plan for index, plan in enumerate(synced_segments)}
    sorted_indices = sorted(by_index.keys(), key=lambda index: by_index[index].start)
    custom_timing = any(plan.start_ms is not None for plan in synced_segments)
    if custom_timing:
        sorted_indices = sorted(sorted_indices, key=lambda index: plan_by_index[index].start_ms or 0)
    for position, index in enumerate(sorted_indices):
        plan = plan_by_index[index]
        if plan.output_path is None:
            raise ValueError("synced segment is missing output_path")
        start_ms = plan.start_ms if plan.start_ms is not None else round(by_index[index].start * 1000)
        audio = AudioSegment.from_file(plan.output_path)
        duration_ms = max(duration_ms, start_ms + len(audio))
        if not custom_timing and position + 1 < len(sorted_indices):
            next_index = sorted_indices[position + 1]
            next_start_ms = round(by_index[next_index].start * 1000)
            max_duration_ms = max(1, next_start_ms - start_ms - 80)
            if len(audio) > max_duration_ms:
                trimmed_ms = len(audio) - max_duration_ms
                logger.warning(
                    "segment %s trimmed %sms (audio=%sms, allowed=%sms) to prevent overlap",
                    index,
                    trimmed_ms,
                    len(audio),
                    max_duration_ms,
                )
                audio = audio[:max_duration_ms]
        if start_ms + len(audio) > len(canvas):
            canvas += AudioSegment.silent(duration=start_ms + len(audio) - len(canvas))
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
