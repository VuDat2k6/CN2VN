from __future__ import annotations

"""Series Tracker Agent.

Inputs: series identifiers, known episode context, new video metadata, and platform metrics.
Outputs: episode detection, continuation decisions, and SeriesInsight recommendations.
Task: track story series health and decide whether new episodes should be added, reviewed, or skipped.
"""

import re
from dataclasses import dataclass
from typing import Optional


EPISODE_PATTERNS = [
    re.compile(r"\u7b2c\s*(\d+)\s*\u96c6"),
    re.compile(r"EP\.?\s*(\d+)", re.IGNORECASE),
    re.compile(r"S\d+E(\d+)", re.IGNORECASE),
    re.compile(r"(?:tap|t\u1eadp)\s*(\d+)", re.IGNORECASE),
]


@dataclass(frozen=True)
class ContinuationResult:
    confidence: float
    needs_confirmation: bool
    should_add: bool
    reason: str


@dataclass(frozen=True)
class SeriesInsight:
    series_score: float
    series_health: str
    vn_trend: str
    recommendation: str
    insights: dict
    raw_data: dict


def detect_episode_number(title: str) -> Optional[int]:
    """Detect numbered episodes from Chinese, EP.N, S01E07, or Vietnamese title patterns."""
    for pattern in EPISODE_PATTERNS:
        match = pattern.search(title)
        if match:
            return int(match.group(1))
    return None


def check_narrative_continuation(series_id: str, known_episodes: list[str], new_video: dict) -> ContinuationResult:
    """Classify whether a new video continues a narrative series."""
    title = str(new_video.get("title", ""))
    description = str(new_video.get("description", "")).lower()
    if detect_episode_number(title):
        confidence = 0.9
    elif any(keyword.lower() in f"{title} {description}".lower() for keyword in known_episodes):
        confidence = 0.85
    elif known_episodes:
        confidence = 0.65
    else:
        confidence = 0.55
    return ContinuationResult(
        confidence=confidence,
        needs_confirmation=0.60 <= confidence < 0.85,
        should_add=confidence >= 0.60,
        reason=f"Continuation confidence for {series_id}: {confidence:.2f}",
    )


def calculate_series_score(cn_score: float, vn_trend: float, health: float) -> float:
    return round(cn_score * 0.35 + vn_trend * 0.40 + health * 0.25, 2)


def fetch_bilibili_metrics(series_id: str) -> dict:
    """Stub for public Bilibili metrics collection; replace with HTTP client in production."""
    return {"series_id": series_id, "views": 18000, "likes": 1200, "comments": 220, "score": 7.5}


def fetch_youtube_metrics(series_id: str) -> dict:
    """Stub for YouTube Data API metrics collection."""
    return {"series_id": series_id, "views": 6500, "likes": 500, "trend_score": 7.0}


def generate_series_insight(series_id: str) -> SeriesInsight:
    cn_metrics = fetch_bilibili_metrics(series_id)
    vn_metrics = fetch_youtube_metrics(series_id)
    health_score = 8.0 if cn_metrics["views"] >= 10000 else 5.0
    score = calculate_series_score(float(cn_metrics["score"]), float(vn_metrics["trend_score"]), health_score)
    recommendation = "continue" if score >= 7 else "review_manually" if score >= 5 else "pause"
    return SeriesInsight(
        series_score=score,
        series_health="strong" if score >= 7 else "stable" if score >= 5 else "declining",
        vn_trend="up" if vn_metrics["trend_score"] >= 7 else "flat",
        recommendation=recommendation,
        insights={
            "summary_vi": "Series co tin hieu tot, nen tiep tuc theo doi va tao job khi risk thap.",
            "best_next_action": recommendation,
        },
        raw_data={"cn": cn_metrics, "vn": vn_metrics},
    )
