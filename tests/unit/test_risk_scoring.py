from agents.risk_check_agent import calculate_risk_score, classify_flags, merge_llm_flags, run_risk_check


def test_watermark_and_music_score() -> None:
    flags = classify_flags("contains music", "clip", has_watermark=True)
    assert "watermark_detected" in flags
    assert "copyrighted_music_suspected" in flags
    assert calculate_risk_score(flags) >= 6


def test_risk_9_blocks() -> None:
    result = run_risk_check({"title": "idol tv show", "description": "music reupload", "has_watermark": True})
    assert result.risk_score >= 9
    assert result.status == "blocked"


def test_llm_flags_merge_with_rules() -> None:
    flags = merge_llm_flags(["no_permission_signal"], ["copyrighted_show", "no_permission_signal"])
    assert flags.count("no_permission_signal") == 1
    assert "copyrighted_show" in flags
