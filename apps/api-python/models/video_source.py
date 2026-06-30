from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, Numeric, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class VideoSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "video_sources"

    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_platform: Mapped[str | None] = mapped_column(String(50))
    content_type: Mapped[str | None] = mapped_column(String(50))
    series_name: Mapped[str | None] = mapped_column(String(500))
    episode_label: Mapped[str | None] = mapped_column(String(100))
    topic: Mapped[str | None] = mapped_column(String(500))
    niche: Mapped[str | None] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text)
    has_music: Mapped[bool | None] = mapped_column(Boolean)
    viral_score: Mapped[int | None] = mapped_column(SmallInteger)
    vietnam_fit_score: Mapped[int | None] = mapped_column(SmallInteger)
    localization_ease: Mapped[int | None] = mapped_column(SmallInteger)
    final_score: Mapped[float | None] = mapped_column(Numeric(4, 2))
    suggested_treatment: Mapped[str | None] = mapped_column(String(50))
    title_ideas: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(50), default="suggested")


class RiskAssessment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "risk_assessments"

    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("video_sources.id"))
    job_id: Mapped[uuid.UUID | None]
    risk_score: Mapped[int | None] = mapped_column(SmallInteger)
    risk_level: Mapped[str | None] = mapped_column(String(20))
    music_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    flags: Mapped[dict | None] = mapped_column(JSON)
    recommendation: Mapped[str | None] = mapped_column(String(50))
    explanation: Mapped[str | None] = mapped_column(Text)
    requires_manual_review: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
