from pipeline.ffmpeg_utils import atempo_chain


def test_atempo_chain_simple() -> None:
    assert atempo_chain(1.25) == "atempo=1.25"


def test_atempo_chain_splits_large_values() -> None:
    assert "atempo=2" in atempo_chain(4.0)
