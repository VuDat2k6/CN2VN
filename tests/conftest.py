from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def synthetic_video_fixture() -> Path:
    """Create a small synthetic portrait video when FFmpeg is available for media-level E2E tests."""
    fixture_dir = Path("tests/fixtures")
    fixture_dir.mkdir(parents=True, exist_ok=True)
    output = fixture_dir / "sample_zh_drama_5min.mp4"
    if output.exists():
        return output
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not installed; synthetic media fixture skipped")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=30:size=1080x1920:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=30",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output
