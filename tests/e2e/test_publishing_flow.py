from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from agents.publishing_agent import tiktok_file_ready_notification, upload_to_youtube
from database import SessionLocal, init_db
from main import app
from models import AuditLog, OutputVideo, PublishRecord


def client() -> TestClient:
    init_db()
    return TestClient(app)


def create_output(status: str = "pending") -> str:
    init_db()
    with SessionLocal() as db:
        output = OutputVideo(
            output_path="storage/output/test/final.mp4",
            title="Demo title",
            description="Demo description",
            hashtags=["demo"],
            upload_status=status,
        )
        db.add(output)
        db.commit()
        db.refresh(output)
        return str(output.id)


@pytest.mark.e2e
def test_cannot_publish_without_private_upload() -> None:
    output_id = create_output("approved")
    response = client().post(f"/output-videos/{output_id}/publish", json={"platform": "youtube", "confirm_reviewed": True})
    assert response.status_code == 400
    assert response.json()["detail"] == "upload_private_required"


@pytest.mark.e2e
def test_cannot_publish_without_confirm_reviewed() -> None:
    api = client()
    output_id = create_output("pending")
    assert api.post(f"/output-videos/{output_id}/approve").status_code == 200
    assert api.post(f"/output-videos/{output_id}/upload", json={"platform": "youtube", "privacy": "private"}).status_code == 200

    missing = api.post(f"/output-videos/{output_id}/publish", json={"platform": "youtube"})
    false_value = api.post(f"/output-videos/{output_id}/publish", json={"platform": "youtube", "confirm_reviewed": False})

    assert missing.status_code == 400
    assert false_value.status_code == 400
    assert missing.json()["detail"] == "confirm_reviewed_required"
    assert false_value.json()["detail"] == "confirm_reviewed_required"


@pytest.mark.e2e
def test_publish_success_with_proper_flow() -> None:
    api = client()
    output_id = create_output("pending")
    assert api.patch(f"/output-videos/{output_id}/metadata", json={"title": "Ready", "hashtags": ["cn2vn"]}).status_code == 200
    assert api.post(f"/output-videos/{output_id}/approve").status_code == 200
    upload = api.post(f"/output-videos/{output_id}/upload", json={"platform": "youtube", "privacy": "private"})
    publish = api.post(f"/output-videos/{output_id}/publish", json={"platform": "youtube", "confirm_reviewed": True})

    assert upload.status_code == 200
    assert upload.json()["data"]["privacy_status"] == "private"
    assert publish.status_code == 200
    assert publish.json()["data"]["privacy_status"] == "public"

    with SessionLocal() as db:
        output = db.get(OutputVideo, uuid.UUID(output_id))
        logs = db.query(AuditLog).filter(AuditLog.action == "video_published").all()
        assert output is not None
        assert output.upload_status == "published"
        assert logs


@pytest.mark.e2e
def test_tiktok_manual_notification() -> None:
    notice = tiktok_file_ready_notification("out-1", "storage/output/out-1/final.mp4")
    assert notice["type"] == "manual_required"
    assert "TikTok Studio" in notice["instructions"]


@pytest.mark.e2e
def test_youtube_upload_private_by_default_and_records_db() -> None:
    output_id = create_output("approved")
    response = client().post(f"/output-videos/{output_id}/upload", json={"platform": "youtube"})
    assert response.status_code == 200
    assert response.json()["data"]["privacy_status"] == "private"

    with SessionLocal() as db:
        records = db.query(PublishRecord).filter(PublishRecord.output_video_id == uuid.UUID(output_id)).all()
        assert records
        assert records[-1].privacy_status == "private"


@pytest.mark.e2e
def test_youtube_upload_rejects_public_privacy() -> None:
    output_id = create_output("approved")
    response = client().post(f"/output-videos/{output_id}/upload", json={"platform": "youtube", "privacy": "public"})
    assert response.status_code == 422


@pytest.mark.e2e
def test_output_video_streams_file_when_ready(tmp_path) -> None:
    media = tmp_path / "final.mp4"
    media.write_bytes(b"fake mp4 bytes")
    init_db()
    with SessionLocal() as db:
        output = OutputVideo(output_path=str(media), upload_status="pending")
        db.add(output)
        db.commit()
        db.refresh(output)
        output_id = str(output.id)

    response = client().get(f"/output-videos/{output_id}/stream")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("video/mp4")


@pytest.mark.e2e
def test_agent_upload_requires_private_even_without_api() -> None:
    with pytest.raises(ValueError):
        upload_to_youtube("out-1", {"title": "demo"}, privacy="public")
