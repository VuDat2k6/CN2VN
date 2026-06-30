from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, Numeric, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SeriesTracker(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "series_trackers"

    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    series_name: Mapped[str] = mapped_column(String(500))
    series_name_vn: Mapped[str | None] = mapped_column(String(500))
    series_type: Mapped[str] = mapped_column(String(50), default="numbered")
    cn_channel_url: Mapped[str | None] = mapped_column(Text)
    cn_platform: Mapped[str] = mapped_column(String(50), default="bilibili")
    track_keywords: Mapped[list[str] | None] = mapped_column(JSON)
    niche: Mapped[str | None] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50), default="story_series")
    auto_create_job: Mapped[bool] = mapped_column(Boolean, default=True)
    job_mode: Mapped[str] = mapped_column(String(50), default="dubbing")
    job_tts_voice: Mapped[str] = mapped_column(String(100), default="vi-VN-HoaiMyNeural")
    job_platform_targets: Mapped[list[str] | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(50), default="active")
    check_interval_hours: Mapped[int] = mapped_column(SmallInteger, default=12)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    total_episodes_cn: Mapped[int] = mapped_column(SmallInteger, default=0)
    total_episodes_vn: Mapped[int] = mapped_column(SmallInteger, default=0)
    series_health: Mapped[str | None] = mapped_column(String(20))
    series_score: Mapped[float | None] = mapped_column(Numeric(4, 2))


class SeriesEpisode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "series_episodes"

    series_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("series_trackers.id", ondelete="CASCADE"))
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("video_sources.id"))
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("video_jobs.id"))
    episode_number: Mapped[int | None] = mapped_column(SmallInteger)
    cn_url: Mapped[str] = mapped_column(Text)
    cn_title: Mapped[str | None] = mapped_column(Text)
    is_continuation_confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    cn_views: Mapped[int] = mapped_column(default=0)
    cn_likes: Mapped[int] = mapped_column(default=0)
    cn_comments: Mapped[int] = mapped_column(default=0)
    vn_views: Mapped[int] = mapped_column(default=0)
    vn_likes: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(50), default="detected")
    needs_confirmation: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SeriesInsight(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "series_insights"

    series_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("series_trackers.id", ondelete="CASCADE"))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    series_score: Mapped[float | None] = mapped_column(Numeric(4, 2))
    series_health: Mapped[str | None] = mapped_column(String(20))
    vn_trend: Mapped[str | None] = mapped_column(String(20))
    insights: Mapped[dict | None] = mapped_column(JSON)
    recommendation: Mapped[str | None] = mapped_column(String(50))
    best_episode_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("series_episodes.id"))
    raw_data: Mapped[dict | None] = mapped_column(JSON)
