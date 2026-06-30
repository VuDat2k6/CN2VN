from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, Numeric, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class OutputVideo(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "output_videos"

    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("video_jobs.id"))
    part_number: Mapped[int] = mapped_column(SmallInteger, default=1)
    total_parts: Mapped[int] = mapped_column(SmallInteger, default=1)
    output_path: Mapped[str | None] = mapped_column(Text)
    duration: Mapped[float | None] = mapped_column(Numeric(8, 2))
    file_size_mb: Mapped[float | None] = mapped_column(Numeric(8, 2))
    title: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    hashtags: Mapped[list[str] | None] = mapped_column(JSON)
    thumbnail_text: Mapped[str | None] = mapped_column(String(255))
    pinned_comment: Mapped[str | None] = mapped_column(Text)
    upload_status: Mapped[str] = mapped_column(String(50), default="pending")
    metadata_edited: Mapped[bool] = mapped_column(default=False)


class PublishRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "publish_records"

    output_video_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("output_videos.id"))
    platform: Mapped[str] = mapped_column(String(50))
    platform_video_id: Mapped[str | None] = mapped_column(String(255))
    platform_url: Mapped[str | None] = mapped_column(Text)
    privacy_status: Mapped[str | None] = mapped_column(String(50))
    published_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    platform_response: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
