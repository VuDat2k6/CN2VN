from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from agents import transform_agent
from agents.transform_agent import (
    TransformError,
    TransformOptions,
    apply_bgm,
    apply_full_transform,
    apply_logo_overlay,
    apply_pillarbox,
    burn_subtitles,
)
from database import SessionLocal, init_db
from models import OutputVideo, VideoJob


def fake_ffmpeg_writer(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run_ffmpeg(args: list[str]):
        calls.append(args)
        Path(args[-1]).parent.mkdir(parents=True, exist_ok=True)
        Path(args[-1]).write_bytes(b"video")
        return None

    monkeypatch.setattr(transform_agent, "run_ffmpeg", fake_run_ffmpeg)
    return calls


@pytest.mark.e2e
def test_pillarbox_command_adds_60px_each_side(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_ffmpeg_writer(monkeypatch)
    apply_pillarbox(tmp_path / "input.mp4", tmp_path / "out.mp4")
    assert "pad=iw+120:ih:60:0:color=#1a1a2e" in calls[0]


@pytest.mark.e2e
def test_logo_overlay_command_scales_logo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_ffmpeg_writer(monkeypatch)
    apply_logo_overlay(tmp_path / "input.mp4", tmp_path / "out.mp4", tmp_path / "logo.png")
    assert "[1:v]scale=48:48[logo];[0:v][logo]overlay=W-w-16:16" in calls[0]


@pytest.mark.e2e
def test_bgm_command_loops_short_audio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_ffmpeg_writer(monkeypatch)
    apply_bgm(tmp_path / "input.mp4", tmp_path / "out.mp4", tmp_path / "bgm.mp3")
    assert "-stream_loop" in calls[0]
    assert "-1" in calls[0]
    assert "[1:a]volume=0.08[bgm];[0:a][bgm]amix=inputs=2:duration=first" in calls[0]


@pytest.mark.e2e
def test_burn_subtitles_rewrites_utf8_srt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_ffmpeg_writer(monkeypatch)
    srt = tmp_path / "subs.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nXin chao\n", encoding="utf-8")
    burn_subtitles(tmp_path / "input.mp4", tmp_path / "out.mp4", srt)
    assert srt.with_suffix(".utf8.srt").exists()
    assert "subtitles=" in calls[0][calls[0].index("-vf") + 1]


@pytest.mark.e2e
def test_full_transform_preserves_requested_steps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_ffmpeg_writer(monkeypatch)
    input_video = tmp_path / "input.mp4"
    logo = tmp_path / "logo.png"
    bgm = tmp_path / "bgm.mp3"
    srt = tmp_path / "subs.srt"
    input_video.write_bytes(b"input")
    logo.write_bytes(b"logo")
    bgm.write_bytes(b"bgm")
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nXin chao\n", encoding="utf-8")

    result = apply_full_transform(input_video, tmp_path / "final.mp4", TransformOptions(logo_path=logo, bgm_path=bgm, srt_path=srt))

    assert result.output_path.exists()
    assert result.applied_steps == ["pillarbox", "logo", "bgm", "subtitles"]


@pytest.mark.e2e
def test_full_transform_rolls_back_partial_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_run_ffmpeg(args: list[str]):
        raise RuntimeError("ffmpeg failed")

    monkeypatch.setattr(transform_agent, "run_ffmpeg", failing_run_ffmpeg)
    output = tmp_path / "final.mp4"

    with pytest.raises(TransformError):
        apply_full_transform(tmp_path / "input.mp4", output, TransformOptions())

    assert not output.exists()


@pytest.mark.e2e
def test_transform_is_idempotent_check(tmp_path: Path) -> None:
    init_db()
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="success")
        db.add(job)
        db.commit()
        db.refresh(job)
        db.add(OutputVideo(job_id=job.id, output_path="storage/output/final.mp4"))
        db.commit()
        job_id = str(job.id)

        with pytest.raises(TransformError, match="transform_already_applied"):
            apply_full_transform(tmp_path / "input.mp4", tmp_path / "final.mp4", TransformOptions(), db=db, job_id=job_id)


@pytest.mark.e2e
def test_transform_records_output_for_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_ffmpeg_writer(monkeypatch)
    init_db()
    input_video = tmp_path / "input.mp4"
    input_video.write_bytes(b"input")
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)
        result = apply_full_transform(input_video, tmp_path / "final.mp4", TransformOptions(), db=db, job_id=job_id)
        outputs = db.query(OutputVideo).filter(OutputVideo.job_id == job.id).all()
        assert result.output_path.exists()
        assert outputs
        assert outputs[-1].output_path == str(result.output_path)
