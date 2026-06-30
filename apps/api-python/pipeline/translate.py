from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

from .asr import ASRSegment


@dataclass(frozen=True)
class TranslationSegment:
    index: int
    text_zh: str
    text_vi: str


class TranslationError(RuntimeError):
    """Raised when the configured translation provider cannot return usable output."""


def _exception_message(exc: Exception) -> str:
    message = str(exc).strip()
    return message or exc.__class__.__name__


SHORT_ZH_TRANSLATION_OVERRIDES = {
    "现在有三次穿越机会": "Ba cơ hội xuyên không",
    "也就是说": "Nói cách khác",
    "我有三条命": "Tôi có ba mạng",
    "还有自己的金手指": "Lại có bàn tay vàng riêng",
    "好耶，是四神赐福哎": "Tuyệt quá, là bốn vị thần ban phúc",
    "走吧": "Đi thôi",
    "知道": "Biết rồi",
    "诗": "Thơ",
    "接下来": "Tiếp theo",
    "等会": "Khoan đã",
    "太好了": "Tốt quá rồi",
    "是太拉": "Là Thái La",
    "神明伺服": "Thần linh phục vụ",
    "好业": "Tốt quá",
    "这套马是哪个太拉": "Con ngựa này của ai?",
}


CN_WEB_DRAMA_GLOSSARY = {
    "穿越": "xuyên không",
    "重生": "trùng sinh",
    "系统": "hệ thống",
    "金手指": "bàn tay vàng",
    "泰拉": "Terra",
    "四神赐福": "bốn vị thần ban phúc",
    "生命与繁荣之神": "Thần Sinh Mệnh và Phồn Vinh",
    "智慧与真理之神": "Thần Trí Tuệ và Chân Lý",
    "勇气与力量之神": "Thần Dũng Khí và Sức Mạnh",
    "爱情与美德之神": "Thần Tình Yêu và Mỹ Đức",
}


REQUIRED_VI_TERMS = {
    "穿越": ("xuyên không",),
    "重生": ("trùng sinh",),
    "系统": ("hệ thống",),
    "金手指": ("bàn tay vàng",),
    "四神赐福": ("bốn vị thần ban phúc", "bốn thần ban phúc"),
}


GENERIC_BAD_TRANSLATIONS = {
    "không biết",
    "có gì",
    "điên rồ",
    "đi mau",
    "làm gì ở đây",
    "làm sao biết",
    "nhanh lên",
    "thật khó tin",
}


GENERIC_BAD_ALLOWED_SOURCE_HINTS = {
    "không biết": ("不知道", "不知"),
    "có gì": ("什么事", "有事", "怎么了"),
    "điên rồ": ("疯", "疯狂"),
    "đi mau": ("快走", "走快", "赶紧走"),
    "làm gì ở đây": ("在这里干什么", "来这里干什么"),
    "làm sao biết": ("怎么知道", "如何知道"),
    "nhanh lên": ("快点", "赶紧"),
    "thật khó tin": ("难以置信", "不敢相信"),
}


VI_TERM_REPLACEMENTS = [
    ("xuyên thế", "xuyên không"),
    ("Xuyên thế", "Xuyên không"),
    ("ngón tay vàng", "bàn tay vàng"),
    ("Ngón tay vàng", "Bàn tay vàng"),
    ("bốn thần ban phúc", "bốn vị thần ban phúc"),
    ("Bốn thần ban phúc", "Bốn vị thần ban phúc"),
    ("Terra.", "Terra"),
]


def is_too_long(text_zh: str, text_vi: str, ratio: float = 1.2) -> bool:
    return len(text_vi.strip()) > max(1, int(len(text_zh.strip()) * ratio))


def polish_translation_terms(text_vi: str) -> str:
    polished = text_vi
    for source, target in VI_TERM_REPLACEMENTS:
        polished = polished.replace(source, target)
    return " ".join(polished.split())


def shorten_translation(text_vi: str, max_chars: int) -> str:
    clean = polish_translation_terms(text_vi)
    if len(clean) <= max_chars:
        return clean
    cutoff = max(0, max_chars - 1)
    shortened = clean[:cutoff].rstrip()
    word_boundary = shortened.rfind(" ")
    if word_boundary >= max(8, int(cutoff * 0.65)):
        shortened = shortened[:word_boundary].rstrip()
    return shortened.rstrip(".,;:") + "."


def _offline_translate(text: str) -> str:
    return "Ban dich thu nghiem cho pipeline CN2VN."


def contains_cjk(text: str) -> bool:
    return re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", text) is not None


def _allow_placeholder_translation() -> bool:
    return os.getenv("CN2VN_ALLOW_PLACEHOLDER_TRANSLATION", "").lower() in {"1", "true", "yes"}


