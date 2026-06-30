from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlretrieve
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import SessionLocal, init_db
from models import OutputVideo, RiskAssessment, TranscriptSegment, VideoJob, VideoSource
from tasks.progress import set_job_progress

SAMPLE_ID = UUID("11111111-1111-4111-8111-111111111111")
SAMPLE_URL = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"


def download_sample_video(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0:
        return
    try:
        urlretrieve(SAMPLE_URL, path)
    except Exception:
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Invoke-WebRequest -Uri '{SAMPLE_URL}' -OutFile '{path}'",
            ],
            check=True,
        )


def main() -> None:
    init_db()
    repo_root = Path(__file__).resolve().parents[3]
    output_path = repo_root / "storage" / "output" / str(SAMPLE_ID) / "final.mp4"
    download_sample_video(output_path)

    with SessionLocal() as db:
        source = db.get(VideoSource, SAMPLE_ID)
        if source is None:
            source = VideoSource(
                id=SAMPLE_ID,
                source_url="local://working-sample",
                source_platform="local",
                content_type="story_series",
                topic="Working sample video",
                summary="Local sample with a real playable MP4 preview.",
                has_music=False,
                viral_score=7,
                vietnam_fit_score=8,
                localization_ease=8,
                final_score=8.0,
                suggested_treatment="dubbing",
                status="approved",
            )
            db.add(source)

        if db.query(RiskAssessment).filter(RiskAssessment.source_id == SAMPLE_ID).first() is None:
            db.add(
                RiskAssessment(
                    source_id=SAMPLE_ID,
                    risk_score=1,
                    risk_level="low",
                    music_detected=False,
                    flags={"items": []},
                    recommendation="allow",
                    explanation="Local working sample for UI preview.",
                    requires_manual_review=False,
                )
            )

        job = db.get(VideoJob, SAMPLE_ID)
        if job is None:
            job = VideoJob(id=SAMPLE_ID, source_id=SAMPLE_ID)
            db.add(job)
        job.input_url = "local://working-sample"
        job.mode = "dubbing"
        job.tts_voice = "vi-VN-HoaiMyNeural"
        job.platform_targets = ["youtube", "tiktok"]
        job.status = "success"
        job.current_step = "completed"
        job.progress_percent = 100
        job.completed_at = datetime.now(timezone.utc)
        job.duration = 5
        job.resolution = "960x540"
        job.fps = 30

        output = db.get(OutputVideo, SAMPLE_ID)
        if output is None:
            output = OutputVideo(id=SAMPLE_ID, job_id=SAMPLE_ID)
            db.add(output)
        output.output_path = str(output_path)
        output.duration = 5
        output.file_size_mb = round(output_path.stat().st_size / (1024 * 1024), 2)
        output.title = "Working sample preview"
        output.description = "A real local MP4 wired through the CN2VN review and publishing screen."
        output.hashtags = ["cn2vn", "sample"]
        output.upload_status = "pending"
        output.metadata_edited = True

        if not db.query(TranscriptSegment).filter(TranscriptSegment.job_id == SAMPLE_ID).first():
            db.add_all(
                [
                    TranscriptSegment(
                        job_id=SAMPLE_ID,
                        segment_index=0,
                        start_time=0,
                        end_time=2.5,
                        text_zh="本地预览样片",
                        text_vi="Mau xem truoc chay truc tiep trong app",
                    ),
                    TranscriptSegment(
                        job_id=SAMPLE_ID,
                        segment_index=1,
                        start_time=2.5,
                        end_time=5,
                        text_zh="视频已经准备好",
                        text_vi="Video da san sang de review",
                    ),
                ]
            )

        db.commit()

    set_job_progress(str(SAMPLE_ID), "completed", 100)
    print(str(SAMPLE_ID))
    print(output_path)


if __name__ == "__main__":
    os.environ.setdefault("YOUTUBE_DRY_RUN", "true")
    main()
