import asyncio
import json
import logging

import pytest

from pipeline.asr import ASRSegment
from pipeline.translate import (
    TranslationError,
    TranslationSegment,
    _max_chars_for_segment,
    _parse_translation_payload,
    _translation_system_prompt,
    _translation_user_payload,
    _clean_repair_text,
    _bad_translation_indexes,
    _generic_translation_repair_text_for_segment,
    _has_repeated_translation_run,
    _complete_deepseek_translations,
    _looks_unusable_translation,
    _ocr_text_looks_garbled,
    _strip_bad_wrapping,
    _translate_with_deepseek,
    _translate_with_openrouter,
    contains_cjk,
    is_too_long,
    polish_translation_terms,
    shorten_translation,
    translate_segments,
    translation_review_reasons,
    validate_translations_for_tts,
    _repair_ollama_translation,
    _repair_with_escalation,
    _ollama_chat_payload,
    _ollama_generate_payload,
    normalize_ocr_text,
)
from pipeline.cost_tracker import get_session_usage


def test_ollama_chat_payload_disables_qwen3_thinking() -> None:
    messages = [{"role": "system", "content": "Translate"}, {"role": "user", "content": "你好"}]

    payload = _ollama_chat_payload("qwen3.6:35b-a3b", messages, json_format=True)

    assert payload["think"] is False
    assert payload["chat_template_kwargs"] == {"enable_thinking": False}
    assert payload["format"] == "json"
    assert messages[0]["content"].startswith("/no_think\n")


def test_ollama_generate_payload_supports_qwen3_thinking_controls() -> None:
    messages = [{"role": "system", "content": "Translate"}, {"role": "user", "content": "你好"}]

    payload = _ollama_generate_payload("qwen3.6:35b-a3b", messages, json_format=True)

    assert payload["think"] is False
    assert payload["chat_template_kwargs"] == {"enable_thinking": False}
    assert payload["format"] == "json"
    assert payload["prompt"].startswith("SYSTEM:\n/no_think\n")


def test_translation_system_prompt_emphasizes_context_and_brevity() -> None:
    prompt = _translation_system_prompt()

    assert "previous and next context" in prompt
    assert "MODE: subtitle/transcript" in prompt
    assert "Do not over-compress" in prompt
    assert "Return valid JSON only" in prompt
    assert "C\u1ea7n xem l\u1ea1i" in prompt


def test_translation_user_payload_includes_previous_and_next_context() -> None:
    current = [ASRSegment(2, 2, 3, "current", 0.9)]
    previous = [ASRSegment(0, 0, 1, "prev one", 0.9), ASRSegment(1, 1, 2, "prev two", 0.9)]
    next_lines = [ASRSegment(3, 3, 4, "next one", 0.9)]

    payload = json.loads(_translation_user_payload(current, context_before=previous, context_after=next_lines))

    assert payload["previous_context"] == [
        {"index": 0, "text_zh": "prev one"},
        {"index": 1, "text_zh": "prev two"},
    ]
    assert payload["current_batch"][0]["index"] == 2
    assert payload["next_context"] == [{"index": 3, "text_zh": "next one"}]


def test_translation_user_payload_adds_max_chars_only_for_dubbing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CN2VN_TRANSLATION_MODE", "dubbing")
    payload = json.loads(_translation_user_payload([ASRSegment(0, 0, 1, "\u8001\u516d", 0.9)]))

    assert payload["mode"] == "dubbing"
    assert "max_chars" in payload["current_batch"][0]
    assert {"zh": "\u8001\u516d", "vi": "l\u00e3o l\u1ee5c"} in payload["glossary"]


def test_length_validation() -> None:
    assert is_too_long("abc", "abcdef")
    assert not is_too_long("abcdef", "abc")


def test_shorten_translation() -> None:
    assert len(shorten_translation("mot hai ba bon nam", 8)) <= 8
    assert shorten_translation("mot hai ba bon nam sau bay", 18) == "mot hai ba bon."


