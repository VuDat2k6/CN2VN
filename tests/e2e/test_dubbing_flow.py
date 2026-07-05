import pytest

from pipeline.sync import clamp_speed_factor


@pytest.mark.e2e
def test_dubbing_timing_guard() -> None:
    assert 0.75 <= clamp_speed_factor(3000, 1000) <= 1.6
