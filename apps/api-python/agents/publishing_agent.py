from __future__ import annotations

"""Publishing Agent.

Inputs: output video id, metadata, file path, YouTube client/credentials, and review confirmation.
Outputs: private upload records, public publish results, or TikTok manual upload notifications.
Task: enforce private-first YouTube upload and reviewed-only public publishing.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from models import OutputVideo, PublishRecord
from publishing.youtube_auth import build_youtube_client


@dataclass(frozen=True)
class PublishResult:
    platform_video_id: str
    platform_url: str
    privacy_status: str
    status: str = "ok"
    retry_after_seconds: int | None = None


def _call_insert(client: Any, output_video_id: str, metadata: dict, file_path: str | None, privacy: str) -> dict:
    if hasattr(client, "insert_video"):
        return client.insert_video(metadata | {"output_video_id": output_video_id}, file_path, privacy)

    from googleapiclient.http import MediaFileUpload

    body = {"snippet": metadata, "status": {"privacyStatus": privacy}}
    media = MediaFileUpload(file_path, resumable=True) if file_path else None
    request = client.videos().insert(part="snippet,status", body=body, media_body=media)
    return request.execute()


def _call_update(client: Any, platform_video_id: str, privacy: str) -> dict:
    if hasattr(client, "update_privacy"):
        return client.update_privacy(platform_video_id, privacy)

    body = {"id": platform_video_id, "status": {"privacyStatus": privacy}}
    request = client.videos().update(part="status", body=body)
    return request.execute()


def _save_upload_record(db: Session | None, output_video_id: str, result: PublishResult, response: dict) -> None:
    if db is None:
        return
    output_uuid = UUID(output_video_id)
    output = db.get(OutputVideo, output_uuid)
    if output is None:
        output = OutputVideo(id=output_uuid, upload_status="pending")
        db.add(output)
        db.flush()
    output.upload_status = "uploaded_private"
    db.add(
        PublishRecord(
            output_video_id=output.id,
            platform="youtube",
            platform_video_id=result.platform_video_id,
            platform_url=result.platform_url,
            privacy_status=result.privacy_status,
            platform_response=response,
        )
    )
    db.commit()


def upload_to_youtube(
    output_video_id: str,
    metadata: dict,
    privacy: str = "private",
    *,
    file_path: str | None = None,
    db: Session | None = None,
    youtube_client: Any | None = None,
) -> PublishResult:
    """Upload with private privacy first and persist the resulting publish record when DB is provided."""
    if privacy != "private":
        raise ValueError("YouTube uploads must start as private")

    client = youtube_client or build_youtube_client()
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = _call_insert(client, output_video_id, metadata, file_path, "private")
            video_id = str(response["id"])
            result = PublishResult(video_id, response.get("studioUrl") or f"https://studio.youtube.com/video/{video_id}", "private")
            _save_upload_record(db, output_video_id, result, response)
            return result
        except Exception as exc:
            message = str(exc).lower()
            if "quota" in message:
                return PublishResult("", "", "private", status="queued_retry", retry_after_seconds=3600)
            last_error = exc
            if attempt < 2:
                sleep(2**attempt)
    raise RuntimeError(f"youtube_upload_failed: {last_error}") from last_error


def publish_youtube(
    platform_video_id: str,
    privacy: str = "public",
    confirm_reviewed: bool = False,
    *,
    db: Session | None = None,
    output_video_id: str | None = None,
    youtube_client: Any | None = None,
) -> PublishResult:
    if not confirm_reviewed:
        raise ValueError("confirm_reviewed_required")
    client = youtube_client or build_youtube_client()
    response = _call_update(client, platform_video_id, privacy)
    result = PublishResult(
        platform_video_id,
        response.get("watchUrl") or f"https://youtube.com/watch?v={platform_video_id}",
        privacy,
    )
    if db is not None and output_video_id is not None:
        output_uuid = UUID(output_video_id)
        output = db.get(OutputVideo, output_uuid)
        if output is not None:
            output.upload_status = "published"
        record = (
            db.query(PublishRecord)
            .filter(PublishRecord.output_video_id == output_uuid, PublishRecord.platform_video_id == platform_video_id)
            .order_by(PublishRecord.created_at.desc())
            .first()
        )
        if record is not None:
            record.privacy_status = privacy
            record.platform_url = result.platform_url
            record.published_at = datetime.now(timezone.utc)
            record.platform_response = response
        db.commit()
    return result


def tiktok_file_ready_notification(output_video_id: str, file_path: Path) -> dict:
    return {
        "type": "manual_required",
        "output_video_id": output_video_id,
        "file_path": str(file_path),
        "instructions": "Upload this file manually via TikTok Studio.",
    }
