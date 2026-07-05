from __future__ import annotations

import uuid
import os
import json
from pathlib import Path

from fastapi.testclient import TestClient

os.environ["MAX_JOBS_PER_USER_PER_DAY"] = "0"

from database import SessionLocal, init_db
from main import app
from models import AuditLog, RiskAssessment, TranscriptSegment, VideoJob, VideoSource


def client() -> TestClient:
    init_db()
    return TestClient(app)


def test_create_job_persists_to_db() -> None:
    response = client().post("/jobs", json={"input_url": "https://example.com/video", "mode": "dubbing"})
    assert response.status_code == 200
    job_id = response.json()["data"]["id"]
    with SessionLocal() as db:
        job = db.get(VideoJob, uuid.UUID(job_id))
        assert job is not None
        assert job.mode == "dubbing"


def test_create_job_persists_audio_mix_settings() -> None:
    response = client().post(
        "/jobs",
        json={
            "input_url": "https://example.com/video",
            "mode": "dubbing",
            "transcript_source": "ocr",
            "original_volume": 0.25,
            "dubbed_volume": 1.15,
            "bgm_volume": 0.05,
        },
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["original_volume"] == 0.25
    assert data["dubbed_volume"] == 1.15
    assert data["bgm_volume"] == 0.05
    assert data["transcript_source"] == "ocr"
    with SessionLocal() as db:
        job = db.get(VideoJob, uuid.UUID(data["id"]))
        assert job is not None
        assert job.transcript_source == "ocr"
        assert float(job.original_volume) == 0.25
        assert float(job.dubbed_volume) == 1.15
        assert float(job.bgm_volume) == 0.05


def test_create_job_blocks_critical_risk() -> None:
    response = client().post("/jobs", json={"risk_score": 9, "mode": "dubbing"})
    assert response.status_code == 400
    assert response.json()["detail"] == "risk_blocked"


def test_transcript_patch_updates_db() -> None:
    with SessionLocal() as db:
        job = VideoJob(mode="dubbing", status="pending")
        db.add(job)
        db.commit()
        db.refresh(job)
        segment = TranscriptSegment(job_id=job.id, segment_index=0, start_time=0, end_time=1, text_zh="你好", text_vi="old")
        db.add(segment)
        db.commit()
        db.refresh(segment)
        job_id = str(job.id)
        segment_id = str(segment.id)

    response = client().patch(f"/jobs/{job_id}/transcript/{segment_id}", json={"text_vi": "Xin chao"})
    assert response.status_code == 200
    assert response.json()["data"]["text_vi"] == "Xin chao"
    assert response.json()["data"]["is_edited"] is True


def test_transcript_endpoint_falls_back_to_processing_json() -> None:
    api = client()
    job_id = uuid.uuid4()
    work_dir = Path("storage") / "processing" / str(job_id)
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "transcript_segments.json").write_text(
        json.dumps([{"index": 0, "start": 1.0, "end": 2.0, "text_zh": "你好", "confidence": 0.9}], ensure_ascii=False),
        encoding="utf-8",
    )
    (work_dir / "translations.json").write_text(
        json.dumps([{"index": 0, "text_zh": "你好", "text_vi": "Xin chào"}], ensure_ascii=False),
        encoding="utf-8",
    )

    response = api.get(f"/jobs/{job_id}/transcript")

    assert response.status_code == 200
    assert response.json()["data"][0]["segment_index"] == 0
    assert response.json()["data"][0]["text_zh"] == "你好"
    assert response.json()["data"][0]["text_vi"] == "Xin chào"


def test_transcript_endpoint_marks_translation_review_flags() -> None:
    api = client()
    job_id = uuid.uuid4()
    work_dir = Path("storage") / "processing" / str(job_id)
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "transcript_segments.json").write_text(
        json.dumps([{"index": 5, "start": 1.0, "end": 2.0, "text_zh": "hello", "confidence": 0.9}], ensure_ascii=False),
        encoding="utf-8",
    )
    (work_dir / "translations.json").write_text(
        json.dumps([{"index": 5, "text_zh": "hello", "text_vi": "[VI]"}], ensure_ascii=False),
        encoding="utf-8",
    )

    response = api.get(f"/jobs/{job_id}/transcript")

    assert response.status_code == 200
    item = response.json()["data"][0]
    assert item["needs_review"] is True
    assert "placeholder_marker" in item["review_reasons"]
    assert "unusable_translation" in item["review_reasons"]


def test_series_create_and_list() -> None:
    api = client()
    response = api.post("/series", json={"series_name": "Office Workers", "track_keywords": ["office"]})
    assert response.status_code == 200
    series_id = response.json()["data"]["id"]
    list_response = api.get("/series")
    assert list_response.status_code == 200
    assert any(item["id"] == series_id for item in list_response.json()["data"])


def test_series_check_now_persists_insight() -> None:
    api = client()
    response = api.post("/series", json={"series_name": "Office Workers", "track_keywords": ["office"]})
    series_id = response.json()["data"]["id"]
    check = api.post(f"/series/{series_id}/check-now")
    assert check.status_code == 200
    latest = api.get(f"/series/{series_id}/insights/latest")
    assert latest.status_code == 200
    assert latest.json()["data"]["recommendation"] in {"continue", "review_manually", "pause"}


def test_source_search_and_approve_audit() -> None:
    api = client()
    response = api.post("/sources/search", json={"niche": "office", "content_type": "story_series", "max_risk": 5})
    assert response.status_code == 200
    assert response.json()["data"] == []

    with SessionLocal() as db:
        source = VideoSource(source_url="https://www.bilibili.com/video/BV1real", source_platform="bilibili")
        db.add(source)
        db.flush()
        db.add(
            RiskAssessment(
                source_id=source.id,
                risk_score=3,
                risk_level="low",
                recommendation="allow",
                requires_manual_review=False,
            )
        )
        db.commit()
        db.refresh(source)
        source_id = str(source.id)

    with SessionLocal() as db:
        risk = db.query(RiskAssessment).filter(RiskAssessment.source_id == uuid.UUID(source_id)).first()
        assert risk is not None
        assert risk.risk_score is not None
    approve = api.post(f"/sources/{source_id}/approve", json={"acknowledged": True})
    assert approve.status_code == 200
    assert approve.json()["data"]["status"] == "approved"
    with SessionLocal() as db:
        logs = db.query(AuditLog).filter(AuditLog.action == "source_approved").all()
        assert logs


def test_medium_risk_job_requires_acknowledgement() -> None:
    response = client().post("/jobs", json={"risk_score": 6, "mode": "dubbing"})
    assert response.status_code == 400
    assert response.json()["detail"] == "risk_acknowledgement_required"


def test_job_from_source_requires_db_risk_assessment() -> None:
    with SessionLocal() as db:
        source = VideoSource(source_url="https://example.com/unreviewed", source_platform="manual")
        db.add(source)
        db.commit()
        db.refresh(source)
        source_id = str(source.id)

    response = client().post("/jobs", json={"source_id": source_id, "risk_score": 0, "mode": "dubbing"})
    assert response.status_code == 400
    assert response.json()["detail"] == "risk_check_required"