def _allow_generic_translation_repair() -> bool:
    return os.getenv("CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR", "").lower() in {"1", "true", "yes"}


def _generic_translation_repair_text() -> str:
    return os.getenv("CN2VN_GENERIC_TRANSLATION_REPAIR_TEXT", "Cần xem lại")


def validate_translations_for_tts(translations: list[TranslationSegment]) -> None:
    if _allow_placeholder_translation():
        return
    bad_indexes = _bad_translation_indexes(translations)
    if bad_indexes:
        raise TranslationError(f"translation_not_vietnamese indexes={bad_indexes[:10]}")


def _bad_translation_indexes(translations: list[TranslationSegment]) -> list[int]:
    return [
        item.index
        for item in translations
        if (
            "[VI]" in item.text_vi
            or contains_cjk(item.text_vi)
            or _looks_unusable_translation(item.text_vi)
            or _violates_required_terms(item)
            or _looks_like_generic_hallucination(item)
        )
    ]


def _clean_repair_text(text: str) -> str:
    clean = " ".join(text.strip().split())
    quoted = re.findall(r'"([^"]+)"|“([^”]+)”', clean)
    quoted_candidates = [item for pair in quoted for item in pair if item]
    quoted_usable = [
        candidate.strip()
        for candidate in quoted_candidates
        if not contains_cjk(candidate) and not _looks_unusable_translation(candidate) and len(candidate.strip()) <= 120
    ]
    if quoted_usable:
        return quoted_usable[-1]

    line_candidates = [part.strip(" -:") for part in re.split(r"[.\n]", text) if part.strip()]
    line_usable = [
        candidate.strip()
        for candidate in line_candidates
        if not contains_cjk(candidate) and not _looks_unusable_translation(candidate) and len(candidate.strip()) <= 120
    ]
    return line_usable[-1] if line_usable else clean


def _segment_duration(segment: ASRSegment) -> float:
    return max(0.1, float(segment.end) - float(segment.start))


def _normalized_vi(text: str) -> str:
    return " ".join(text.lower().split())


def _violates_required_terms(item: TranslationSegment) -> bool:
    translated = _normalized_vi(item.text_vi)
    for zh, vi_terms in REQUIRED_VI_TERMS.items():
        if zh in item.text_zh and not any(term in translated for term in vi_terms):
            return True
    return False


def _looks_like_generic_hallucination(item: TranslationSegment) -> bool:
    translated = _normalized_vi(item.text_vi).strip(" .!?")
    if translated not in GENERIC_BAD_TRANSLATIONS:
        return False
    allowed_hints = GENERIC_BAD_ALLOWED_SOURCE_HINTS.get(translated, ())
    return not any(hint in item.text_zh for hint in allowed_hints)


def _max_chars_for_segment(segment: ASRSegment) -> int:
    # Keep this as a soft guard for extremely verbose LLM output, not as a
    # subtitle hard cutter. The sync step can speed up speech, while over-tight
    # limits destroy meaning by truncating Vietnamese words mid-sentence.
    by_duration = int(_segment_duration(segment) * 28)
    by_source = int(len(segment.text_zh.strip()) * 3.0)
    return max(24, by_duration, by_source)


def _translation_system_prompt() -> str:
    return (
        "You are a senior Chinese-to-Vietnamese dubbing translator for short web drama, "
        "system fantasy, isekai, game, and anime-style videos. Translate into natural spoken Vietnamese, "
        "not literal word-by-word subtitles. Preserve meaning, speaker intent, names, and recurring terms. "
        "Use Vietnamese genre conventions: 穿越=xuyên không, 金手指=bàn tay vàng, 系统=hệ thống, 重生=trùng sinh. "
        "For short fragmented lines, use nearby items in the same batch as context and make the Vietnamese line sound complete enough for dubbing. "
        "Do not summarize, invent, moralize, or answer the speaker. Never output Chinese characters or question-mark placeholders. "
        "Keep each translation concise for the segment duration and max_chars. Return valid JSON only."
    )


def _translation_user_payload(batch: list[ASRSegment]) -> str:
    items = [
        {
            "index": segment.index,
            "start": segment.start,
            "end": segment.end,
            "duration": round(_segment_duration(segment), 3),
            "max_chars": _max_chars_for_segment(segment),
            "text_zh": segment.text_zh,
        }
        for segment in batch
    ]
    glossary = [
        {"zh": zh, "vi": vi}
        for zh, vi in CN_WEB_DRAMA_GLOSSARY.items()
        if any(zh in segment.text_zh for segment in batch)
    ]
    return (
        "Translate this JSON payload. The source lines are in items. Return exactly this shape: "
        '{"translations":[{"index":0,"text_vi":"..."}]}. '
        "Use each item's max_chars as a hard limit where possible. "
        "Keep terminology consistent across all items in this batch. "
        "If a line is only a continuation word, translate it naturally for Vietnamese dubbing.\n"
        + json.dumps({"glossary": glossary, "items": items}, ensure_ascii=False)
    )


