from __future__ import annotations

import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from worker import celery_app


def _dir_size(path: Path) -> tuple[int, int]:
    files = [file for file in path.rglob("*") if file.is_file()]
    return len(files), sum(file.stat().st_size for file in files)


def _older_than(value: datetime | None, cutoff: datetime) -> bool:
    if value is None:
        return False
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value < cutoff


@celery_app.task
def cleanup_storage() -> dict:
    """Retry strategy: cleanup is idempotent and safe to rerun if a worker is interrupted."""
    import logging

    from database import SessionLocal
    from models import OutputVideo, VideoJob

    logger = logging.getLogger(__name__)
    root = Path(os.getenv("STORAGE_LOCAL_PATH", "./storage"))
    processing = root / "processing"
    output = root / "output"
    processing_cutoff = datetime.now(timezone.utc) - timedelta(days=int(os.getenv("PROCESSING_FILE_TTL_DAYS", "7")))
    output_cutoff = datetime.now(timezone.utc) - timedelta(days=int(os.getenv("OUTPUT_FILE_TTL_DAYS", "90")))
    deleted_files = 0
    deleted_bytes = 0
    deleted_dirs: list[str] = []

    with SessionLocal() as db:
        if processing.exists():
            for path in processing.iterdir():
                if not path.is_dir():
                    continue
                try:
                    job_id = UUID(path.name)
                except ValueError:
                    continue
                job = db.get(VideoJob, job_id)
                if job and job.completed_at and _older_than(job.completed_at, processing_cutoff):
                    files, size = _dir_size(path)
                    deleted_files += files
                    deleted_bytes += size
                    deleted_dirs.append(str(path))
                    shutil.rmtree(path, ignore_errors=True)

        if output.exists():
            for path in output.iterdir():
                if not path.is_dir():
                    continue
                try:
                    job_id = UUID(path.name)
                except ValueError:
                    continue
                outputs = db.query(OutputVideo).filter(OutputVideo.job_id == job_id).all()
                if outputs and all(_older_than(item.created_at, output_cutoff) for item in outputs):
                    files, size = _dir_size(path)
                    deleted_files += files
                    deleted_bytes += size
                    deleted_dirs.append(str(path))
                    shutil.rmtree(path, ignore_errors=True)

    logger.info("storage_cleanup deleted_files=%s deleted_bytes=%s", deleted_files, deleted_bytes)
    return {"deleted_files": deleted_files, "deleted_bytes": deleted_bytes, "deleted_dirs": deleted_dirs}
