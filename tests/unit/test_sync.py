import pytest

from pipeline.sync import clamp_speed_factor, gain_for_volume


def test_clamp_speed_factor_bounds() -> None:
    assert clamp_speed_factor(1000, 1000) == 1.0
    assert clamp_speed_factor(100, 1000) == 0.75
    assert clamp_speed_factor(2000, 1000) == 1.4


def test_clamp_rejects_invalid_duration() -> None:
    with pytest.raises(ValueError):
        clamp_speed_factor(1000, 0)


def test_gain_for_volume() -> None:
    assert gain_for_volume(1.0) == 0.0
    assert gain_for_volume(0.0) == -120.0
