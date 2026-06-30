from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDPrimaryKeyMixin


class TranscriptSegment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "transcript_segments"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_jobs.id", ondelete="CASCADE"))
    segment_index: Mapped[int]
    start_time: Mapped[float] = mapped_column(Numeric(10, 3))
    end_time: Mapped[float] = mapped_column(Numeric(10, 3))
    text_zh: Mapped[str | None] = mapped_column(Text)
    text_vi: Mapped[str | None] = mapped_column(Text)
    text_vi_adjusted: Mapped[str | None] = mapped_column(Text)
    asr_confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    speed_factor: Mapped[float | None] = mapped_column(Numeric(5, 3))
    tts_audio_path: Mapped[str | None] = mapped_column(Text)
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False)
