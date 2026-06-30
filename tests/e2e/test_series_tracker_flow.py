from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from agents.series_tracker_agent import (
    calculate_series_score,
    check_narrative_continuation,
    detect_episode_number,
    generate_series_insight,
)
from database import SessionLocal, init_db
from main import app
from models import SeriesEpisode, SeriesInsight, SeriesTracker


def client() -> TestClient:
    init_db()
    return TestClient(app)


@pytest.mark.e2e
def test_numbered_chinese_episode_detected() -> None:
    assert detect_episode_number("\u529e\u516c\u5ba4 \u7b2c15\u96c6") == 15


@pytest.mark.e2e
def test_numbered_sxe_episode_detected() -> None:
    assert detect_episode_number("S01E07") == 7


@pytest.mark.e2e
def test_narrative_auto_add_band() -> None:
    result = check_narrative_continuation("series-1", ["office"], {"title": "Office EP.3"})
    assert result.should_add is True
    assert result.needs_confirmation is False


@pytest.mark.e2e
def test_narrative_confirmation_band() -> None:
    result = check_narrative_continuation("series-1", ["ep1"], {"title": "new chapter"})
    assert result.should_add is True
    assert result.needs_confirmation is True


@pytest.mark.e2e
def test_narrative_skip_low_confidence() -> None:
    result = check_narrative_continuation("series-1", [], {"title": "random clip"})
    assert result.should_add is False


@pytest.mark.e2e
def test_series_score_formula_matches_spec() -> None:
    assert calculate_series_score(8, 7, 6) == 7.1


@pytest.mark.e2e
def test_create_series_schedules_next_check() -> None:
    api = client()
    response = api.post(
        "/series",
        json={"series_name": "Office Workers", "track_keywords": ["office"], "check_interval_hours": 6},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "active"
    assert data["next_check_at"] is not None


@pytest.mark.e2e
def test_pause_and_resume_series() -> None:
    api = client()
    created = api.post("/series", json={"series_name": "Pause Resume"}).json()["data"]
    paused = api.patch(f"/series/{created['id']}/status", json={"status": "paused"})
    resumed = api.patch(f"/series/{created['id']}/status", json={"status": "active"})
    assert paused.status_code == 200
    assert paused.json()["data"]["status"] == "paused"
    assert resumed.status_code == 200
    assert resumed.json()["data"]["status"] == "active"


@pytest.mark.e2e
def test_check_now_persists_insight_and_updates_tracker() -> None:
    api = client()
    series_id = api.post("/series", json={"series_name": "Insight Flow"}).json()["data"]["id"]
    response = api.post(f"/series/{series_id}/check-now")
    assert response.status_code == 200
    assert response.json()["data"]["recommendation"] == "continue"

    with SessionLocal() as db:
        tracker = db.get(SeriesTracker, uuid.UUID(series_id))
        stored = db.query(SeriesInsight).filter(SeriesInsight.series_id == uuid.UUID(series_id)).all()
        assert tracker is not None
        assert tracker.last_checked_at is not None
        assert tracker.series_health == "strong"
        assert stored


@pytest.mark.e2e
def test_latest_insight_is_generated_when_missing() -> None:
    api = client()
    series_id = api.post("/series", json={"series_name": "Latest Insight"}).json()["data"]["id"]
    response = api.get(f"/series/{series_id}/insights/latest")
    assert response.status_code == 200
    assert response.json()["data"]["series_score"] >= 7


@pytest.mark.e2e
def test_confirm_pending_episode() -> None:
    init_db()
    with SessionLocal() as db:
        tracker = SeriesTracker(series_name="Confirm Flow")
        db.add(tracker)
        db.commit()
        db.refresh(tracker)
        episode = SeriesEpisode(
            series_id=tracker.id,
            episode_number=4,
            cn_url="https://www.bilibili.com/video/BV4",
            cn_title="Office EP.4",
            status="detected",
            needs_confirmation=True,
        )
        db.add(episode)
        db.commit()
        db.refresh(episode)
        series_id = str(tracker.id)
        episode_id = str(episode.id)

    response = client().post(f"/series/{series_id}/episodes/{episode_id}/confirm")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "confirmed"
    assert data["needs_confirmation"] is False


@pytest.mark.e2e
def test_generate_series_insight_recommends_continuation() -> None:
    insight = generate_series_insight("series-1")
    assert insight.recommendation == "continue"
    assert insight.raw_data["cn"]["views"] > insight.raw_data["vn"]["views"]
