from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ApiEnvelope(BaseModel):
    data: object
    error: object | None = None
    meta: dict = Field(default_factory=dict)


def ok(data: object, meta: dict | None = None) -> dict:
    return {"data": data, "error": None, "meta": meta or {}}


class CreateJobRequest(BaseModel):
    source_id: UUID | None = None
    input_url: str | None = None
    mode: str = "dubbing"
    tts_voice: str = "vi-VN-HoaiMyNeural"
    voiceover_mode: bool = True
    transcript_source: Literal["asr", "ocr", "hybrid"] = "hybrid"
    original_volume: float = Field(default=0.08, ge=0.0, le=1.5)
    dubbed_volume: float = Field(default=1.0, ge=0.0, le=2.0)
    bgm_volume: float = Field(default=0.08, ge=0.0, le=1.0)
    platform_targets: list[str] = Field(default_factory=lambda: ["youtube", "tiktok"])
    auto_split: bool = False
    risk_score: int = Field(default=0, ge=0, le=10)
    risk_acknowledged: bool = False
    risk_reason: str | None = None


class TranscriptUpdate(BaseModel):
    text_vi: str = Field(min_length=1)


class RiskCheckRequest(BaseModel):
    source_id: UUID
    title: str = ""
    description: str = ""
    has_watermark: bool = False
    llm_flags: list[str] = Field(default_factory=list)


class SourceSearchRequest(BaseModel):
    niche: str
    content_type: str = "story_series"
    platform: str = "bilibili"
    max_risk: int = Field(default=5, ge=0, le=10)
    exclude_music: bool = True


class SourceApproveRequest(BaseModel):
    acknowledged: bool = True
    reason: str | None = None


class SeriesCreateRequest(BaseModel):
    series_name: str
    series_type: str = "numbered"
    cn_channel_url: str | None = None
    track_keywords: list[str] = Field(default_factory=list)
    check_interval_hours: int = 12
    auto_create_job: bool = True


class SeriesStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|paused)$")


class OutputMetadataUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    thumbnail_text: str | None = None
    pinned_comment: str | None = None


class OutputUploadRequest(BaseModel):
    platform: str = Field(default="youtube", pattern="^(youtube|tiktok)$")
    privacy: str = Field(default="private", pattern="^private$")


class OutputPublishRequest(BaseModel):
    platform: str = Field(default="youtube", pattern="^youtube$")
    confirm_reviewed: bool = False
