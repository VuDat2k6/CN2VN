from pathlib import Path

from pipeline.background import prepare_background_audio


def test_prepare_background_demucs_falls_back_to_duck(tmp_path, monkeypatch) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"audio")

    monkeypatch.setattr("pipeline.background.importlib.util.find_spec", lambda _: None)

    def fake_run_ffmpeg(args: list[str]):
        Path(args[-1]).write_bytes(b"ducked")

    monkeypatch.setattr("pipeline.background.run_ffmpeg", fake_run_ffmpeg)

    result = prepare_background_audio(audio, tmp_path / "background", mode="demucs")

    assert result.mode == "duck"
    assert result.background_path.exists()
    assert result.warning and result.warning.startswith("demucs_fallback:")
