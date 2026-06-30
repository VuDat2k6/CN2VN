from __future__ import annotations

"""Source Agent.

Inputs: niche, content type, platform, max risk, and music exclusion preference.
Outputs: filtered SourceResult candidates plus localization scores for Vietnamese adaptation.
Task: discover low-risk Bilibili story/drama candidates and score their fit before risk approval.
"""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class SourceResult:
    title: str
    source_url: str
    risk_score: int
    final_score: float
    suggested_treatment: str
    suggested_treatment_reason: str = "Dialogue-first story content suitable for Vietnamese dubbing."
    content_type: str = "story_series"
    platform: str = "bilibili"
    description: str = ""
    has_music: bool = False
    episode_count: int = 0


@dataclass(frozen=True)
class ContentScore:
    vietnam_fit_score: int
    localization_ease: int
    final_score: float


def score_source(source_url: str, description: str) -> ContentScore:
    """Score content for Vietnamese localization suitability."""
    text = f"{source_url} {description}".lower()
    vietnam_fit = 8 if any(word in text for word in ["drama", "story", "series", "van phong", "office"]) else 5
    ease = 8 if "music" not in text and "nhac" not in text and "nhạc" not in text else 4
    return ContentScore(vietnam_fit, ease, round(vietnam_fit * 0.6 + ease * 0.4, 2))


def search_sources(niche: str, content_type: str, platform: str, max_risk: int, exclude_music: bool) -> list[SourceResult]:
    """Return real source candidates.

    The app must not fabricate Bilibili BV URLs: fake-looking URLs make the
    download step fail later in a way that is hard for operators to diagnose.
    Set SOURCE_AGENT_FIXTURE_MODE=true only for explicit local fixture testing.
    """
    if os.getenv("SOURCE_AGENT_FIXTURE_MODE", "false").lower() not in {"1", "true", "yes"}:
        return []

    candidates = [
        SourceResult(
            title=f"{niche} story series EP.1",
            source_url=f"https://www.bilibili.com/video/BV{abs(hash(niche)) % 999999}",
            risk_score=3,
            final_score=8.2,
            suggested_treatment="dubbing",
            description=f"Story/drama series about {niche}, dialogue-focused and low music.",
            has_music=False,
            episode_count=12,
        ),
        SourceResult(
            title=f"{niche} idol music clip",
            source_url=f"https://www.bilibili.com/video/BV{abs(hash(niche + 'music')) % 999999}",
            risk_score=8,
            final_score=4.0,
            suggested_treatment="skip",
            description="Music-heavy idol compilation.",
            has_music=True,
            episode_count=1,
        ),
    ]
    return [
        item
        for item in candidates
        if item.risk_score <= max_risk
        and (not exclude_music or not item.has_music)
        and (content_type != "story_series" or item.episode_count > 10)
        and platform == item.platform
    ]