def test_shorten_translation_avoids_cutting_vietnamese_compounds() -> None:
    assert shorten_translation("Nh\u1eadn \u0111\u01b0\u1ee3c ph\u1ea7n th\u01b0\u1edfng nh\u1ecf k\u1ef3 di\u1ec7u", 30) == "Nh\u1eadn \u0111\u01b0\u1ee3c ph\u1ea7n th\u01b0\u1edfng nh\u1ecf."
    assert shorten_translation("Nh\u01b0ng t\u00f4i kh\u00f4ng th\u1ea5y th\u00f4ng minh h\u01a1n", 31) == "Nh\u01b0ng t\u00f4i kh\u00f4ng th\u1ea5y."


def test_polish_translation_terms_for_cn_web_drama() -> None:
    text = "Bây giờ có ba cơ hội để xuyên thế. Còn ngón tay vàng của bản thân."

    assert polish_translation_terms(text) == "Bây giờ có ba cơ hội để xuyên không. Còn bàn tay vàng của bản thân."


def test_max_chars_for_segment_preserves_short_narration_meaning() -> None:
    segment = ASRSegment(index=0, start=1.5, end=3.26, text_zh="source text with context", confidence=0.8)

    assert _max_chars_for_segment(segment) >= 45


def test_max_chars_for_segment_is_tighter_for_short_lines() -> None:
    segment = ASRSegment(index=0, start=0.0, end=1.0, text_zh="ab", confidence=0.9)

    assert _max_chars_for_segment(segment) == 24


def test_parse_translation_payload_accepts_json_object() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Xin ch\\u00e0o"}]}', segments)

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert result[0].tone == "neutral"


def test_parse_translation_payload_reads_valid_tone() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Xin ch\\u00e0o","tone":"soft"}]}', segments)

    assert result[0].tone == "soft"


def test_parse_translation_payload_normalizes_unknown_tone() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Xin ch\\u00e0o","tone":"angry"}]}', segments)

    assert result[0].tone == "neutral"


def test_parse_translation_payload_uses_project_glossary_override(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    glossary_path = tmp_path / "glossary.json"
    glossary_path.write_text('{"overrides":{"special line":"B\\u1ea3n d\\u1ecbch ri\\u00eang"}}', encoding="utf-8")
    monkeypatch.setenv("CN2VN_GLOSSARY_FILE", str(glossary_path))

    segments = [ASRSegment(0, 0, 1, "special line", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Sai"}]}', segments)

    assert result[0].text_vi == "B\u1ea3n d\u1ecbch ri\u00eang"


def test_parse_translation_payload_recovers_reset_indexes_by_position() -> None:
    segments = [
        ASRSegment(5, 0, 1, "source one", 0.9),
        ASRSegment(6, 1, 2, "source two", 0.9),
    ]
    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"D\\u00f2ng m\\u1ed9t"},{"index":1,"text_vi":"D\\u00f2ng hai"}]}',
        segments,
    )

    assert [item.index for item in result] == [5, 6]
    assert [item.text_vi for item in result] == ["D\u00f2ng m\u1ed9t", "D\u00f2ng hai"]


