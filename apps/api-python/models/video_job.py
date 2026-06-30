from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, Numeric, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class VideoJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "video_jobs"

    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("video_sources.id"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    input_url: Mapped[str | None] = mapped_column(Text)
    input_path: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(50), default="dubbing")
    tts_voice: Mapped[str] = mapped_column(String(100), default="vi-VN-HoaiMyNeural")
    voiceover_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    transcript_source: Mapped[str] = mapped_column(String(20), default="hybrid")
    original_volume: Mapped[float] = mapped_column(Numeric(4, 2), default=0.08)
    dubbed_volume: Mapped[float] = mapped_column(Numeric(4, 2), default=1.0)
    bgm_volume: Mapped[float] = mapped_column(Numeric(4, 2), default=0.08)
    platform_targets: Mapped[list[str] | None] = mapped_column(JSON)
    auto_split: Mapped[bool] = mapped_column(Boolean, default=False)
    duration: Mapped[float | None] = mapped_column(Numeric(8, 2))
    resolution: Mapped[str | None] = mapped_column(String(20))
    fps: Mapped[int | None] = mapped_column(SmallInteger)
    has_audio: Mapped[bool] = mapped_column(Boolean, default=True)
    needs_split: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    current_step: Mapped[str | None] = mapped_column(String(100))
    progress_percent: Mapped[int] = mapped_column(SmallInteger, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(String(100))
    worker_id: Mapped[str | None] = mapped_column(String(100))
    transform_pillarbox: Mapped[bool] = mapped_column(Boolean, default=True)
    transform_logo: Mapped[bool] = mapped_column(Boolean, default=True)
    transform_bgm: Mapped[bool] = mapped_column(Boolean, default=True)
    transform_subtitle: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
