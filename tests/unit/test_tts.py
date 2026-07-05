import asyncio
import sys
import types
from pathlib import Path

from pipeline.asr import ASRSegment
from pipeline.translate import TranslationSegment
from pipeline.tts import fit_tts_text_to_duration, infer_prosody, synthesize_segment, synthesize_segments


def test_synthesize_segment_uses_silent_fallback_for_empty_output(monkeypatch, tmp_path) -> None:
    class FakeCommunicate:
        def __init__(self, text: str, voice: str, **kwargs) -> None:
            self.text = text
            self.voice = voice
            self.kwargs = kwargs

        async def save(self, path: str) -> None:
            Path(path).write_bytes(b"")

    monkeypatch.setitem(sys.modules, "edge_tts", types.SimpleNamespace(Communicate=FakeCommunicate))
    monkeypatch.setenv("TTS_ALLOW_SILENT_FALLBACK", "true")
    monkeypatch.setenv("TTS_SEGMENT_DELAY_SECONDS", "0")
    monkeypatch.setattr("pipeline.tts._write_silent_audio", lambda output_path: output_path.write_bytes(b"silent") or output_path)

    output_path = asyncio.run(synthesize_segment("xin chao", tmp_path / "segment.mp3"))

    assert output_path.read_bytes() == b"silent"


def test_infer_prosody_detects_question() -> None:
    prosody = infer_prosody("Bạn biết đây là đâu không?", "你知道这是哪里吗")

    assert prosody.tone == "question"
    assert prosody.pitch == "+16Hz"


def test_fit_tts_text_to_duration_shortens_long_line(monkeypatch) -> None:
    monkeypatch.setenv("CN2VN_TTS_MAX_CHARS_PER_SECOND", "10")

    result = fit_tts_text_to_duration("mot hai ba bon nam sau bay tam", 1.0)

    assert len(result) <= 12
    assert result.endswith(".")


def test_synthesize_segments_can_skip_timing_fit(monkeypatch, tmp_path) -> None:
    captured: list[str] = []

    async def fake_synthesize_segment(text: str, output_path: Path, **kwargs):
        captured.append(text)
        output_path.write_bytes(b"audio")
        return output_path

    monkeypatch.setattr("pipeline.tts.synthesize_segment", fake_synthesize_segment)
    monkeypatch.setenv("CN2VN_TTS_MAX_CHARS_PER_SECOND", "10")

    translations = [TranslationSegment(index=0, text_zh="原文", text_vi="mot hai ba bon nam sau bay tam")]
    timings = [ASRSegment(index=0, start=0.0, end=1.0, text_zh="原文", confidence=0.9)]

    asyncio.run(synthesize_segments(translations, tmp_path, timing_segments=timings, fit_to_timing=False))

    assert captured == ["mot hai ba bon nam sau bay tam"]


def test_infer_prosody_detects_serious_tone() -> None:
    prosody = infer_prosody("Thế giới này mất thì đổi thế giới khác", "这个世界没了")

    assert prosody.tone == "serious"
    assert prosody.rate == "-8%"


def test_synthesize_segment_passes_adaptive_prosody_to_edge_tts(monkeypatch, tmp_path) -> None:
    captured = {}

    class FakeCommunicate:
        def __init__(self, text: str, voice: str, **kwargs) -> None:
            captured["text"] = text
            captured["voice"] = voice
            captured.update(kwargs)

        async def save(self, path: str) -> None:
            Path(path).write_bytes(b"audio")

    monkeypatch.setitem(sys.modules, "edge_tts", types.SimpleNamespace(Communicate=FakeCommunicate))
    monkeypatch.setenv("TTS_DEFAULT_VOICE", "vi-VN-HoaiMyNeural")
    monkeypatch.setenv("TTS_ADAPTIVE_PROSODY", "true")
    monkeypatch.setenv("TTS_SEGMENT_DELAY_SECONDS", "0")

    output_path = asyncio.run(synthesize_segment("Bạn đi đâu vậy?", tmp_path / "segment.mp3", text_zh="你去哪儿"))

    assert output_path.read_bytes() == b"audio"
    assert captured["voice"] == "vi-VN-HoaiMyNeural"
    assert captured["pitch"] == "+16Hz"
    assert captured["rate"] == "+0%"


def test_synthesize_segment_prefers_llm_tone_over_keyword_fallback(monkeypatch, tmp_path) -> None:
    captured = {}

    class FakeCommunicate:
        def __init__(self, text: str, voice: str, **kwargs) -> None:
            captured.update(kwargs)

        async def save(self, path: str) -> None:
            Path(path).write_bytes(b"audio")

    monkeypatch.setitem(sys.modules, "edge_tts", types.SimpleNamespace(Communicate=FakeCommunicate))
    monkeypatch.setenv("TTS_ADAPTIVE_PROSODY", "true")
    monkeypatch.setenv("TTS_SEGMENT_DELAY_SECONDS", "0")

    asyncio.run(synthesize_segment("Xin chao", tmp_path / "segment.mp3", tone="soft"))

    assert captured["rate"] == "-4%"
    assert captured["volume"] == "-3%"
    assert captured["pitch"] == "+6Hz"


def test_synthesize_segments_passes_translation_tone(monkeypatch, tmp_path) -> None:
    captured_tones: list[str] = []

    async def fake_synthesize_segment(text: str, output_path: Path, **kwargs):
        captured_tones.append(kwargs["tone"])
        output_path.write_bytes(b"audio")
        return output_path

    monkeypatch.setattr("pipeline.tts.synthesize_segment", fake_synthesize_segment)
    translations = [TranslationSegment(index=0, text_zh="source", text_vi="Xin chao", tone="energetic")]

    asyncio.run(synthesize_segments(translations, tmp_path))

    assert captured_tones == ["energetic"]