def test_parse_translation_payload_prefers_known_phrase_override() -> None:
    segments = [ASRSegment(0, 0, 2, "也就是说", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Đó là nói"}]}', segments)

    assert result[0].text_vi == "Nói cách khác"


@pytest.mark.xfail(reason="long sentence overrides were removed to preserve scene context")
def test_parse_translation_payload_prefers_world_crossing_override() -> None:
    segments = [ASRSegment(0, 0, 1, "现在有三次穿越世界的机会", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Có ba cơ hội"}]}', segments)

    assert result[0].text_vi == "Ba cơ hội xuyên không thế giới"


@pytest.mark.xfail(reason="long sentence overrides were removed to preserve scene context")
def test_parse_translation_payload_prefers_modern_slang_override() -> None:
    segments = [ASRSegment(134, 0, 1, "\u4ee5\u540e\u5c82\u4e0d\u662f\u53ef\u4ee5\u5f53\u8001\u516d\u4e86", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":134,"text_vi":"Sai"}]}', segments)

    assert result[0].text_vi == "Sau n\u00e0y ta l\u00e0m k\u1ebb \u0103n h\u00f4i"


@pytest.mark.xfail(reason="context-sensitive overrides were removed")
def test_parse_translation_payload_prefers_context_sensitive_smart_override() -> None:
    segments = [ASRSegment(95, 0, 1, "\u4e0d\u8fc7\u6211\u6ca1\u89c9\u5f97\u53d8\u806a\u660e\u4e86", 0.9)]
    result = _parse_translation_payload('{"translations":[{"index":95,"text_vi":"Nh\\u01b0ng t\\u00f4i kh\\u00f4ng th\\u1ea5y."}]}', segments)

    assert result[0].text_vi == "\u0110\u00e2u th\u1ea5y th\u00f4ng minh h\u01a1n"


def test_generic_repair_keeps_required_terms() -> None:
    segment = ASRSegment(0, 0, 1, "现在有三次穿越世界的机会", 0.9)

    fallback = _generic_translation_repair_text_for_segment(segment)

    assert fallback == "xuyên không"


def test_translation_review_reasons_explains_human_review_flags() -> None:
    item = TranslationSegment(index=5, text_zh="hello", text_vi="[VI]")

    reasons = translation_review_reasons(item)

    assert "placeholder_marker" in reasons
    assert "unusable_translation" in reasons


def test_translation_review_reasons_flags_manual_review_placeholders() -> None:
    item = TranslationSegment(index=11, text_zh="\u60a8\u6709\u4ec0\u4e48\u4e8b\u5417", text_vi="C\u1ea7n xem l\u1ea1i")

    reasons = translation_review_reasons(item)

    assert "manual_review_placeholder" in reasons


def test_translation_review_reasons_flags_instruction_leak() -> None:
    item = TranslationSegment(index=171, text_zh="\u6211\u4ee5\u540e\u662f\u4e0d\u662f\u4e5f\u80fd\u8fd9\u6837", text_vi="C\u00e2u ti\u1ebfng Vi\u1ec7t: T\u00f4i c\u00f3 th\u1ec3 c\u0169ng tr\u1edf th\u00e0nh.")

    reasons = translation_review_reasons(item)

    assert "provider_instruction_leak" in reasons


@pytest.mark.xfail(reason="legacy mojibake fixture; canonical test uses Unicode escapes")
def test_normalize_ocr_text_corrects_high_confidence_confusions() -> None:
    assert normalize_ocr_text("而自已的金手指也很简单") == "而自己的金手指也很简单"
    assert normalize_ocr_text("己己") == "自己"


def test_parse_translation_payload_uses_safe_short_unicode_override() -> None:
    segments = [ASRSegment(0, 0, 2, "\u4e5f\u5c31\u662f\u8bf4", 0.9)]
    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"\\u0110\\u00f3 l\\u00e0 n\\u00f3i"}]}',
        segments,
    )

    assert result[0].text_vi == "N\u00f3i c\u00e1ch kh\u00e1c"


def test_parse_translation_payload_preserves_context_sensitive_long_translation() -> None:
    segments = [ASRSegment(0, 0, 1, "\u73b0\u5728\u6709\u4e09\u6b21\u7a7f\u8d8a\u4e16\u754c\u7684\u673a\u4f1a", 0.9)]
    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"B\\u00e2y gi\\u1edd ta c\\u00f3 ba c\\u01a1 h\\u1ed9i xuy\\u00ean kh\\u00f4ng sang th\\u1ebf gi\\u1edbi kh\\u00e1c."}]}',
        segments,
    )

    assert result[0].text_vi == "B\u00e2y gi\u1edd ta c\u00f3 ba c\u01a1 h\u1ed9i xuy\u00ean kh\u00f4ng sang th\u1ebf gi\u1edbi kh\u00e1c."


def test_generic_repair_keeps_required_terms_for_unicode_source() -> None:
    segment = ASRSegment(0, 0, 1, "\u73b0\u5728\u6709\u4e09\u6b21\u7a7f\u8d8a\u4e16\u754c\u7684\u673a\u4f1a", 0.9)

    fallback = _generic_translation_repair_text_for_segment(segment)

    assert fallback == "xuy\u00ean kh\u00f4ng"


def test_normalize_ocr_text_corrects_unicode_confusions() -> None:
    assert normalize_ocr_text("\u800c\u81ea\u5df2\u7684\u91d1\u624b\u6307\u4e5f\u5f88\u7b80\u5355") == "\u800c\u81ea\u5df1\u7684\u91d1\u624b\u6307\u4e5f\u5f88\u7b80\u5355"
    assert normalize_ocr_text("\u5df2\u5df2") == "\u81ea\u5df1"


