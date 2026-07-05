from pipeline.asr import ASRSegment, asr_settings, average_confidence, validate_asr_confidence


def test_average_confidence() -> None:
    segments = [
        ASRSegment(0, 0.0, 1.0, "a", 0.8),
        ASRSegment(1, 1.0, 2.0, "b", 0.6),
    ]
    assert average_confidence(segments) == 0.7


def test_validate_low_confidence_warns() -> None:
    warnings = validate_asr_confidence([ASRSegment(0, 0.0, 1.0, "a", 0.5)])
    assert warnings


def test_asr_settings_reads_env(monkeypatch) -> None:
    monkeypatch.setenv("WHISPER_MODEL", "base")
    monkeypatch.setenv("WHISPER_DEVICE", "cpu")
    monkeypatch.setenv("WHISPER_COMPUTE_TYPE", "int8")
    monkeypatch.setenv("WHISPER_INITIAL_PROMPT", "泰拉 金手指")

    settings = asr_settings()

    assert settings.model_name == "base"
    assert settings.device == "cpu"
    assert settings.compute_type == "int8"
    assert settings.initial_prompt == "泰拉 金手指"
