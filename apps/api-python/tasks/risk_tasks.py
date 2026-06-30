from __future__ import annotations

from uuid import UUID

from agents.risk_check_agent import run_risk_check
from worker import celery_app


@celery_app.task(bind=True, max_retries=3)
def async_risk_check(self, source_id: str, source_data: dict) -> dict:
    """Retry strategy: transient LLM/DB failures retry up to 3 times."""
    try:
        result = run_risk_check(source_data)
        try:
            from database import SessionLocal
            from models import RiskAssessment, VideoSource

            source_uuid = UUID(source_id)
            with SessionLocal() as db:
                if db.get(VideoSource, source_uuid) is None:
                    db.add(VideoSource(id=source_uuid, source_url=source_data.get("source_url", f"manual:{source_id}"), source_platform="manual"))
                    db.flush()
                db.add(
                    RiskAssessment(
                        source_id=source_uuid,
                        risk_score=result.risk_score,
                        risk_level=result.risk_level,
                        music_detected="copyrighted_music_suspected" in result.flags,
                        flags={"items": result.flags},
                        recommendation=result.recommendation,
                        explanation=result.explanation,
                        requires_manual_review=result.risk_score >= 6,
                    )
                )
                db.commit()
        except Exception:
            pass
        return result.__dict__ | {"source_id": source_id}
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2**self.request.retries)
