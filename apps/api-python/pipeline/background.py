from __future__ import annotations

import importlib.util
import os
from dataclasses import dataclass
from pathlib import Path

from .ffmpeg_utils import run_ffmpeg


@dataclass(frozen=True)
class BackgroundAudioResult:
    mode: str
    background_path: Path
    vocals_path: Path | None = None
    warning: str | None = None


class BackgroundSeparationError(RuntimeError):
    """Raised when an optional background separation backend fails."""


def extract_ducked_background(original_audio: Path, output_path: Path, volume: float = 0.15) -> BackgroundAudioResult:
    """Create a quiet background bed from the original audio."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-i", str(original_audio), "-filter:a", f"volume={volume}", str(output_path)])
    return BackgroundAudioResult(mode="duck", background_path=output_path)


def extract_demucs_background(original_audio: Path, output_dir: Path) -> BackgroundAudioResult:
    """Use Demucs Python API when installed, returning no-vocals audio."""
    output_dir.mkdir(parents=True, exist_ok=True)
    has_demucs_module = importlib.util.find_spec("demucs") is not None
    has_soundfile_module = importlib.util.find_spec("soundfile") is not None
    if not has_demucs_module:
        raise BackgroundSeparationError("demucs_not_installed")
    if not has_soundfile_module:
        raise BackgroundSeparationError("soundfile_not_installed")

    no_vocals = output_dir / "no_vocals.wav"
    vocals = output_dir / "vocals.wav"
    if no_vocals.exists() and no_vocals.stat().st_size > 0:
        return BackgroundAudioResult(
            mode="demucs",
            background_path=no_vocals,
            vocals_path=vocals if vocals.exists() else None,
        )

    try:
        _run_demucs_python(original_audio, vocals, no_vocals, os.getenv("CN2VN_DEMUCS_MODEL", "htdemucs"))
    except Exception as exc:
        raise BackgroundSeparationError(str(exc)) from exc

    if not no_vocals.exists() or no_vocals.stat().st_size == 0:
        raise BackgroundSeparationError("demucs_finished_but_no_no_vocals_file")
    return BackgroundAudioResult(
        mode="demucs",
        background_path=no_vocals,
        vocals_path=vocals if vocals.exists() else None,
    )


def _run_demucs_python(input_wav: Path, vocals_out: Path, no_vocals_out: Path, model_name: str) -> None:
    """Run Demucs without torchaudio.save so Windows torchcodec issues do not block output."""
    import numpy as np
    import soundfile as sf
    import torch
    from demucs.apply import apply_model
    from demucs.audio import convert_audio
    from demucs.pretrained import get_model

    model = get_model(model_name)
    device_setting = os.getenv("CN2VN_DEMUCS_DEVICE", "auto").strip().lower()
    device = "cuda" if device_setting == "auto" and torch.cuda.is_available() else device_setting
    if device not in {"cpu", "cuda"}:
        device = "cpu"
    model.to(device)
    model.eval()

    audio, source_sample_rate = sf.read(str(input_wav), always_2d=True)
    wav = torch.from_numpy(audio.T).float()
    wav = convert_audio(wav, source_sample_rate, model.samplerate, model.audio_channels)
    ref = wav.mean(0)
    wav = (wav - ref.mean()) / (ref.std() + 1e-8)

    with torch.no_grad():
        sources = apply_model(model, wav[None].to(device), split=True, overlap=0.25, progress=False)[0].cpu()
    sources = sources * (ref.std() + 1e-8) + ref.mean()

    stem_index = {name: index for index, name in enumerate(model.sources)}
    if "vocals" not in stem_index:
        raise BackgroundSeparationError(f"demucs_model_has_no_vocals_stem:{model.sources}")
    vocals = sources[stem_index["vocals"]]
    no_vocals_sources = [sources[index] for name, index in stem_index.items() if name != "vocals"]
    no_vocals = torch.stack(no_vocals_sources).sum(dim=0)

    _save_wav(vocals_out, vocals.numpy(), model.samplerate)
    _save_wav(no_vocals_out, no_vocals.numpy(), model.samplerate)


def _save_wav(path: Path, audio, sample_rate: int) -> None:
    import numpy as np
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.clip(audio, -1.0, 1.0).T
    sf.write(str(path), data, sample_rate, subtype="PCM_16")


def prepare_background_audio(
    original_audio: Path,
    output_dir: Path,
    mode: str = "duck",
    duck_volume: float = 0.15,
) -> BackgroundAudioResult:
    """Prepare the background bed used under dubbed speech.

    mode="demucs" attempts real vocal removal and falls back to ducking when
    Demucs is unavailable. mode="duck" is fast and dependency-light.
    """
    normalized_mode = mode.strip().lower()
    if normalized_mode == "none":
        silent = output_dir / "background_silent.wav"
        run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-t", "0.1", str(silent)])
        return BackgroundAudioResult(mode="none", background_path=silent)
    if normalized_mode == "duck":
        return extract_ducked_background(original_audio, output_dir / "background_ducked.wav", duck_volume)
    if normalized_mode == "demucs":
        try:
            return extract_demucs_background(original_audio, output_dir / "demucs")
        except BackgroundSeparationError as exc:
            fallback = extract_ducked_background(original_audio, output_dir / "background_ducked.wav", duck_volume)
            return BackgroundAudioResult(
                mode="duck",
                background_path=fallback.background_path,
                warning=f"demucs_fallback:{exc}",
            )
    raise ValueError(f"unsupported_bg_mode:{mode}")
