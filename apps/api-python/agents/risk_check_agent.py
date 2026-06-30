from __future__ import annotations

"""Risk Check Agent.

Inputs: source metadata such as title, description, watermark signal, and optional LLM flags.
Outputs: a RiskAssessmentResult with score, level, flags, recommendation, and review requirement.
Task: enforce copyright/platform safety gates before sources can be approved or converted into jobs.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RiskAssessmentResult:
    risk_score: int
    risk_level: str
    flags: list[str]
    recommendation: str
    explanation: str
    status: str
    requires_manual_review: bool


FLAG_SCORES = {
    "watermark_detected": 2,
    "copyrighted_music_suspected": 4,
    "copyrighted_show": 5,
    "idol_content": 2,
    "no_added_value": 3,
    "no_permission_signal": 2,
}


def classify_flags(description: str, title: str, has_watermark: bool = False) -> list[str]:
    """Classify copyright and platform-risk flags from source metadata."""
    text = f"{title} {description}".lower()
    flags: list[str] = []
    if has_watermark or "watermark" in text or "logo" in text or "水印" in text:
        flags.append("watermark_detected")
    if "music" in text or "nhac" in text or "nhạc" in text or "ost" in text or "song" in text:
        flags.append("copyrighted_music_suspected")
    if "show" in text or "tv" in text or "copyright" in text or "phim ban quyen" in text or "bản quyền" in text:
        flags.append("copyrighted_show")
    if "idol" in text or "celebrity" in text:
        flags.append("idol_content")
    if "reupload" in text or "no edit" in text or "raw clip" in text:
        flags.append("no_added_value")
    if "permission" not in text and "license" not in text:
        flags.append("no_permission_signal")
    return flags


def merge_llm_flags(rule_flags: list[str], llm_flags: list[str] | None = None) -> list[str]:
    """Merge LLM-suggested flags with deterministic rules without duplicates."""
    return sorted(set(rule_flags).union(llm_flags or []))


def calculate_risk_score(flags: list[str]) -> int:
    return min(10, sum(FLAG_SCORES.get(flag, 0) for flag in set(flags)))


def risk_level(score: int) -> str:
    if score >= 9:
        return "critical"
    if score >= 6:
        return "high"
    if score >= 3:
        return "medium"
    return "low"


def recommendation_for_score(score: int) -> str:
    if score >= 9:
        return "block"
    if score >= 6:
        return "warn"
    return "allow"


def run_risk_check(source_data: dict) -> RiskAssessmentResult:
    rule_flags = classify_flags(
        str(source_data.get("description", "")),
        str(source_data.get("title", "")),
        bool(source_data.get("has_watermark", False)),
    )
    flags = merge_llm_flags(rule_flags, source_data.get("llm_flags"))
    score = calculate_risk_score(flags)
    recommendation = recommendation_for_score(score)
    return RiskAssessmentResult(
        risk_score=score,
        risk_level=risk_level(score),
        flags=flags,
        recommendation=recommendation,
        explanation=f"Rule-based risk score {score}/10 from {len(flags)} flags.",
        status="blocked" if score >= 9 else "allowed",
        requires_manual_review=score >= 6,
    )
