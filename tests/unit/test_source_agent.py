from agents.source_agent import score_source, search_sources


def test_search_sources_filters_music_when_requested() -> None:
    results = search_sources("office", "story_series", "bilibili", max_risk=10, exclude_music=True)
    assert results == []
    assert all(not result.has_music for result in results)


def test_score_source_prefers_dialogue_series() -> None:
    score = score_source("https://www.bilibili.com/video/BV123", "office story drama series")
    assert score.final_score >= 7
