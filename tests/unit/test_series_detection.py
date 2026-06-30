from agents.series_tracker_agent import calculate_series_score, check_narrative_continuation, detect_episode_number, generate_series_insight


def test_detect_chinese_episode() -> None:
    assert detect_episode_number("\u529e\u516c\u5ba4 \u7b2c15\u96c6") == 15


def test_detect_ep_pattern() -> None:
    assert detect_episode_number("Office EP.7") == 7


def test_series_score_formula() -> None:
    assert calculate_series_score(10, 5, 0) == 5.5


def test_continuation_thresholds() -> None:
    auto = check_narrative_continuation("series-1", ["office"], {"title": "Office EP.3"})
    confirm = check_narrative_continuation("series-1", ["office"], {"title": "new chapter"})
    skip = check_narrative_continuation("series-1", [], {"title": "random"})
    assert auto.should_add and not auto.needs_confirmation
    assert confirm.should_add and confirm.needs_confirmation
    assert not skip.should_add


def test_generate_series_insight_recommends_continue() -> None:
    insight = generate_series_insight("series-1")
    assert insight.series_score >= 7
    assert insight.recommendation == "continue"