def test_repeated_translation_run_is_detected() -> None:
    translations = [
        TranslationSegment(index=index, text_zh=str(index), text_vi="Xin ch\u00e0o")
        for index in range(4)
    ]

    assert _has_repeated_translation_run(translations)


def test_parse_translation_payload_rejects_question_mark_placeholder() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]

    with pytest.raises(TranslationError):
        _parse_translation_payload('{"translations":[{"index":0,"text_vi":"???"}]}', segments)


def test_parse_translation_payload_strips_bad_wrapping_before_validation() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]

    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"*(\\u0110i th\\u00f4i)*"}]}',
        segments,
    )

    assert result[0].text_vi == "\u0110i th\u00f4i"


def test_parse_translation_payload_rejects_english_only_output() -> None:
    segments = [ASRSegment(0, 0, 2, "hello", 0.9)]

    with pytest.raises(TranslationError):
        _parse_translation_payload('{"translations":[{"index":0,"text_vi":"Known"}]}', segments)


def test_bad_output_helpers_detect_wrappers_and_ocr_noise() -> None:
    assert _strip_bad_wrapping("*(\u0110i th\u00f4i)*") == "\u0110i th\u00f4i"
    assert _strip_bad_wrapping("(\u0110i th\u00f4i)") == "\u0110i th\u00f4i"
    assert _looks_unusable_translation("*(khong co)*")
    assert _looks_unusable_translation("(Known)")
    assert _looks_unusable_translation("I don't know")
    assert _ocr_text_looks_garbled("abc")
    assert not _ocr_text_looks_garbled("\u73b0\u5728\u6709\u4e09\u6b21\u7a7f\u8d8a\u4e16\u754c\u7684\u673a\u4f1a")


def test_parse_translation_payload_logs_shortened_text(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setenv("CN2VN_TRANSLATION_MODE", "dubbing")
    caplog.set_level(logging.INFO, logger="pipeline.translate")
    segments = [ASRSegment(0, 0, 0.5, "a", 0.9)]

    result = _parse_translation_payload(
        '{"translations":[{"index":0,"text_vi":"m\\u1ed9t hai ba b\\u1ed1n n\\u0103m s\\u00e1u b\\u1ea3y t\\u00e1m ch\\u00edn m\\u01b0\\u1eddi"}]}',
        segments,
    )

    assert len(result[0].text_vi) <= _max_chars_for_segment(segments[0])
    assert "shortened from" in caplog.text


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


@pytest.mark.xfail(reason="legacy dangerous long override removed")
def test_translate_segments_uses_override_when_ollama_hallucinates(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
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


def test_translate_segments_uses_safe_short_override_when_provider_hallucinates(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "[VI] ???")]

    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    result = asyncio.run(
        translate_segments(
            [ASRSegment(0, 0, 1, "\u4e5f\u5c31\u662f\u8bf4", 0.9)],
            provider="ollama",
        )
    )

    assert result[0].text_vi == "N\u00f3i c\u00e1ch kh\u00e1c"


def test_translate_segments_reads_batch_size_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_batch_sizes: list[int] = []

    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        seen_batch_sizes.append(len(batch))
        return [
            TranslationSegment(segment.index, segment.text_zh, f"D\u00f2ng {segment.index}")
            for segment in batch
        ]

    monkeypatch.setenv("CN2VN_TRANSLATE_BATCH_SIZE", "2")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    result = asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "a", 0.9),
                ASRSegment(1, 1, 2, "b", 0.9),
                ASRSegment(2, 2, 3, "c", 0.9),
            ],
            provider="ollama",
        )
    )

    assert [item.index for item in result] == [0, 1, 2]
    assert seen_batch_sizes == [2, 1]


def test_translate_segments_normalizes_ocr_text_before_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_sources: list[str] = []

    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        seen_sources.extend(segment.text_zh for segment in batch)
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "Bàn tay vàng của tôi cũng đơn giản")]

    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    result = asyncio.run(
        translate_segments(
            [ASRSegment(5, 0, 1, "而自已的金手指也很简单", 0.9)],
            provider="ollama",
        )
    )

    assert seen_sources == ["而自己的金手指也很简单"]
    assert result[0].text_zh == "而自己的金手指也很简单"


