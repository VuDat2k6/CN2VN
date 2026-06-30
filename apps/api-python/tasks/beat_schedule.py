from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from agents.series_tracker_agent import generate_series_insight
from worker import celery_app


def latest_source_risk(db, source_id) -> int:
    from models import RiskAssessment
    from sqlalchemy import select

    risk = db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.source_id == source_id)
        .order_by(RiskAssessment.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return int(risk.risk_score) if risk and risk.risk_score is not None else 0


@celery_app.task(bind=True, max_retries=3)
def check_one_series(self, series_id: str) -> dict:
    """Retry strategy: each series check retries independently."""
    try:
        from database import SessionLocal
        from models import SeriesInsight, SeriesTracker, VideoJob, VideoSource

        insight = generate_series_insight(series_id)
        now = datetime.now(timezone.utc)
        with SessionLocal() as db:
            tracker = db.get(SeriesTracker, UUID(series_id))
            if tracker is None:
                return {"series_id": series_id, "status": "missing"}

            tracker.last_checked_at = now
            tracker.next_check_at = now + timedelta(hours=int(tracker.check_interval_hours or 12))
            tracker.series_score = insight.series_score
            tracker.series_health = insight.series_health

            record = SeriesInsight(
                series_id=tracker.id,
                series_score=insight.series_score,
                series_health=insight.series_health,
                vn_trend=insight.vn_trend,
                insights=insight.insights,
                recommendation=insight.recommendation,
                raw_data=insight.raw_data,
            )
            db.add(record)

            auto_job_created = False
            if tracker.auto_create_job and insight.series_score >= 7:
                source = VideoSource(
                    source_url=f"{tracker.cn_channel_url or 'manual://series'}/{tracker.id}/latest",
                    source_platform=tracker.cn_platform,
                    content_type=tracker.content_type,
                    series_name=tracker.series_name,
                    niche=tracker.niche,
                    summary="Auto-detected candidate from series tracker.",
                    status="suggested",
                )
                db.add(source)
                db.flush()
                if latest_source_risk(db, source.id) < 6:
                    db.add(
                        VideoJob(
                            source_id=source.id,
                            input_url=source.source_url,
                            mode=tracker.job_mode,
                            tts_voice=tracker.job_tts_voice,
                            platform_targets=tracker.job_platform_targets,
                            status="pending",
                            current_step="pending_risk_check",
                            progress_percent=0,
                        )
                    )
                    auto_job_created = True
            db.commit()
        return insight.__dict__ | {"series_id": series_id, "auto_job_created": auto_job_created}
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2**self.request.retries)


@celery_app.task
def check_active_series() -> list[str]:
    """Retry strategy: scheduler fan-out is idempotent; each child series task owns retries."""
    from database import SessionLocal
    from models import SeriesTracker
    from sqlalchemy import select

    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        trackers = db.execute(
            select(SeriesTracker).where(
                SeriesTracker.status == "active",
                (SeriesTracker.next_check_at == None) | (SeriesTracker.next_check_at <= now),  # noqa: E711
            )
        ).scalars().all()
        ids = [str(tracker.id) for tracker in trackers]
    for series_id in ids:
        check_one_series.delay(series_id)
    return ids
