from pathlib import Path
from uuid import UUID

from database import SessionLocal, init_db
from models import OutputVideo, VideoJob
from tasks.dubbing_tasks import _clamp_volume, _env_float, _env_int, record_output_video


def test_env_int_reads_configured_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_INT", "24")

    assert _env_int("CN2VN_TEST_INT", 12) == 24


def test_env_int_falls_back_for_invalid_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_INT", "bad")

    assert _env_int("CN2VN_TEST_INT", 12) == 12


def test_env_float_reads_configured_value(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TEST_FLOAT", "0.35")

    assert _env_float("CN2VN_TEST_FLOAT", 0.15) == 0.35


def test_clamp_volume_bounds_values() -> None:
    assert _clamp_volume(None, 0.15, maximum=1.0) == 0.15
    assert _clamp_volume(-1.0, 0.15, maximum=1.0) == 0.0
    assert _clamp_volume(3.0, 0.15, maximum=1.0) == 1.0


def test_record_output_video_uses_job_id_as_output_id(tmp_path: Path) -> None:
    init_db()
    final_path = tmp_path / "final.mp4"
    final_path.write_bytes(b"video")

    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="processing")
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = str(job.id)

    record_output_video(job_id, final_path)

    with SessionLocal() as db:
        output = db.get(OutputVideo, UUID(job_id))
        assert output is not None
        assert str(output.job_id) == job_id
        assert output.output_path == str(final_path)
        assert output.file_size_mb == 0.0