def test_translate_segments_reports_batch_progress(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[dict] = []

    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(segment.index, segment.text_zh, f"D\u00f2ng {segment.index}") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATE_BATCH_SIZE", "2")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "a", 0.9),
                ASRSegment(1, 1, 2, "b", 0.9),
                ASRSegment(2, 2, 3, "c", 0.9),
            ],
            provider="ollama",
            progress_callback=events.append,
        )
    )

    assert [(event["event"], event["batch_number"], event["total_batches"]) for event in events] == [
        ("batch_start", 1, 2),
        ("batch_done", 1, 2),
        ("batch_start", 2, 2),
        ("batch_done", 2, 2),
    ]


def test_translate_segments_times_out_slow_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    async def slow_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        await asyncio.sleep(0.05)
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "Xin ch\u00e0o")]

    monkeypatch.setenv("CN2VN_BATCH_TRANSLATE_TIMEOUT", "0.01")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", slow_translate)

    with pytest.raises(TranslationError, match="batch_translate_timeout"):
        asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="ollama"))


def test_translate_segments_repairs_ollama_malformed_json(monkeypatch: pytest.MonkeyPatch) -> None:
    async def malformed_ollama(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        raise ValueError("Expecting ',' delimiter")

    async def fake_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    monkeypatch.setenv("CN2VN_TRANSLATION_ESCALATION", "false")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", malformed_ollama)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", fake_repair)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="ollama"))

    assert result[0].text_vi == "Xin ch\u00e0o"


def test_translate_segments_uses_deepseek_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_contexts: list[list[int]] = []

    async def fake_deepseek(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        seen_contexts.append([segment.index for segment in kwargs.get("context_before") or []])
        return [TranslationSegment(segment.index, segment.text_zh, f"D\u00f2ng {segment.index}") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATE_BATCH_SIZE", "1")
    monkeypatch.setattr("pipeline.translate._translate_with_deepseek", fake_deepseek)

    result = asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "a", 0.9),
                ASRSegment(1, 1, 2, "b", 0.9),
            ],
            provider="deepseek",
        )
    )

    assert [item.text_vi for item in result] == ["D\u00f2ng 0", "D\u00f2ng 1"]
    assert seen_contexts == [[], [0]]


def test_translate_segments_uses_openrouter_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_contexts: list[list[int]] = []

    async def fake_openrouter(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        seen_contexts.append([segment.index for segment in kwargs.get("context_before") or []])
        return [TranslationSegment(segment.index, segment.text_zh, f"D\u00f2ng {segment.index}") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATE_BATCH_SIZE", "1")
    monkeypatch.setattr("pipeline.translate._translate_with_openrouter", fake_openrouter)

    result = asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "a", 0.9),
                ASRSegment(1, 1, 2, "b", 0.9),
            ],
            provider="openrouter",
        )
    )

    assert [item.text_vi for item in result] == ["D\u00f2ng 0", "D\u00f2ng 1"]
    assert seen_contexts == [[], [0]]


def test_openrouter_falls_back_between_models_on_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    called_models: list[str] = []

    class FakeResponse:
        def __init__(self, status_code: int, payload: dict | None = None) -> None:
            self.status_code = status_code
            self._payload = payload or {}

        @property
        def text(self) -> str:
            return ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            called_models.append(json["model"])
            if len(called_models) == 1:
                return FakeResponse(429)
            return FakeResponse(
                200,
                {"choices": [{"message": {"content": '{"translations":[{"index":5,"text_vi":"Xin ch\\u00e0o"}]}'}}]},
            )

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "model-a")
    monkeypatch.setenv("OPENROUTER_FALLBACK_MODELS", "model-b")
    monkeypatch.setattr("httpx.AsyncClient", FakeClient)

    result = asyncio.run(_translate_with_openrouter([ASRSegment(5, 0, 1, "\u4f60\u597d", 0.9)]))

    assert called_models == ["model-a", "model-b"]
    assert result[0].text_vi == "Xin ch\u00e0o"


