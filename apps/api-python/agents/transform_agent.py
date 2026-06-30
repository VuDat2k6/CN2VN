from __future__ import annotations

"""Transform Agent.

Inputs: video path, output path, optional logo/BGM/subtitle assets, and optional job DB context.
Outputs: transformed video path with a list of applied FFmpeg steps.
Task: apply visual/audio transforms once per job with temp files, UTF-8 subtitle handling, and rollback.
"""

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from pipeline.ffmpeg_utils import run_ffmpeg
from sqlalchemy.orm import Session


class TransformError(RuntimeError):
    pass


@dataclass(frozen=True)
class TransformOptions:
    logo_path: Path | None = None
    bgm_path: Path | None = None
    srt_path: Path | None = None
    color: str = "#1a1a2e"
    width_each_side: int = 60


@dataclass(frozen=True)
class TransformResult:
    output_path: Path
    applied_steps: list[str]


def apply_pillarbox(input_path: Path, output_path: Path, color: str = "#1a1a2e", width_each_side: int = 60) -> Path:
    # pad widens the canvas equally on both sides while preserving original height.
    run_ffmpeg(["-i", str(input_path), "-vf", f"pad=iw+{width_each_side * 2}:ih:{width_each_side}:0:color={color}", "-c:a", "copy", str(output_path)])
    return output_path


def apply_logo_overlay(input_path: Path, output_path: Path, logo_path: Path, position: str = "top_right", size: int = 48) -> Path:
    overlay = "W-w-16:16" if position == "top_right" else "16:16"
    # scale normalizes the logo size before overlay so user-provided logos are predictable.
    run_ffmpeg(["-i", str(input_path), "-i", str(logo_path), "-filter_complex", f"[1:v]scale={size}:{size}[logo];[0:v][logo]overlay={overlay}", "-c:a", "copy", str(output_path)])
    return output_path


def apply_bgm(input_path: Path, output_path: Path, bgm_path: Path, volume: float = 0.08) -> Path:
    # -stream_loop -1 keeps short BGM looping until the main video ends.
    run_ffmpeg(["-i", str(input_path), "-stream_loop", "-1", "-i", str(bgm_path), "-filter_complex", f"[1:a]volume={volume}[bgm];[0:a][bgm]amix=inputs=2:duration=first", "-shortest", str(output_path)])
    return output_path


def _escape_subtitle_path(path: Path) -> str:
    return path.as_posix().replace(":", "\\:")


def burn_subtitles(input_path: Path, output_path: Path, srt_path: Path, font_size: int = 18) -> Path:
    utf8_srt = srt_path.with_suffix(".utf8.srt")
    # Rewriting to UTF-8 avoids FFmpeg subtitle burn failures on Windows locale encodings.
    utf8_srt.write_text(srt_path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
    run_ffmpeg(["-i", str(input_path), "-vf", f"subtitles={_escape_subtitle_path(utf8_srt)}:force_style='Fontsize={font_size}'", "-c:a", "copy", str(output_path)])
    return output_path


def ensure_transform_not_applied(db: Session | None, job_id: str | None) -> None:
    if db is None or job_id is None:
        return
    from models import OutputVideo

    existing = db.query(OutputVideo).filter(OutputVideo.job_id == UUID(job_id)).first()
    if existing is not None:
        raise TransformError("transform_already_applied")


def record_transform_output(db: Session | None, job_id: str | None, output_path: Path) -> None:
    if db is None or job_id is None:
        return
    from models import OutputVideo, VideoJob

    job_uuid = UUID(job_id)
    output = OutputVideo(job_id=job_uuid, output_path=str(output_path), upload_status="pending")
    db.add(output)
    job = db.get(VideoJob, job_uuid)
    if job is not None:
        job.current_step = "transform_completed"
        job.progress_percent = 100
        job.status = "success"
    db.commit()


def apply_full_transform(
    input_path: Path,
    output_path: Path,
    options: TransformOptions,
    *,
    db: Session | None = None,
    job_id: str | None = None,
) -> TransformResult:
    """Apply all requested FFmpeg transforms with temp files and rollback on failure."""
    ensure_transform_not_applied(db, job_id)
    temp_dir = Path(tempfile.mkdtemp(prefix="cn2vn-transform-"))
    steps: list[str] = []
    current = input_path
    try:
        current = apply_pillarbox(current, temp_dir / "pillarbox.mp4", options.color, options.width_each_side)
        steps.append("pillarbox")
        if options.logo_path:
            current = apply_logo_overlay(current, temp_dir / "logo.mp4", options.logo_path)
            steps.append("logo")
        if options.bgm_path:
            current = apply_bgm(current, temp_dir / "bgm.mp4", options.bgm_path)
            steps.append("bgm")
        if options.srt_path:
            current = burn_subtitles(current, temp_dir / "subtitles.mp4", options.srt_path)
            steps.append("subtitles")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(current, output_path)
        record_transform_output(db, job_id, output_path)
        return TransformResult(output_path, steps)
    except Exception as exc:
        output_path.unlink(missing_ok=True)
        raise TransformError(str(exc)) from exc
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
