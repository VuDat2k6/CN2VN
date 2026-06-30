import asyncio

import pytest

from pipeline.asr import ASRSegment
from pipeline.translate import (
    TranslationError,
    TranslationSegment,
    _max_chars_for_segment,
    _parse_translation_payload,
    _clean_repair_text,
    _bad_translation_indexes,
    contains_cjk,
    is_too_long,
    polish_translation_terms,
    shorten_translation,
    translate_segments,
    validate_translations_for_tts,
    _repair_ollama_translation,
)


def test_length_validation() -> None:
    assert is_too_long("abc", "abcdef")
    assert not is_too_long("abcdef", "abc")


def test_shorten_translation() -> None:
    assert len(shorten_translation("mot hai ba bon nam", 8)) <= 8
    assert shorten_translation("mot hai ba bon nam sau bay", 18) == "mot hai ba bon."


def test_polish_translation_terms_for_cn_web_drama() -> None:
    text = "Bây giờ có ba cơ hội để xuyên thế. Còn ngón tay vàng của bản thân."

    assert polish_translation_terms(text) == "Bây giờ có ba cơ hội để xuyên không. Còn bàn tay vàng của bản thân."


def test_max_chars_for_segment_preserves_short_narration_meaning() -> None:
    segment = ASRSegment(index=0, start=1.5, end=3.26, text_zh="source text with context", confidence=0.8)

    assert _max_chars_for_segment(segment) >= 45


def test_parse_translation_payload_accepts_json_object() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Xin chao"}]}', segments)

    assert result[0].text_vi == "Xin chao"


def test_parse_translation_payload_recovers_reset_indexes_by_position() -> None:
    segments = [
        ASRSegment(5, 0, 1, "source one", 0.9),
        ASRSegment(6, 1, 2, "source two", 0.9),
    ]
    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"Dong mot"},{"index":1,"text_vi":"Dong hai"}]}',
        segments,
    )

    assert [item.index for item in result] == [5, 6]
    assert [item.text_vi for item in result] == ["Dong mot", "Dong hai"]


def test_parse_translation_payload_prefers_known_phrase_override() -> None:
    segments = [ASRSegment(0, 0, 2, "也就是说", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Đó là nói"}]}', segments)

    assert result[0].text_vi == "Nói cách khác"


def test_parse_translation_payload_rejects_question_mark_placeholder() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]

    with pytest.raises(TranslationError):
        _parse_translation_payload('{"translations":[{"index":0,"text_vi":"???"}]}', segments)


def test_translate_segments_offline() -> None:
    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="offline"))

    assert result[0].index == 0
    assert result[0].text_vi
    assert not contains_cjk(result[0].text_vi)


def test_validate_translations_for_tts_rejects_cjk() -> None:
    translations = [TranslationSegment(index=0, text_zh="你好", text_vi="[VI] 你好")]

    with pytest.raises(TranslationError, match="translation_not_vietnamese"):
        validate_translations_for_tts(translations)


def test_bad_translation_indexes_rejects_missing_required_terms() -> None:
    translations = [
        TranslationSegment(index=0, text_zh="现在有三次穿越机会", text_vi="Không biết"),
        TranslationSegment(index=1, text_zh="还有自己的金手指", text_vi="Làm sao biết"),
    ]

    assert _bad_translation_indexes(translations) == [0, 1]


def test_translate_segments_uses_override_when_ollama_hallucinates(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_translate(batch: list[ASRSegment]) -> list[TranslationSegment]:
        return [
            TranslationSegment(batch[0].index, batch[0].text_zh, "Không biết"),
            TranslationSegment(batch[1].index, batch[1].text_zh, "Có gì"),
        ]

    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    result = asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "现在有三次穿越机会", 0.9),
                ASRSegment(1, 1, 2, "也就是说", 0.9),
            ],
            provider="ollama",
        )
    )

    assert result[0].text_vi == "Ba cơ hội xuyên không"
    assert result[1].text_vi == "Nói cách khác"


def test_repair_ollama_translation_uses_short_overrides() -> None:
    segment = ASRSegment(18, 0, 1, "走吧", 0.9)

    repaired = asyncio.run(_repair_ollama_translation(segment))

    assert repaired.text_vi == "Đi thôi"


def test_clean_repair_text_prefers_quoted_vietnamese() -> None:
    text = '这套马是哪个部落的. Co the dich la: "Con ngua nay cua ai?"'

    assert _clean_repair_text(text) == "Con ngua nay cua ai?"
