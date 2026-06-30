import asyncio
import sys
import types
from pathlib import Path

from pipeline.tts import infer_prosody, synthesize_segment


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
