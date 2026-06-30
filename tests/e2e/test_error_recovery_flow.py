import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.ffmpeg_utils import FFmpegError
from database import SessionLocal, init_db
from models import OutputVideo, VideoJob
from tasks.cleanup_tasks import cleanup_storage
from tasks.dubbing_tasks import update_job_state


@pytest.mark.e2e
def test_error_type_available_for_recovery() -> None:
    assert issubclass(FFmpegError, RuntimeError)


@pytest.mark.e2e
def test_failed_job_gets_error_code() -> None:
    init_db()
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)

    update_job_state(job_id, "download", 10, "failed", "network error")

    with SessionLocal() as db:
        job = db.get(VideoJob, job.id)
        assert job is not None
        assert job.error_code == "DOWNLOAD_FAILED"
        assert job.error_message == "network error"


@pytest.mark.e2e
def test_storage_cleanup_removes_only_old_completed_processing_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path))
    init_db()
    old_time = datetime.now(timezone.utc) - timedelta(days=8)
    recent_time = datetime.now(timezone.utc)
    with SessionLocal() as db:
        old_job = VideoJob(mode="dubbing", status="success", completed_at=old_time)
        recent_job = VideoJob(mode="dubbing", status="success", completed_at=recent_time)
        db.add_all([old_job, recent_job])
        db.commit()
        db.refresh(old_job)
        db.refresh(recent_job)
        old_dir = tmp_path / "processing" / str(old_job.id)
        recent_dir = tmp_path / "processing" / str(recent_job.id)
        old_dir.mkdir(parents=True)
        recent_dir.mkdir(parents=True)
        (old_dir / "chunk.tmp").write_bytes(b"old")
        (recent_dir / "chunk.tmp").write_bytes(b"recent")

    result = cleanup_storage()

    assert result["deleted_files"] == 1
    assert not old_dir.exists()
    assert recent_dir.exists()


@pytest.mark.e2e
def test_storage_cleanup_keeps_recent_output_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path))
    init_db()
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="success", completed_at=datetime.now(timezone.utc) - timedelta(days=30))
        db.add(job)
        db.commit()
        db.refresh(job)
        db.add(OutputVideo(job_id=job.id, output_path=str(tmp_path / "output" / str(job.id) / "final.mp4")))
        db.commit()
        output_dir = tmp_path / "output" / str(job.id)
        output_dir.mkdir(parents=True)
        (output_dir / "final.mp4").write_bytes(b"video")

    cleanup_storage()

    assert output_dir.exists()