def _json_from_text(text: str) -> Any:
    clean = text.strip()
    if clean.startswith("```"):
        clean = clean.strip("`")
        if clean.lower().startswith("json"):
            clean = clean[4:].strip()
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        start_candidates = [pos for pos in [clean.find("{"), clean.find("[")] if pos >= 0]
        if not start_candidates:
            raise
        start = min(start_candidates)
        end = max(clean.rfind("}"), clean.rfind("]"))
        if end <= start:
            raise
        return json.loads(clean[start : end + 1])


def _ollama_request_options(model: str) -> dict[str, Any]:
    options: dict[str, Any] = {
        "temperature": float(os.getenv("OLLAMA_TRANSLATE_TEMPERATURE", "0.1")),
        "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", "1024")),
    }
    return options


def _ollama_chat_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_format: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "stream": False,
        "messages": messages,
        "options": _ollama_request_options(model),
    }
    if json_format:
        payload["format"] = "json"
    if "qwen3" in model.lower():
        payload["think"] = False
        if messages:
            messages[0]["content"] = "/no_think\n" + messages[0]["content"]
    return payload


def _looks_unusable_translation(text: str) -> bool:
    compact = "".join(text.split())
    if not compact:
        return True
    punctuation = set("?.!,;:。！？…-–—_\"'`")
    if all(char in punctuation for char in compact):
        return True
    return compact.count("?") >= 2 and compact.count("?") >= len(compact) / 2


def _parse_translation_payload(text: str, batch: list[ASRSegment]) -> list[TranslationSegment]:
    payload = _json_from_text(text)
    if isinstance(payload, dict):
        raw_items = payload.get("translations")
    else:
        raw_items = payload
    if not isinstance(raw_items, list):
        raise TranslationError("translation_provider_returned_non_list_json")

    source_by_index = {segment.index: segment for segment in batch}
    used_indexes: set[int] = set()
    results: list[TranslationSegment] = []
    for position, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index", -1))
        except (TypeError, ValueError):
            index = -1
        segment = source_by_index.get(index)
        if segment is None and position < len(batch):
            candidate = batch[position]
            if candidate.index not in used_indexes:
                segment = candidate
        if segment is None:
            continue
        used_indexes.add(segment.index)
        override = SHORT_ZH_TRANSLATION_OVERRIDES.get(segment.text_zh.strip())
        text_vi = override or str(item.get("text_vi") or item.get("vi") or item.get("translation") or "").strip()
        if _looks_unusable_translation(text_vi):
            raise TranslationError(f"missing_translation_for_segment_{index}")
        text_vi = shorten_translation(text_vi, _max_chars_for_segment(segment))
        results.append(TranslationSegment(index=segment.index, text_zh=segment.text_zh, text_vi=text_vi))

    if not results:
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={len(results)}")
    return sorted(results, key=lambda item: item.index)


async def _translate_with_ollama(batch: list[ASRSegment]) -> list[TranslationSegment]:
    import httpx

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen2:7b")
    timeout = float(os.getenv("OLLAMA_TRANSLATE_TIMEOUT", "180"))
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{base_url}/api/chat",
            json=_ollama_chat_payload(
                model,
                [
                    {"role": "system", "content": _translation_system_prompt()},
                    {"role": "user", "content": _translation_user_payload(batch)},
                ],
                json_format=True,
            ),
        )
        response.raise_for_status()
        payload = response.json()
    content = payload.get("message", {}).get("content", "")
    if not content:
        raise TranslationError("ollama_empty_response")
    return _parse_translation_payload(content, batch)