def test_deepseek_defaults_to_v4_flash_non_thinking(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_payloads: list[dict] = []

    class FakeResponse:
        status_code = 200

        @property
        def text(self) -> str:
            return ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [{"message": {"content": '{"translations":[{"index":0,"text_vi":"Xin ch\\u00e0o"}]}'}}],
                "usage": {
                    "prompt_tokens": 123,
                    "prompt_cache_hit_tokens": 23,
                    "completion_tokens": 9,
                },
            }

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            captured_payloads.append(json)
            return FakeResponse()

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.setattr("httpx.AsyncClient", FakeClient)

    result = asyncio.run(
        translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="deepseek")
    )

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert captured_payloads[0]["model"] == "deepseek-v4-flash"
    assert captured_payloads[0]["thinking"] == {"type": "disabled"}
    assert get_session_usage().total_input_tokens == 123
    assert get_session_usage().total_cache_hit_tokens == 23
    assert get_session_usage().total_output_tokens == 9


def test_deepseek_retries_rate_limit_before_success(monkeypatch: pytest.MonkeyPatch) -> None:
    status_codes = [429, 200]
    sleep_calls: list[float] = []

    class FakeResponse:
        def __init__(self, status_code: int) -> None:
            self.status_code = status_code

        @property
        def text(self) -> str:
            return ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": '{"translations":[{"index":0,"text_vi":"Xin ch\\u00e0o"}]}'}}]}

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            return FakeResponse(status_codes.pop(0))

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("DEEPSEEK_MAX_RETRIES", "2")
    monkeypatch.setenv("DEEPSEEK_RETRY_DELAY_SECONDS", "0.25")
    monkeypatch.setattr("httpx.AsyncClient", FakeClient)
    monkeypatch.setattr("pipeline.translate.asyncio.sleep", fake_sleep)

    result = asyncio.run(_translate_with_deepseek([ASRSegment(0, 0, 1, "hello", 0.9)]))

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert sleep_calls == [0.25]


def test_translate_segments_falls_back_from_deepseek_to_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_deepseek(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        raise TranslationError("deepseek_rate_limit")

    async def fake_ollama(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATION_FALLBACK", "ollama")
    monkeypatch.setattr("pipeline.translate._translate_with_deepseek", failing_deepseek)
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_ollama)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="deepseek"))

    assert result[0].text_vi == "Xin ch\u00e0o"


def test_translate_segments_falls_back_from_openrouter_to_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_openrouter(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        raise TranslationError("openrouter_rate_limit")

    async def fake_ollama(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATION_FALLBACK", "ollama")
    monkeypatch.setattr("pipeline.translate._translate_with_openrouter", failing_openrouter)
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_ollama)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "\u4f60\u597d", 0.9)], provider="openrouter"))

    assert result[0].text_vi == "Xin ch\u00e0o"


def test_translate_segments_repairs_deepseek_bad_output_with_escalation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_deepseek(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "[VI] 你好")]

    async def failing_ollama_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        raise TranslationError("ollama_repair_failed")

    async def fake_deepseek_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.setenv("CN2VN_TRANSLATION_FALLBACK", "false")
    monkeypatch.setattr("pipeline.translate._translate_with_deepseek", fake_deepseek)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", failing_ollama_repair)
    monkeypatch.setattr("pipeline.translate._repair_deepseek_translation", fake_deepseek_repair)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="deepseek"))

    assert result[0].text_vi == "Xin ch\u00e0o"


def test_repair_with_escalation_prefers_deepseek_before_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def fake_deepseek_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        calls.append("deepseek")
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    async def fake_ollama_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        calls.append("ollama")
        raise AssertionError("ollama_should_not_be_called_before_deepseek")

    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("pipeline.translate._repair_deepseek_translation", fake_deepseek_repair)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", fake_ollama_repair)

    result = asyncio.run(
        _repair_with_escalation(
            [ASRSegment(0, 0, 1, "\u4f60\u597d", 0.9)],
            [TranslationSegment(0, "\u4f60\u597d", "[VI] ???")],
            primary_provider="ollama",
        )
    )

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert calls == ["deepseek"]


