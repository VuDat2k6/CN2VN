import pytest

from agents.risk_check_agent import run_risk_check


@pytest.mark.e2e
def test_risk_check_blocks_critical_content() -> None:
    result = run_risk_check({"title": "idol tv show", "description": "music reupload", "has_watermark": True})
    assert result.recommendation == "block"


@pytest.mark.e2e
def test_low_risk_content_allowed() -> None:
    result = run_risk_check({"title": "office story ep1", "description": "original dialogue drama", "has_watermark": False})
    assert result.risk_score < 6