async def _repair_ollama_translation(segment: ASRSegment) -> TranslationSegment:
    import httpx

    override = SHORT_ZH_TRANSLATION_OVERRIDES.get(segment.text_zh.strip())
    if override:
        return TranslationSegment(segment.index, segment.text_zh, shorten_translation(override, _max_chars_for_segment(segment)))

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_REPAIR_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    timeout = float(os.getenv("OLLAMA_TRANSLATE_TIMEOUT", "180"))
    prompt = (
        "Ban la dich gia phim ngan Trung Quoc sang tieng Viet, the loai he thong/xuyen khong/anime. "
        "Dich cau sau thanh mot cau tieng Viet tu nhien de long tieng, khong dich sat chu. "
        "Dung thuat ngu: xuyen khong, ban tay vang, he thong, trung sinh, Terra. "
        "Neu cau khong ro, hay suy doan nghia gan nhat theo ngu canh phim. "
        "Chi tra ve mot cau tieng Viet trong dau ngoac kep, khong de chu Han/Trung/Chinese. "
        f"Cau tieng Trung: {segment.text_zh}"
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{base_url}/api/chat",
            json=_ollama_chat_payload(model, [{"role": "user", "content": prompt}]),
        )
        response.raise_for_status()
        payload = response.json()
    text_vi = _clean_repair_text(str(payload.get("message", {}).get("content", ""))).strip('"').strip("'")
    if not text_vi:
        raise TranslationError(f"translation_repair_empty_for_segment_{segment.index}")
    text_vi = shorten_translation(text_vi, _max_chars_for_segment(segment))
    repaired = TranslationSegment(segment.index, segment.text_zh, text_vi)
    try:
        validate_translations_for_tts([repaired])
    except TranslationError:
        if not _allow_generic_translation_repair():
            raise
        fallback = shorten_translation(_generic_translation_repair_text(), _max_chars_for_segment(segment))
        repaired = TranslationSegment(segment.index, segment.text_zh, fallback)
    return repaired


async def _repair_bad_ollama_translations(
    batch: list[ASRSegment],
    translations: list[TranslationSegment],
) -> list[TranslationSegment]:
    if _allow_placeholder_translation():
        return translations
    bad_indexes = set(_bad_translation_indexes(translations))
    if not bad_indexes:
        return translations

    segment_by_index = {segment.index: segment for segment in batch}
    repaired_by_index = {
        index: await _repair_ollama_translation(segment_by_index[index])
        for index in bad_indexes
        if index in segment_by_index
    }
    return [
        repaired_by_index.get(item.index, item)
        for item in translations
    ]


async def _complete_ollama_translations(
    batch: list[ASRSegment],
    translations: list[TranslationSegment],
) -> list[TranslationSegment]:
    by_index = {item.index: item for item in translations}
    ordered = [by_index.get(segment.index) for segment in batch]
    missing_indexes = {
        segment.index
        for segment, item in zip(batch, ordered)
        if item is None
    }
    bad_indexes = set(_bad_translation_indexes([item for item in ordered if item is not None]))
    repair_indexes = missing_indexes | bad_indexes
    if repair_indexes:
        segment_by_index = {segment.index: segment for segment in batch}
        for index in sorted(repair_indexes):
            segment = segment_by_index.get(index)
            if segment is not None:
                by_index[index] = await _repair_ollama_translation(segment)
    completed = [by_index.get(segment.index) for segment in batch]
    if any(item is None for item in completed):
        present = sum(item is not None for item in completed)
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={present}")
    return [item for item in completed if item is not None]


def _allow_offline_fallback() -> bool:
    return os.getenv("CN2VN_TRANSLATION_FALLBACK", "").lower() in {"1", "true", "yes", "offline"}


async def translate_segments(
    segments: list[ASRSegment],
    provider: str | None = None,
    batch_size: int = 5,
) -> list[TranslationSegment]:
    """Translate ASR segments using the configured provider.

    Use provider="offline" only for tests/local dry runs. Real pipeline runs
    should use Ollama so the final video is not built with placeholders.
    """
    provider = (provider or os.getenv("LLM_PROVIDER", "offline")).strip().lower()
    results: list[TranslationSegment] = []
    for offset in range(0, len(segments), batch_size):
        batch = segments[offset : offset + batch_size]
        try:
            if provider == "offline":
                translated = [
                    TranslationSegment(
                        segment.index,
                        segment.text_zh,
                        shorten_translation(_offline_translate(segment.text_zh), _max_chars_for_segment(segment)),
                    )
                    for segment in batch
                ]
            elif provider == "ollama":
                try:
                    translated = await _translate_with_ollama(batch)
                except TranslationError:
                    translated = [await _repair_ollama_translation(segment) for segment in batch]
                translated = await _complete_ollama_translations(batch, translated)
            else:
                raise TranslationError(f"unsupported_translation_provider:{provider}")
        except Exception as exc:
            if provider != "offline" and _allow_offline_fallback():
                translated = [
                    TranslationSegment(
                        segment.index,
                        segment.text_zh,
                        shorten_translation(_offline_translate(segment.text_zh), _max_chars_for_segment(segment)),
                    )
                    for segment in batch
                ]
            else:
                raise TranslationError(f"translation_failed:{_exception_message(exc)}") from exc
        validate_translations_for_tts(translated)
        results.extend(translated)
    return results
