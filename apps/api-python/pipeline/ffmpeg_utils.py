from __future__ import annotations

import json
import subprocess
from pathlib import Path

# Add static-ffmpeg paths to search path if available
try:
    import static_ffmpeg
    static_ffmpeg.add_paths()
except ImportError:
    pass


class FFmpegError(RuntimeError):
    """Raised when an FFmpeg or FFprobe command fails."""


def run_ffmpeg(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run FFmpeg with captured stderr so failures are debuggable."""
    command = ["ffmpeg", "-y", *args]
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise FFmpegError(exc.stderr or str(exc)) from exc


def run_ffprobe(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["ffprobe", *args], check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise FFmpegError(exc.stderr or str(exc)) from exc


def atempo_chain(speed_factor: float) -> str:
    """Build a legal FFmpeg atempo chain; each filter must be in [0.5, 2.0]."""
    if speed_factor <= 0:
        raise ValueError("speed_factor must be positive")
    parts: list[float] = []
    remaining = speed_factor
    while remaining > 2.0:
        parts.append(2.0)
        remaining /= 2.0
    while remaining < 0.5:
        parts.append(0.5)
        remaining /= 0.5
    parts.append(remaining)
    return ",".join(f"atempo={part:.6g}" for part in parts)


def ensure_parent(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def media_duration_ms(path: Path) -> int:
    """Return media duration in milliseconds using ffprobe."""
    result = run_ffprobe([
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ])
    payload = json.loads(result.stdout)
    seconds = float(payload["format"]["duration"])
    return max(0, round(seconds * 1000))