def test_repair_with_escalation_uses_openrouter_before_ollama_without_deepseek(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def fake_openrouter_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        calls.append("openrouter")
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    async def fake_ollama_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        calls.append("ollama")
        raise AssertionError("ollama_should_not_be_called_before_openrouter")

    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr("pipeline.translate._repair_openrouter_translation", fake_openrouter_repair)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", fake_ollama_repair)

    result = asyncio.run(
        _repair_with_escalation(
            [ASRSegment(0, 0, 1, "\u4f60\u597d", 0.9)],
            [TranslationSegment(0, "\u4f60\u597d", "[VI] ???")],
            primary_provider="deepseek",
        )
    )

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert calls == ["openrouter"]


def test_complete_deepseek_translations_repairs_missing_segment(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_ollama_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        return TranslationSegment(segment.index, segment.text_zh, f"S\u1eeda {segment.index}")

    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", fake_ollama_repair)
    batch = [
        ASRSegment(0, 0, 1, "a", 0.9),
        ASRSegment(1, 1, 2, "b", 0.9),
    ]
    partial = [TranslationSegment(0, "a", "D\u00f2ng 0")]

    result = asyncio.run(_complete_deepseek_translations(batch, partial))

    assert [item.text_vi for item in result] == ["D\u00f2ng 0", "S\u1eeda 1"]


def test_translate_segments_repairs_openrouter_bad_output_with_escalation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_openrouter(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "[VI] \u4f60\u597d")]

    async def failing_ollama_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        raise TranslationError("ollama_repair_failed")

    async def fake_openrouter_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("CN2VN_TRANSLATION_FALLBACK", "false")
    monkeypatch.setattr("pipeline.translate._translate_with_openrouter", fake_openrouter)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", failing_ollama_repair)
    monkeypatch.setattr("pipeline.translate._repair_openrouter_translation", fake_openrouter_repair)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "\u4f60\u597d", 0.9)], provider="openrouter"))

    assert result[0].text_vi == "Xin ch\u00e0o"


def test_translate_segments_passes_rolling_context_between_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_contexts: list[list[int]] = []

    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        seen_contexts.append([segment.index for segment in kwargs.get("context_before") or []])
        return [TranslationSegment(segment.index, segment.text_zh, f"D\u00f2ng {segment.index}") for segment in batch]

    monkeypatch.setenv("CN2VN_TRANSLATE_BATCH_SIZE", "2")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)

    asyncio.run(
        translate_segments(
            [
                ASRSegment(0, 0, 1, "a", 0.9),
                ASRSegment(1, 1, 2, "b", 0.9),
                ASRSegment(2, 2, 3, "c", 0.9),
            ],
            provider="ollama",
        )
    )

    assert seen_contexts == [[], [0, 1]]


def test_translate_segments_escalates_to_final_model_after_context_repair_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_translate(batch: list[ASRSegment], **kwargs) -> list[TranslationSegment]:
        return [TranslationSegment(batch[0].index, batch[0].text_zh, "[VI] 你好")]

    seen_models: list[str | None] = []

    async def fake_repair(segment: ASRSegment, **kwargs) -> TranslationSegment:
        seen_models.append(kwargs.get("model"))
        if kwargs.get("model") == "qwen2.5:7b":
            raise TranslationError("context_repair_failed")
        return TranslationSegment(segment.index, segment.text_zh, "Xin ch\u00e0o")

    monkeypatch.setenv("CN2VN_TRANSLATION_ESCALATION", "true")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("OLLAMA_ESCALATION_MODEL", "qwen3:8b")
    monkeypatch.setattr("pipeline.translate._translate_with_ollama", fake_translate)
    monkeypatch.setattr("pipeline.translate._repair_ollama_translation", fake_repair)

    result = asyncio.run(translate_segments([ASRSegment(0, 0, 1, "你好", 0.9)], provider="ollama"))

    assert result[0].text_vi == "Xin ch\u00e0o"
    assert seen_models == ["qwen2.5:7b", "qwen3:8b"]


def test_repair_ollama_translation_uses_short_overrides() -> None:
    segment = ASRSegment(18, 0, 1, "走吧", 0.9)

    repaired = asyncio.run(_repair_ollama_translation(segment))

    assert repaired.text_vi == "Đi thôi"


def test_clean_repair_text_prefers_quoted_vietnamese() -> None:
    text = '这套马是哪个部落的. C\u00f3 th\u1ec3 d\u1ecbch l\u00e0: "Con ng\u1ef1a n\u00e0y c\u1ee7a ai?"'

    assert _clean_repair_text(text) == "Con ng\u1ef1a n\u00e0y c\u1ee7a ai?"
