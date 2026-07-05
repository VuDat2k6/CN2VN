from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .asr import ASRSegment

logger = logging.getLogger(__name__)
ProgressCallback = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class TranslationSegment:
    index: int
    text_zh: str
    text_vi: str
    tone: str = "neutral"


class TranslationError(RuntimeError):
    """Raised when the configured translation provider cannot return usable output."""


def _exception_message(exc: Exception) -> str:
    message = str(exc).strip()
    return message or exc.__class__.__name__


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


SHORT_ZH_TRANSLATION_OVERRIDES = {
    "\u4ee5\u540e\u5c82\u4e0d\u662f\u53ef\u4ee5\u5f53\u8001\u516d\u4e86": "Sau n\u00e0y ta l\u00e0m k\u1ebb \u0103n h\u00f4i",
    "\u5f53\u8001\u516d": "l\u00e0m k\u1ebb \u0103n h\u00f4i",
    "\u4e0d\u8fc7\u6211\u6ca1\u89c9\u5f97\u53d8\u806a\u660e\u4e86": "\u0110\u00e2u th\u1ea5y th\u00f4ng minh h\u01a1n",
    "现在有三次穿越机会": "Ba cơ hội xuyên không",
    "现在有三次穿越世界的机会": "Ba cơ hội xuyên không thế giới",
    "没想到我穿越了": "Không ngờ tôi lại xuyên không",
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
    "而自己的金手指也很简单": "Bàn tay vàng của tôi đơn giản",
    "而自已的金手指也很简单": "Bàn tay vàng của tôi đơn giản",
    "穿越，启动！": "Xuyên không, khởi động!",
    "穿越,启动！": "Xuyên không, khởi động!",
    "慧具理之神勇气与力量之神爱情与美德之神": "Thần Trí Tuệ, Thần Dũng Khí và Thần Tình Yêu",
    "勇气与力量之神爱情与美德之神好耶，是四神赐福鼓": "Tuyệt quá, là bốn vị thần ban phúc!",
    "急具理之神勇气与力量之神爱情与美德之神看来我是天选勇者": "Có ba vị thần phù hộ, xem ra tôi là dũng giả được chọn",
    "记录：2嚏，修仙还是玄幻": "Ghi chép: tu tiên hay huyền huyễn?",
    "记录：2唤，修仙还是玄幻": "Ghi chép: tu tiên hay huyền huyễn?",
    "记录：2这俩词条是啥": "Hai dòng thuộc tính này là gì?",
    "记录：2不会是前两个世界拍照的奖励吧": "Chắc là phần thưởng chụp ảnh từ hai thế giới trước?",
}


OCR_CORRECTION_MAP = {
    "自已": "自己",
    "己己": "自己",
}


# Canonical runtime mappings. These override legacy mojibake-prone constants
# above and keep only phrase replacements that are safe without scene context.
SHORT_ZH_TRANSLATION_OVERRIDES = {
    "\u4e5f\u5c31\u662f\u8bf4": "N\u00f3i c\u00e1ch kh\u00e1c",
    "\u7a7f\u8d8a\uff0c\u542f\u52a8\uff01": "Xuy\u00ean kh\u00f4ng, kh\u1edfi \u0111\u1ed9ng!",
    "\u7a7f\u8d8a,\u542f\u52a8\uff01": "Xuy\u00ean kh\u00f4ng, kh\u1edfi \u0111\u1ed9ng!",
    "\u77e5\u9053\u4e86": "Bi\u1ebft r\u1ed3i",
    "\u8d70\u5427": "\u0110i th\u00f4i",
}

OCR_CORRECTION_MAP = {
    "\u81ea\u5df2": "\u81ea\u5df1",
    "\u5df2\u5df2": "\u81ea\u5df1",
    "\u5f00\u7a9d": "\u5f00\u7a8d",
    "\u5f00\u7a77": "\u5f00\u7a8d",
    "\u5973\u51e1": "\u5973\u513f",
    "\u671d\u7b11": "\u5632\u7b11",
    "\u6839\u5bb9\u6613": "\u5f88\u5bb9\u6613",
    "\u95f4\u9898": "\u95ee\u9898",
    "\u5944\u5728\u5730\u4e0a": "\u8e72\u5728\u5730\u4e0a",
    "\u5c0a\u5728\u5730\u4e0a": "\u8e72\u5728\u5730\u4e0a",
    "\u542c\u6d3b": "\u542c\u8bdd",
    "\u592a\u62c9": "\u6cf0\u62c9",
    "\u795e\u660e\u4f3a\u670d": "\u795e\u660e\u8d50\u798f",
}


def normalize_ocr_text(text: str) -> str:
    """Fix high-confidence OCR confusions before sending text to translation."""
    corrected = text
    for wrong, correct in OCR_CORRECTION_MAP.items():
        corrected = corrected.replace(wrong, correct)
    return corrected


def _normalize_segments_for_translation(segments: list[ASRSegment]) -> list[ASRSegment]:
    return [
        ASRSegment(
            index=segment.index,
            start=segment.start,
            end=segment.end,
            text_zh=normalize_ocr_text(segment.text_zh),
            confidence=segment.confidence,
        )
        for segment in segments
    ]


CN_WEB_DRAMA_GLOSSARY = {
    "\u8001\u516d": "k\u1ebb \u0103n h\u00f4i",
    "\u8eba\u8d62": "th\u1eafng kh\u00f4ng c\u1ea7n c\u1ed1",
    "\u6446\u70c2": "m\u1eb7c k\u1ec7 t\u1ea5t c\u1ea3",
    "\u5377": "c\u1ea1nh tranh \u0111i\u00ean cu\u1ed3ng",
    "\u5185\u5377": "cu\u1ed9c \u0111ua v\u00f4 ngh\u0129a",
    "\u62bd\u8c61": "v\u00f4 tri",
    "\u6574\u6d3b": "ch\u01a1i kh\u0103m",
    "\u7834\u9632": "v\u1ee1 m\u1eb7t",
    "emo": "emo",
    "\u8eba\u5e73": "n\u1eb1m ph\u1eb3ng",
    "\u7edd\u7edd\u5b50": "tuy\u1ec7t v\u1eddi kh\u00f4ng t\u1ea3 n\u1ed5i",
    "\u829c\u6e56": "v\u00fat bay",
    "YYDS": "v\u00f4 \u0111\u1ecbch thi\u00ean h\u1ea1",
    "nb": "b\u00e1 \u0111\u1ea1o",
    "\u725b\u903c": "b\u00e1 \u0111\u1ea1o",
    "\u5751": "b\u1eaby / l\u1eeba \u0111\u1ea3o",
    "\u5751\u4eba": "l\u1eeba ng\u01b0\u1eddi kh\u00e1c",
    "\u6740\u732a\u76d8": "b\u1eaby t\u00ecnh c\u1ea3m l\u1eeba \u0111\u1ea3o",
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


CN_WEB_DRAMA_GLOSSARY.update(
    {
        "\u7a7f\u8d8a": "xuy\u00ean kh\u00f4ng",
        "\u91cd\u751f": "tr\u00f9ng sinh",
        "\u7cfb\u7edf": "h\u1ec7 th\u1ed1ng",
        "\u91d1\u624b\u6307": "b\u00e0n tay v\u00e0ng",
        "\u6cf0\u62c9": "Terra",
        "\u795e\u660e\u8d50\u798f": "th\u1ea7n linh ban ph\u00fac",
        "\u56db\u795e\u8d50\u798f": "b\u1ed1n v\u1ecb th\u1ea7n ban ph\u00fac",
        "\u4f2a\u5e1d": "Ng\u1ee5y \u0110\u1ebf",
        "\u8bdb": "tru s\u00e1t",
        "\u4ed9\u4eba": "ti\u00ean nh\u00e2n",
        "\u5929\u5ead": "Thi\u00ean \u0110\u00ecnh",
        "\u7075\u6c14": "linh kh\u00ed",
        "\u70bc\u6c14": "Luy\u1ec7n Kh\u00ed",
        "\u7b51\u57fa": "Tr\u00fac C\u01a1",
        "\u9053\u57fa": "\u0111\u1ea1o c\u01a1",
        "\u5f00\u7a8d": "khai tr\u00ed",
        "\u542f\u7075\u65e5": "ng\u00e0y Kh\u1ea3i Linh",
        "\u957f\u8001": "tr\u01b0\u1edfng l\u00e3o",
        "\u592b\u541b": "phu qu\u00e2n",
        "\u592b\u4eba": "phu nh\u00e2n",
        "\u8001\u7237": "l\u00e3o gia",
        "\u8001\u516d": "l\u00e3o l\u1ee5c",
    }
)


TRANSLATION_TONES = {"neutral", "question", "energetic", "sad", "soft"}


def _load_project_glossary() -> tuple[dict[str, str], dict[str, str]]:
    """Load optional per-project glossary and sentence overrides from JSON."""
    glossary_file = os.getenv("CN2VN_GLOSSARY_FILE", "").strip()
    if not glossary_file:
        return {}, {}
    path = Path(glossary_file)
    if not path.exists():
        logger.warning("CN2VN_GLOSSARY_FILE khong ton tai: %s", glossary_file)
        return {}, {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Khong doc duoc CN2VN_GLOSSARY_FILE: %s", exc)
        return {}, {}
    if not isinstance(data, dict):
        logger.warning("CN2VN_GLOSSARY_FILE phai la JSON object: %s", glossary_file)
        return {}, {}

    def clean_mapping(raw: Any) -> dict[str, str]:
        if not isinstance(raw, dict):
            return {}
        cleaned: dict[str, str] = {}
        for key, value in raw.items():
            source = str(key).strip()
            target = str(value).strip()
            if source and target:
                cleaned[source] = target
        return cleaned

    glossary = clean_mapping(data.get("glossary"))
    overrides = clean_mapping(data.get("overrides"))
    overrides.update(clean_mapping(data.get("short_overrides")))
    return glossary, overrides


def _translation_glossary() -> dict[str, str]:
    project_glossary, _ = _load_project_glossary()
    return {**CN_WEB_DRAMA_GLOSSARY, **project_glossary}


def _translation_overrides() -> dict[str, str]:
    _, project_overrides = _load_project_glossary()
    return {**SHORT_ZH_TRANSLATION_OVERRIDES, **project_overrides}


def _short_translation_override(segment: ASRSegment) -> str | None:
    return _translation_overrides().get(segment.text_zh.strip())


REQUIRED_VI_TERMS = {
    "穿越": ("xuyên không",),
    "重生": ("trùng sinh",),
    "系统": ("hệ thống",),
    "金手指": ("bàn tay vàng",),
    "四神赐福": ("bốn vị thần ban phúc", "bốn thần ban phúc"),
}


REQUIRED_VI_TERMS.update(
    {
        "\u7a7f\u8d8a": ("xuy\u00ean kh\u00f4ng",),
        "\u91cd\u751f": ("tr\u00f9ng sinh",),
        "\u7cfb\u7edf": ("h\u1ec7 th\u1ed1ng",),
        "\u91d1\u624b\u6307": ("b\u00e0n tay v\u00e0ng",),
        "\u56db\u795e\u8d50\u798f": ("b\u1ed1n v\u1ecb th\u1ea7n ban ph\u00fac", "b\u1ed1n th\u1ea7n ban ph\u00fac"),
    }
)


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


MANUAL_REVIEW_TRANSLATIONS = {
    "c\u1ea7n xem l\u1ea1i",
    "kh\u00f4ng c\u00f3 c\u00e2u ti\u1ebfng",
}


FORBIDDEN_META_OUTPUTS = {
    "c\u1ea7n xem l\u1ea1i",
    "can xem lai",
    "b\u1ea1n vui l\u00f2ng cung c\u1ea5p",
    "ban vui long cung cap",
    "mong b\u1ea1n cung c\u1ea5p",
    "mong ban cung cap",
    "kh\u00f4ng c\u00f3 c\u00e2u ti\u1ebfng",
    "khong co cau tieng",
    "c\u00e2u ti\u1ebfng vi\u1ec7t:",
    "cau tieng viet:",
    "l\u01b0u \u00fd:",
    "luu y:",
    "n\u1ebfu b\u1ea1n c\u00f3 th\u00eam th\u00f4ng tin",
    "neu ban co them thong tin",
    "t\u00f4i s\u1ebd c\u1ed1 g\u1eafng h\u1ed7 tr\u1ee3",
    "toi se co gang ho tro",
    "vui l\u00f2ng cung c\u1ea5p",
    "vui long cung cap",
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


_BAD_PATTERN_REGEX = re.compile(
    r"""
    ^\s*\*[^*]*\*\s*$
    | ^\s*\([^)]*\)\s*$
    | ^\s*\[[^\]]*\]\s*$
    | \*\s*\(
    | \(\s*N/?A\s*\)
    | \(\s*[Kk]nown\s*\)
    | \(\s*[Uu]nknown\s*\)
    | \(\s*[Nn]one\s*\)
    | ^\s*\.\.\.\s*$
    | ^\s*\?\?\?\s*$
    """,
    re.VERBOSE,
)

_ENGLISH_ONLY_REGEX = re.compile(r"^[A-Za-z0-9\s\.,!?'\-]+$")


VI_TERM_REPLACEMENTS = [
    ("xuyên thế", "xuyên không"),
    ("Xuyên thế", "Xuyên không"),
    ("ngón tay vàng", "bàn tay vàng"),
    ("Ngón tay vàng", "Bàn tay vàng"),
    ("bốn thần ban phúc", "bốn vị thần ban phúc"),
    ("Bốn thần ban phúc", "Bốn vị thần ban phúc"),
    ("Terra.", "Terra"),
]


_VI_COMPOUND_HEADS = {
    "k\u1ef3": {"di\u1ec7u", "l\u1ea1"},
    "th\u00f4ng": {"minh"},
    "\u0111\u1eb7c": {"bi\u1ec7t"},
    "quan": {"tr\u1ecdng"},
    "b\u00ecnh": {"th\u01b0\u1eddng"},
    "l\u00e9n": {"l\u00fat"},
    "\u0103n": {"h\u00f4i"},
}

_VI_COMPOUND_SUFFIXES = {
    "di\u1ec7u",
    "l\u1ea1",
    "l\u00f9ng",
    "bi\u1ec7t",
    "th\u01b0\u1eddng",
    "tr\u1ecdng",
    "minh",
}


OPENROUTER_FALLBACK_MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "openrouter/free",
]


def _dedupe_nonempty(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        value = item.strip()
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _csv_env_values(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


def _translation_mode() -> str:
    mode = os.getenv("CN2VN_TRANSLATION_MODE", "subtitle").strip().lower()
    return mode if mode in {"subtitle", "dubbing"} else "subtitle"


def _translation_retry_count() -> int:
    return max(0, _env_int("CN2VN_TRANSLATION_RETRIES", 2))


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
    clean_words = clean.split()
    shortened_words = shortened.split()
    if shortened_words:
        last_word = shortened_words[-1].lower().rstrip(".,;:")
        next_word = clean_words[len(shortened_words)].lower().rstrip(".,;:") if len(shortened_words) < len(clean_words) else ""
        if next_word and next_word in _VI_COMPOUND_HEADS.get(last_word, set()):
            shortened = " ".join(shortened_words[:-1]).rstrip()
            shortened_words = shortened.split()
        if shortened_words and shortened_words[-1].lower().rstrip(".,;:") in _VI_COMPOUND_SUFFIXES and len(shortened_words) > 1:
            shortened = " ".join(shortened_words[:-1]).rstrip()
    return shortened.rstrip(".,;:") + "."


def _finalize_translation_text(segment: ASRSegment, text_vi: str) -> str:
    if _translation_mode() == "dubbing":
        return shorten_translation(text_vi, _max_chars_for_segment(segment))
    return polish_translation_terms(text_vi)


def _offline_translate(text: str) -> str:
    return "B\u1ea3n d\u1ecbch th\u1eed nghi\u1ec7m cho pipeline CN2VN."


def contains_cjk(text: str) -> bool:
    return re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", text) is not None


def _allow_placeholder_translation() -> bool:
    return os.getenv("CN2VN_ALLOW_PLACEHOLDER_TRANSLATION", "").lower() in {"1", "true", "yes"}


def _allow_generic_translation_repair() -> bool:
    return os.getenv("CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR", "").lower() in {"1", "true", "yes"}


def _legacy_generic_translation_repair_text() -> str:
    return os.getenv("CN2VN_GENERIC_TRANSLATION_REPAIR_TEXT", "Cần xem lại")


def _legacy_generic_translation_repair_text_for_segment(segment: ASRSegment) -> str:
    required_terms = [
        vi_terms[0]
        for zh, vi_terms in REQUIRED_VI_TERMS.items()
        if zh in segment.text_zh
    ]
    if not required_terms:
        return _generic_translation_repair_text()
    return ", ".join(_dedupe_nonempty(required_terms))


def _generic_translation_repair_text() -> str:
    return os.getenv("CN2VN_GENERIC_TRANSLATION_REPAIR_TEXT", "")


def _generic_translation_repair_text_for_segment(segment: ASRSegment) -> str:
    required_terms = [
        vi_terms[0]
        for zh, vi_terms in REQUIRED_VI_TERMS.items()
        if zh in segment.text_zh
    ]
    if required_terms:
        return ", ".join(_dedupe_nonempty(required_terms))
    fallback = _generic_translation_repair_text().strip()
    if fallback:
        return fallback
    raise TranslationError(f"cannot_repair_translation index={segment.index}")


def validate_translations_for_tts(translations: list[TranslationSegment]) -> None:
    if _allow_placeholder_translation():
        return
    bad_indexes = _bad_translation_indexes(translations)
    if bad_indexes:
        raise TranslationError(f"translation_not_vietnamese indexes={bad_indexes[:10]}")


def translation_review_reasons(item: TranslationSegment) -> list[str]:
    """Return human-readable review reasons for a translated segment."""
    reasons: list[str] = []
    text_vi = item.text_vi or ""
    normalized_text = _normalized_vi(text_vi).strip(" .!?")
    if not text_vi.strip():
        reasons.append("missing_translation")
    if "[VI]" in text_vi:
        reasons.append("placeholder_marker")
    if normalized_text in MANUAL_REVIEW_TRANSLATIONS:
        reasons.append("manual_review_placeholder")
    if any(bad in normalized_text for bad in FORBIDDEN_META_OUTPUTS):
        reasons.append("provider_instruction_leak")
    if normalized_text.startswith("c\u00e2u ti\u1ebfng vi\u1ec7t:"):
        reasons.append("provider_instruction_leak")
    if contains_cjk(text_vi):
        reasons.append("contains_chinese")
    if _looks_unusable_translation(text_vi):
        reasons.append("unusable_translation")
    if _violates_required_terms(item):
        reasons.append("required_term_missing")
    if _looks_like_generic_hallucination(item):
        reasons.append("generic_or_context_mismatch")
    return _dedupe_nonempty(reasons)


def _bad_translation_indexes(translations: list[TranslationSegment]) -> list[int]:
    return [
        item.index
        for item in translations
        if translation_review_reasons(item)
    ]


def _has_repeated_translation_run(
    translations: list[TranslationSegment],
    min_run: int = 4,
) -> bool:
    last: str | None = None
    count = 0
    for item in translations:
        current = _normalized_vi(item.text_vi).strip(" .!?")
        if not current:
            last = None
            count = 0
            continue
        if current == last:
            count += 1
        else:
            last = current
            count = 1
        if count >= min_run:
            return True
    return False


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
    """Return a speakable Vietnamese length budget for one dubbing segment."""
    by_duration = int(_segment_duration(segment) * 24)
    by_source = int(len(segment.text_zh.strip()) * 2.6)
    return max(20, by_duration, by_source)


def _translation_system_prompt_legacy() -> str:
    return (
        "You are a senior Chinese-to-Vietnamese dubbing translator for short web drama, "
        "system fantasy, isekai, game, and anime-style videos. The items in this batch are "
        "consecutive lines from the SAME continuous scene/conversation, in original order. "
        "Use earlier lines in the batch as context for later ones: keep pronoun choice "
        "(anh/em/toi/co/nguoi...), speaker tone, and terminology consistent across the whole batch. "
        "Translate into natural spoken Vietnamese, "
        "not literal word-by-word subtitles. Preserve meaning, speaker intent, names, and recurring terms. "
        "Use Vietnamese genre conventions: 穿越=xuyên không, 金手指=bàn tay vàng, 系统=hệ thống, 重生=trùng sinh. "
        "For short fragmented lines (a single word, a reaction, an interjection), infer meaning "
        "from the surrounding lines in this same batch rather than translating in isolation. "
        "Do not summarize, invent, moralize, or answer the speaker. Never output Chinese characters "
        "or question-mark placeholders. Keep each translation concise for the segment duration and "
        "max_chars. Return valid JSON only."
    )


def _legacy_translation_system_prompt_mojibake() -> str:
    return (
        "You are a senior Chinese-to-Vietnamese dubbing translator specializing in short web drama, "
        "system fantasy, isekai, game, and anime-style videos.\n\n"
        "CONTEXT RULE: The items in each batch are CONSECUTIVE lines from the SAME continuous scene. "
        "Use earlier lines as context for later ones. Keep pronouns, speaker tone, and terminology consistent.\n"
        "Pronouns/honorifics: anh/em/tôi/ta/mày/ngươi/cô/hắn. Pick one per character and keep it.\n"
        "CANONICAL VIETNAMESE TERMS: xuyên không, trùng sinh, hệ thống, bàn tay vàng. "
        "Always use Vietnamese diacritics even if any legacy sample below lacks tone marks.\n"
        "GENRE TERMS: 穿越=xuyen khong | 重生=trung sinh | 系统=he thong | 金手指=ban tay vang.\n\n"
        "DUBBING RULES:\n"
        "- Translate into natural SPOKEN Vietnamese, not written subtitles.\n"
        "- MUST fit within max_chars. Cut filler words if needed: thi, ma, do, vay, nhe.\n"
        "- Short fragmented lines need surrounding context; do not translate them in isolation.\n"
        "- Use short colloquial forms when possible to save space.\n"
        "- A brief speakable line beats a complete overlong one.\n"
        "- CRITICAL FOR DUBBING: Vietnamese dubbing requires brevity; prioritize meaning over completeness.\n\n"
        "NEVER output Chinese characters, question-mark placeholders, markdown, explanations, or preambles.\n"
        "TONE LABELS: choose one tone per translated line: neutral, question, energetic, sad, soft.\n\n"
        "EXAMPLES:\n"
        "CANONICAL ACCENTED EXAMPLES:\n"
        "ä¸­:æ²¡æƒ³åˆ°æˆ‘ç©¿è¶Šäº† -> VI:Không ngờ tôi lại xuyên không\n"
        "ä¸­:è¿™ä¸ªç³»ç»Ÿä¹Ÿå¤ªå‘äº† -> VI:Hệ thống này đúng là lừa đảo\n"
        "ä¸­:ä½ ç»™æˆ‘ç­‰ç€ -> VI:Mày đợi đấy\n"
        "ä¸­:èµ°å§ -> VI:Đi thôi\n"
        "ä¸­:çŸ¥é“äº† -> VI:Biết rồi\n"
        "ä¸­:ä½ ä»¥ä¸ºä½ æ˜¯è° -> VI:Mày tưởng mày là ai\n"
        "ä¸­:æˆ‘æœ‰ä¸‰æ¡å‘½ -> VI:Tôi có ba mạng\n"
        "LEGACY SAMPLES BELOW ARE FOR MEANING ONLY; DO NOT COPY THEIR MISSING DIACRITICS:\n"
        "中:没想到我穿越了 -> VI:Khong ngo toi lai xuyen khong\n"
        "中:这个系统也太坑了 -> VI:He thong nay dung la lua dao\n"
        "中:你给我等着 -> VI:May doi day\n"
        "中:走吧 -> VI:Di thoi\n"
        "中:知道了 -> VI:Biet roi\n"
        "中:你以为你是谁 -> VI:May tuong may la ai\n"
        "中:我有三条命 -> VI:Toi co ba mang\n\n"
        "Return valid JSON only."
    )


def _legacy_translation_system_prompt_dubbing() -> str:
    return (
        "You are a senior Chinese-to-Vietnamese dubbing translator specializing in short web drama, "
        "system fantasy, isekai, game, and anime-style videos.\n\n"
        "CONTEXT RULE: The items in each batch are CONSECUTIVE lines from the SAME continuous scene. "
        "Use earlier lines as context for later ones. Keep pronouns, speaker tone, and terminology consistent.\n"
        "Pronouns/honorifics: anh/em/t\u00f4i/ta/m\u00e0y/ng\u01b0\u01a1i/c\u00f4/h\u1eafn. "
        "Pick one per character and keep it.\n"
        "GENRE TERMS: \u7a7f\u8d8a=xuy\u00ean kh\u00f4ng | \u91cd\u751f=tr\u00f9ng sinh | "
        "\u7cfb\u7edf=h\u1ec7 th\u1ed1ng | \u91d1\u624b\u6307=b\u00e0n tay v\u00e0ng.\n\n"
        "DUBBING RULES:\n"
        "- Translate into natural SPOKEN Vietnamese, not written subtitles.\n"
        "- MUST fit within max_chars. Cut filler words if needed: th\u00ec, m\u00e0, \u0111\u00f3, v\u1eady, nh\u00e9.\n"
        "- Short fragmented lines need surrounding context; do not translate them in isolation.\n"
        "- Use short colloquial forms when possible to save space.\n"
        "- A brief speakable line beats a complete overlong one.\n"
        "- CRITICAL FOR DUBBING: Vietnamese dubbing requires brevity; prioritize meaning over completeness.\n"
        "- CRITICAL: Output must include full Vietnamese tone marks. Never drop diacritics.\n"
        "- Do not wrap translations in parentheses or asterisks unless the speaker literally says them.\n"
        "- Do not output English words such as Known/Terra unless they are proper names from the source.\n\n"
        "NEVER output Chinese characters, question-mark placeholders, markdown, explanations, or preambles.\n"
        "TONE LABELS: choose one tone per translated line: neutral, question, energetic, sad, soft.\n\n"
        "EXAMPLES:\n"
        "\u4e2d:\u6ca1\u60f3\u5230\u6211\u7a7f\u8d8a\u4e86 -> VI:Kh\u00f4ng ng\u1edd t\u00f4i l\u1ea1i xuy\u00ean kh\u00f4ng\n"
        "\u4e2d:\u8fd9\u4e2a\u7cfb\u7edf\u4e5f\u592a\u5751\u4e86 -> VI:H\u1ec7 th\u1ed1ng n\u00e0y \u0111\u00fang l\u00e0 l\u1eeba \u0111\u1ea3o\n"
        "\u4e2d:\u4f60\u7ed9\u6211\u7b49\u7740 -> VI:M\u00e0y \u0111\u1ee3i \u0111\u1ea5y\n"
        "\u4e2d:\u8d70\u5427 -> VI:\u0110i th\u00f4i\n"
        "\u4e2d:\u77e5\u9053\u4e86 -> VI:Bi\u1ebft r\u1ed3i\n"
        "\u4e2d:\u4f60\u4ee5\u4e3a\u4f60\u662f\u8c01 -> VI:M\u00e0y t\u01b0\u1edfng m\u00e0y l\u00e0 ai\n"
        "\u4e2d:\u6211\u6709\u4e09\u6761\u547d -> VI:T\u00f4i c\u00f3 ba m\u1ea1ng\n\n"
        "Return valid JSON only."
    )


def _legacy_translation_user_payload_dubbing(
    batch: list[ASRSegment],
    context_before: list[ASRSegment] | None = None,
) -> str:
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
        for zh, vi in _translation_glossary().items()
        if any(zh in segment.text_zh for segment in batch)
    ]
    context_section = ""
    if context_before:
        context_section = (
            "CONTEXT (previous lines for reference only; do NOT translate these again):\n"
            + "\n".join(f"  [{segment.index}] {segment.text_zh}" for segment in context_before)
            + "\n\n"
        )
    return (
        context_section
        + "Translate this JSON payload. The source lines are in items. Return exactly this shape: "
        '{"translations":[{"index":0,"text_vi":"Không ngờ tôi lại xuyên không","tone":"neutral"}]}. '
        "tone must be one of: neutral, question, energetic, sad, soft. "
        'Do not copy the example text. Never use "...", "???", placeholders, or empty text. '
        "Use each item's max_chars as a STRICT hard limit. "
        "If a natural translation exceeds max_chars, produce a shorter but still meaningful version. "
        "Never produce a translation that will be cut mid-word or mid-clause. "
        "Example: if a full translation is 'Nh\u01b0ng t\u00f4i kh\u00f4ng th\u1ea5y th\u00f4ng minh h\u01a1n' but it is too long, "
        "output '\u0110\u00e2u th\u1ea5y kh\u00e1c g\u00ec' or 'T\u00f4i v\u1eabn ch\u01b0a th\u1ea5y kh\u00e1c'. "
        "Keep pronoun choices and tone consistent across the context and all items. "
        "If a line is very short or fragmented, use the previous context and surrounding items to infer meaning. "
        "Keep terminology consistent across all items in this batch. "
        "If a line is only a continuation word, translate it naturally for Vietnamese dubbing.\n"
        + json.dumps({"glossary": glossary, "items": items}, ensure_ascii=False)
    )


def _translation_system_prompt() -> str:
    mode = _translation_mode()
    base = (
        "You are a professional Chinese-to-Vietnamese translator for Chinese web drama, "
        "cultivation, fantasy, system, isekai, game, and anime-style videos.\n\n"
        "TASK:\n"
        "- Translate Chinese into natural Vietnamese with full Vietnamese diacritics.\n"
        "- Lines in the batch are consecutive lines from the same scene. Use previous and next context.\n"
        "- Keep every index exactly once. Do not add, merge, remove, or reorder lines.\n"
        "- Do not explain, comment, summarize, moralize, or answer the speaker.\n"
        "- If source text has likely OCR/ASR mistakes, silently infer the most likely meaning from context.\n"
        "- Never output Chinese characters in text_vi.\n"
        "- Never output meta/review text such as: Can xem lai, C\u1ea7n xem l\u1ea1i, "
        "Ban vui long cung cap, B\u1ea1n vui l\u00f2ng cung c\u1ea5p, Khong co cau tieng, "
        "Cau tieng Viet:, C\u00e2u ti\u1ebfng Vi\u1ec7t:, Luu y:, L\u01b0u \u00fd:.\n\n"
        "PRONOUNS:\n"
        "- Cultivation/fantasy/ancient scenes: prefer ta/ng\u01b0\u01a1i/con/cha/m\u1eb9/phu qu\u00e2n/phu nh\u00e2n when suitable.\n"
        "- Modern scenes: use t\u00f4i/anh/em/c\u1eadu/m\u00e0y depending on context.\n"
        "- Keep pronouns consistent inside the same scene.\n\n"
        "TERMS:\n"
        "- \u7a7f\u8d8a = xuy\u00ean kh\u00f4ng\n"
        "- \u91d1\u624b\u6307 = b\u00e0n tay v\u00e0ng\n"
        "- \u7cfb\u7edf = h\u1ec7 th\u1ed1ng\n"
        "- \u91cd\u751f = tr\u00f9ng sinh\n"
        "- \u7075\u6c14 = linh kh\u00ed\n"
        "- \u5f00\u7a8d = khai tr\u00ed when talking about children or awakening intelligence\n"
        "- \u8e0f\u9a6c/\u4ed6\u5988 in slang means a curse, not a horse.\n\n"
    )
    if mode == "dubbing":
        mode_rules = (
            "MODE: dubbing/TTS.\n"
            "- Translate into concise spoken Vietnamese.\n"
            "- Try to fit max_chars, but never destroy the core meaning.\n"
            "- Shorten filler first; keep names, intent, and key terms.\n\n"
        )
    else:
        mode_rules = (
            "MODE: subtitle/transcript.\n"
            "- Prioritize complete meaning, natural Vietnamese, and scene context.\n"
            "- Do not over-compress just to satisfy max_chars.\n"
            "- Do not cut a line into a vague fragment when the source has clear meaning.\n\n"
        )
    output_rule = (
        "OUTPUT:\n"
        "Return valid JSON only in exactly this shape:\n"
        "{\"translations\":[{\"index\":0,\"text_vi\":\"...\",\"tone\":\"neutral\"}]}\n"
        "tone must be one of: neutral, question, energetic, sad, soft.\n"
    )
    return base + mode_rules + output_rule


def _translation_user_payload(
    batch: list[ASRSegment],
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
) -> str:
    mode = _translation_mode()
    items: list[dict[str, Any]] = []
    for segment in batch:
        item: dict[str, Any] = {
            "index": segment.index,
            "start": segment.start,
            "end": segment.end,
            "duration": round(_segment_duration(segment), 3),
            "text_zh": segment.text_zh,
        }
        if mode == "dubbing":
            item["max_chars"] = _max_chars_for_segment(segment)
        items.append(item)

    glossary = [
        {"zh": zh, "vi": vi}
        for zh, vi in _translation_glossary().items()
        if any(zh in segment.text_zh for segment in batch)
    ]
    payload = {
        "task": "translate_current_batch_only",
        "mode": mode,
        "rules": [
            "Translate only current_batch.",
            "previous_context and next_context are for context only; do not output them.",
            "Keep every index exactly once.",
            "Do not add, merge, remove, or reorder lines.",
            "No meta replies. No review placeholders.",
            "Infer OCR/ASR errors from context.",
        ],
        "forbidden_outputs": [
            "C\u1ea7n xem l\u1ea1i",
            "B\u1ea1n vui l\u00f2ng cung c\u1ea5p",
            "Mong b\u1ea1n cung c\u1ea5p",
            "Kh\u00f4ng c\u00f3 c\u00e2u ti\u1ebfng",
            "C\u00e2u ti\u1ebfng Vi\u1ec7t:",
            "L\u01b0u \u00fd:",
            "N\u1ebfu b\u1ea1n c\u00f3 th\u00eam th\u00f4ng tin",
        ],
        "previous_context": [
            {"index": segment.index, "text_zh": segment.text_zh}
            for segment in (context_before or [])
        ],
        "current_batch": items,
        "next_context": [
            {"index": segment.index, "text_zh": segment.text_zh}
            for segment in (context_after or [])
        ],
        "glossary": glossary,
        "output_schema": {
            "translations": [
                {"index": 0, "text_vi": "b\u1ea3n d\u1ecbch ti\u1ebfng Vi\u1ec7t", "tone": "neutral"}
            ]
        },
    }
    return json.dumps(payload, ensure_ascii=False)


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


def _ollama_request_options(model: str, temperature: float | None = None) -> dict[str, Any]:
    options: dict[str, Any] = {
        "temperature": _env_float("OLLAMA_TRANSLATE_TEMPERATURE", 0.1) if temperature is None else temperature,
        "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", "1024")),
    }
    return options


def _ollama_chat_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_format: bool = False,
    temperature: float | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "stream": False,
        "messages": messages,
        "options": _ollama_request_options(model, temperature=temperature),
    }
    if json_format:
        payload["format"] = "json"
    if "qwen3" in model.lower():
        payload["think"] = False
        payload["chat_template_kwargs"] = {"enable_thinking": False}
        if messages:
            messages[0]["content"] = "/no_think\n" + messages[0]["content"]
    return payload


def _ollama_messages_to_prompt(messages: list[dict[str, str]]) -> str:
    blocks: list[str] = []
    for message in messages:
        role = str(message.get("role") or "user").upper()
        content = str(message.get("content") or "").strip()
        if content:
            blocks.append(f"{role}:\n{content}")
    return "\n\n".join(blocks)


def _ollama_generate_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_format: bool = False,
    temperature: float | None = None,
) -> dict[str, Any]:
    copied_messages = [dict(message) for message in messages]
    payload: dict[str, Any] = {
        "model": model,
        "stream": False,
        "prompt": _ollama_messages_to_prompt(copied_messages),
        "options": _ollama_request_options(model, temperature=temperature),
    }
    if json_format:
        payload["format"] = "json"
    if "qwen3" in model.lower():
        payload["think"] = False
        payload["chat_template_kwargs"] = {"enable_thinking": False}
        if copied_messages:
            copied_messages[0]["content"] = "/no_think\n" + copied_messages[0]["content"]
            payload["prompt"] = _ollama_messages_to_prompt(copied_messages)
    return payload


async def _ollama_message_content(
    client: Any,
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    json_format: bool = False,
    temperature: float | None = None,
) -> str:
    import httpx

    chat_messages = [dict(message) for message in messages]
    response = await client.post(
        f"{base_url}/api/chat",
        json=_ollama_chat_payload(
            model,
            chat_messages,
            json_format=json_format,
            temperature=temperature,
        ),
    )
    if response.status_code == 404:
        logger.warning("Ollama /api/chat khong kha dung cho model %s; chuyen sang /api/generate.", model)
        response = await client.post(
            f"{base_url}/api/generate",
            json=_ollama_generate_payload(
                model,
                messages,
                json_format=json_format,
                temperature=temperature,
            ),
        )
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError:
        raise
    payload = response.json()
    return str(payload.get("message", {}).get("content") or payload.get("response") or "")


def _looks_unusable_translation(text: str) -> bool:
    compact = "".join(text.split())
    if not compact:
        return True
    punctuation = set("?.!,;:。！？…-–—_\"'`")
    if all(char in punctuation for char in compact):
        return True
    if compact.count("?") >= 2 and compact.count("?") >= len(compact) / 2:
        return True
    stripped = text.strip()
    if _BAD_PATTERN_REGEX.search(stripped):
        return True
    return len(stripped) > 2 and bool(_ENGLISH_ONLY_REGEX.fullmatch(stripped))


def _strip_bad_wrapping(text: str) -> str:
    """Remove wrapper-only markdown/parentheses while preserving the inner text."""
    stripped = text.strip()
    match = re.match(r"^\*\((.+)\)\*$", stripped)
    if match:
        stripped = match.group(1).strip()
    if stripped.startswith("*") and stripped.endswith("*") and len(stripped) > 2:
        stripped = stripped[1:-1].strip()
    if stripped.startswith("(") and stripped.endswith(")") and len(stripped) > 2:
        stripped = stripped[1:-1].strip()
    if stripped.startswith("[") and stripped.endswith("]") and len(stripped) > 2:
        stripped = stripped[1:-1].strip()
    return stripped


def _ocr_text_looks_garbled(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < 2:
        return True
    cjk_count = sum(1 for char in stripped if "\u3400" <= char <= "\u9fff")
    if cjk_count / max(1, len(stripped)) < 0.4:
        return True
    return bool(re.search(r"(.)\1{4,}", stripped))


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
        override = _short_translation_override(segment)
        raw_text_vi = str(item.get("text_vi") or item.get("vi") or item.get("translation") or "").strip()
        text_vi = override or _strip_bad_wrapping(raw_text_vi)
        if _looks_unusable_translation(text_vi):
            raise TranslationError(f"missing_translation_for_segment_{index}")
        tone = str(item.get("tone") or "neutral").strip().lower()
        if tone not in TRANSLATION_TONES:
            tone = "neutral"
        max_chars = _max_chars_for_segment(segment)
        original_length = len(text_vi)
        text_vi = _finalize_translation_text(segment, text_vi)
        if _translation_mode() == "dubbing" and len(text_vi) < original_length:
            logger.info(
                "segment %s shortened from %s to %s chars (max_chars=%s, zh='%s')",
                segment.index,
                original_length,
                len(text_vi),
                max_chars,
                segment.text_zh[:30],
            )
        results.append(TranslationSegment(index=segment.index, text_zh=segment.text_zh, text_vi=text_vi, tone=tone))

    if not results:
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={len(results)}")
    return sorted(results, key=lambda item: item.index)


async def _translate_with_ollama(
    batch: list[ASRSegment],
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> list[TranslationSegment]:
    import httpx

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    resolved_model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    timeout = float(os.getenv("OLLAMA_TRANSLATE_TIMEOUT", "180"))
    async with httpx.AsyncClient(timeout=timeout) as client:
        content = await _ollama_message_content(
            client,
            base_url,
            resolved_model,
            [
                {"role": "system", "content": _translation_system_prompt()},
                {
                    "role": "user",
                    "content": _translation_user_payload(
                        batch,
                        context_before=context_before,
                        context_after=context_after,
                    ),
                },
            ],
            json_format=True,
            temperature=temperature,
        )
    if "<think>" in content.lower():
        logger.warning("Nội dung suy luận bị lẫn vào kết quả dịch; hãy kiểm tra phiên bản Ollama/model.")
    if not content:
        raise TranslationError("ollama_empty_response")
    return _parse_translation_payload(content, batch)


def _openrouter_model_chain() -> list[str]:
    primary_model = os.getenv("OPENROUTER_MODEL", "google/gemma-4-31b-it:free")
    return _dedupe_nonempty(
        [primary_model]
        + _csv_env_values("OPENROUTER_FALLBACK_MODELS")
        + OPENROUTER_FALLBACK_MODELS
    )


def _openrouter_headers(api_key: str) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    site_url = os.getenv("OPENROUTER_SITE_URL", "https://github.com/VuDat2k6/CN2VN").strip()
    app_title = os.getenv("OPENROUTER_APP_TITLE", "CN2VN Dubbing Pipeline").strip()
    if site_url:
        headers["HTTP-Referer"] = site_url
    if app_title:
        headers["X-Title"] = app_title
        headers["X-OpenRouter-Title"] = app_title
    return headers


def _chat_completion_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices") if isinstance(payload, dict) else None
    first_choice = choices[0] if isinstance(choices, list) and choices else {}
    message = first_choice.get("message") if isinstance(first_choice, dict) else {}
    content = message.get("content") if isinstance(message, dict) else ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                text = part.get("text") or part.get("content")
                if text:
                    parts.append(str(text))
            elif part:
                parts.append(str(part))
        return "\n".join(parts)
    return str(content or "")


def _openrouter_error_is_retryable(error: Any) -> bool:
    if not isinstance(error, dict):
        return False
    code = str(error.get("code") or "")
    message = str(error.get("message") or error).lower()
    return code in {"429", "503"} or "rate" in message or "capacity" in message or "temporar" in message


async def _openrouter_chat_content(
    messages: list[dict[str, str]],
    *,
    json_format: bool = False,
    max_tokens: int | None = None,
    temperature: float | None = None,
) -> str:
    import httpx

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise TranslationError("openrouter_api_key_not_set")

    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    timeout = _env_float("OPENROUTER_TRANSLATE_TIMEOUT", 90.0)
    request_temperature = (
        _env_float("OPENROUTER_TRANSLATE_TEMPERATURE", 0.1)
        if temperature is None
        else temperature
    )
    request_max_tokens = max_tokens or _env_int("OPENROUTER_MAX_TOKENS", 2048)
    last_error: Exception | None = None

    for current_model in _openrouter_model_chain():
        request_json: dict[str, Any] = {
            "model": current_model,
            "messages": messages,
            "temperature": request_temperature,
            "max_tokens": request_max_tokens,
        }
        if json_format:
            request_json["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{base_url}/chat/completions",
                    headers=_openrouter_headers(api_key),
                    json=request_json,
                )
        except httpx.HTTPError as exc:
            logger.warning("OpenRouter model %s loi mang/timeout: %s", current_model, _exception_message(exc))
            last_error = exc
            continue

        if response.status_code in {429, 503}:
            last_error = TranslationError(f"openrouter_rate_limit_{response.status_code}:{current_model}")
            logger.warning("OpenRouter model %s bi gioi han (%s); thu model ke tiep.", current_model, response.status_code)
            continue
        if response.status_code == 401:
            raise TranslationError("openrouter_invalid_api_key")
        if response.status_code == 402:
            raise TranslationError("openrouter_insufficient_balance")
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = response.text[:300].replace("\n", " ")
            raise TranslationError(f"openrouter_http_{response.status_code}:{detail}") from exc

        payload = response.json()
        error = payload.get("error") if isinstance(payload, dict) else None
        if error:
            if _openrouter_error_is_retryable(error):
                last_error = TranslationError(f"openrouter_retryable_error:{current_model}:{error}")
                logger.warning("OpenRouter model %s tra loi retryable; thu model ke tiep.", current_model)
                continue
            raise TranslationError(f"openrouter_api_error:{error}")

        content = _chat_completion_content(payload)
        if not content:
            last_error = TranslationError(f"openrouter_empty_response:{current_model}")
            continue

        actual_model = str(payload.get("model") or current_model) if isinstance(payload, dict) else current_model
        if actual_model != current_model:
            logger.info("OpenRouter OK: requested=%s actual=%s", current_model, actual_model)
        else:
            logger.info("OpenRouter OK: model=%s", current_model)
        return content

    raise TranslationError(f"openrouter_all_models_exhausted:{_exception_message(last_error or TranslationError('unknown'))}")


async def _translate_with_openrouter(
    batch: list[ASRSegment],
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
) -> list[TranslationSegment]:
    content = await _openrouter_chat_content(
        [
            {"role": "system", "content": _translation_system_prompt()},
            {
                "role": "user",
                "content": _translation_user_payload(
                    batch,
                    context_before=context_before,
                    context_after=context_after,
                ),
            },
        ],
        json_format=True,
        max_tokens=_env_int("OPENROUTER_MAX_TOKENS", 2048),
    )
    return _parse_translation_payload(content, batch)


async def _deepseek_chat_completion(request_json: dict[str, Any], *, timeout: float) -> dict[str, Any]:
    import httpx

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise TranslationError("deepseek_api_key_not_set")

    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    max_retries = max(1, _env_int("DEEPSEEK_MAX_RETRIES", 3))
    retry_delay = max(0.0, _env_float("DEEPSEEK_RETRY_DELAY_SECONDS", 5.0))
    for attempt in range(max_retries):
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{base_url}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=request_json,
            )
        if response.status_code == 429:
            if attempt < max_retries - 1:
                wait_seconds = retry_delay * (2**attempt)
                logger.warning(
                    "DeepSeek 429, retry %s/%s sau %.1fs.",
                    attempt + 1,
                    max_retries,
                    wait_seconds,
                )
                if wait_seconds > 0:
                    await asyncio.sleep(wait_seconds)
                continue
            raise TranslationError("deepseek_rate_limit_exhausted")
        if response.status_code == 401:
            raise TranslationError("deepseek_invalid_api_key")
        if response.status_code == 402:
            raise TranslationError("deepseek_insufficient_balance")
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = response.text[:300].replace("\n", " ")
            raise TranslationError(f"deepseek_http_{response.status_code}:{detail}") from exc
        payload = response.json()
        if not isinstance(payload, dict):
            raise TranslationError("deepseek_returned_non_object_json")
        return payload
    raise TranslationError("deepseek_rate_limit_exhausted")


async def _translate_with_deepseek(
    batch: list[ASRSegment],
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
) -> list[TranslationSegment]:
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash").strip() or "deepseek-v4-flash"
    timeout = _env_float("DEEPSEEK_TRANSLATE_TIMEOUT", 60.0)
    temperature = _env_float("DEEPSEEK_TRANSLATE_TEMPERATURE", 0.1)
    max_tokens = _env_int("DEEPSEEK_MAX_TOKENS", 2048)
    thinking_mode = os.getenv("DEEPSEEK_THINKING", "disabled").strip().lower() or "disabled"
    request_json: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": _translation_system_prompt()},
            {
                "role": "user",
                "content": _translation_user_payload(
                    batch,
                    context_before=context_before,
                    context_after=context_after,
                ),
            },
        ],
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "max_tokens": max_tokens,
    }
    if thinking_mode in {"enabled", "disabled"}:
        request_json["thinking"] = {"type": thinking_mode}
    payload = await _deepseek_chat_completion(request_json, timeout=timeout)

    usage = payload.get("usage") if isinstance(payload, dict) else None
    if isinstance(usage, dict):
        from .cost_tracker import record_usage

        input_tokens = int(usage.get("prompt_tokens") or 0)
        cache_hit_tokens = int(usage.get("prompt_cache_hit_tokens") or 0)
        output_tokens = int(usage.get("completion_tokens") or 0)
        record_usage(input_tokens, cache_hit_tokens, output_tokens)
        logger.info(
            "DeepSeek tokens: input=%s cache_hit=%s output=%s",
            input_tokens,
            cache_hit_tokens,
            output_tokens,
        )

    choices = payload.get("choices") if isinstance(payload, dict) else None
    first_choice = choices[0] if isinstance(choices, list) and choices else {}
    message = first_choice.get("message") if isinstance(first_choice, dict) else {}
    content = str(message.get("content") or "")
    if not content:
        raise TranslationError("deepseek_empty_response")
    return _parse_translation_payload(content, batch)


async def _repair_deepseek_translation(
    segment: ASRSegment,
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
) -> TranslationSegment:
    override = _short_translation_override(segment)
    if override:
        return TranslationSegment(segment.index, segment.text_zh, shorten_translation(override, _max_chars_for_segment(segment)))

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise TranslationError("deepseek_api_key_not_set_for_repair")

    model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash").strip() or "deepseek-v4-flash"
    timeout = _env_float("DEEPSEEK_TRANSLATE_TIMEOUT", 60.0)
    max_chars = _max_chars_for_segment(segment)
    before = context_before or []
    after = context_after or []
    context_text = (
        _context_text("Ngu canh truoc", before)
        + f"Cau can dich: {segment.text_zh}\n"
        + _context_text("Ngu canh sau", after)
    )
    length_rule = (
        f"Gioi han {max_chars} ky tu. "
        if _translation_mode() == "dubbing"
        else "Uu tien dich du nghia, tu nhien; khong ep ngan theo gioi han ky tu. "
    )
    prompt = (
        "Dich cau tieng Trung sau sang tieng Viet tu nhien cho long tieng phim ngan web drama "
        "the loai xuyen khong/he thong. "
        + length_rule
        + "Dung dung thuat ngu: xuyen khong, he thong, ban tay vang, trung sinh. "
        "Chi tra ve ban dich tieng Viet, khong giai thich, khong markdown, khong chu Trung. "
        "Neu ban dich day du qua dai, hay rut gon nhung van giu dung nghia; khong cat giua tu hoac giua y.\n"
        + context_text
    )
    payload = await _deepseek_chat_completion(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "thinking": {"type": os.getenv("DEEPSEEK_THINKING", "disabled").strip().lower() or "disabled"},
            "temperature": _env_float("DEEPSEEK_TRANSLATE_TEMPERATURE", 0.1),
            "max_tokens": 256,
        },
        timeout=timeout,
    )

    usage = payload.get("usage") if isinstance(payload, dict) else None
    if isinstance(usage, dict):
        from .cost_tracker import record_usage

        record_usage(
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("prompt_cache_hit_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
        )

    choices = payload.get("choices") if isinstance(payload, dict) else None
    first_choice = choices[0] if isinstance(choices, list) and choices else {}
    message = first_choice.get("message") if isinstance(first_choice, dict) else {}
    text_vi = _clean_repair_text(str(message.get("content") or "")).strip('"').strip("'")
    if not text_vi:
        raise TranslationError(f"deepseek_repair_empty_for_segment_{segment.index}")
    repaired = TranslationSegment(segment.index, segment.text_zh, _finalize_translation_text(segment, text_vi))
    validate_translations_for_tts([repaired])
    return repaired


async def _repair_openrouter_translation(
    segment: ASRSegment,
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
) -> TranslationSegment:
    override = _short_translation_override(segment)
    if override:
        return TranslationSegment(segment.index, segment.text_zh, shorten_translation(override, _max_chars_for_segment(segment)))

    max_chars = _max_chars_for_segment(segment)
    before = context_before or []
    after = context_after or []
    context_text = (
        _context_text("Ngu canh truoc", before)
        + f"Cau can dich: {segment.text_zh}\n"
        + _context_text("Ngu canh sau", after)
    )
    length_rule = (
        f"Gioi han {max_chars} ky tu. "
        if _translation_mode() == "dubbing"
        else "Uu tien dich du nghia, tu nhien; khong ep ngan theo gioi han ky tu. "
    )
    prompt = (
        "Ban la dich gia phim ngan Trung Quoc sang tieng Viet, the loai he thong/xuyen khong/anime. "
        "Dich cau sau thanh mot cau tieng Viet tu nhien de long tieng, khong dich sat chu. "
        + length_rule
        + "Dung dung thuat ngu: xuyen khong, he thong, ban tay vang, trung sinh. "
        "Chi tra ve ban dich tieng Viet, khong giai thich, khong markdown, khong chu Trung. "
        "Neu ban dich day du qua dai, hay rut gon nhung van giu dung nghia; khong cat giua tu hoac giua y.\n"
        + context_text
    )
    content = await _openrouter_chat_content(
        [{"role": "user", "content": prompt}],
        max_tokens=256,
        temperature=0.1,
    )
    text_vi = _clean_repair_text(content).strip('"').strip("'")
    if not text_vi:
        raise TranslationError(f"openrouter_repair_empty_for_segment_{segment.index}")
    repaired = TranslationSegment(segment.index, segment.text_zh, _finalize_translation_text(segment, text_vi))
    validate_translations_for_tts([repaired])
    return repaired


def _segment_context(
    segment: ASRSegment,
    batch: list[ASRSegment],
    window: int = 2,
) -> tuple[list[ASRSegment], list[ASRSegment]]:
    positions = {item.index: position for position, item in enumerate(batch)}
    position = positions.get(segment.index)
    if position is None:
        return [], []
    before = batch[max(0, position - window) : position]
    after = batch[position + 1 : position + 1 + window]
    return before, after


def _context_text(label: str, segments: list[ASRSegment]) -> str:
    if not segments:
        return f"{label}: (khong co)\n"
    return f"{label}: " + " / ".join(segment.text_zh for segment in segments) + "\n"


def _translation_escalation_enabled() -> bool:
    return os.getenv("CN2VN_TRANSLATION_ESCALATION", "true").lower() in {"1", "true", "yes", "on"}


async def _repair_ollama_translation(
    segment: ASRSegment,
    *,
    context_before: list[ASRSegment] | None = None,
    context_after: list[ASRSegment] | None = None,
    model: str | None = None,
    temperature: float | None = None,
    allow_generic_fallback: bool = True,
) -> TranslationSegment:
    import httpx

    override = _short_translation_override(segment)
    if override:
        return TranslationSegment(segment.index, segment.text_zh, shorten_translation(override, _max_chars_for_segment(segment)))

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    resolved_model = model or os.getenv("OLLAMA_REPAIR_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    timeout = float(os.getenv("OLLAMA_TRANSLATE_TIMEOUT", "180"))
    before = context_before or []
    after = context_after or []
    prompt = "".join(
        [
            "Ban la dich gia phim ngan Trung Quoc sang tieng Viet, the loai he thong/xuyen khong/anime. ",
            "Dich cau sau thanh mot cau tieng Viet tu nhien de long tieng, khong dich sat chu. ",
            "Dung thuat ngu: xuyen khong, ban tay vang, he thong, trung sinh, Terra. ",
            "Neu cau khong ro, hay suy doan nghia gan nhat theo ngu canh phim va cac cau xung quanh. ",
            "Neu ban dich day du qua dai, hay rut gon nhung van giu dung nghia; khong cat giua tu hoac giua y. ",
            "Chi tra ve mot cau tieng Viet trong dau ngoac kep, khong de chu Han/Trung/Chinese. ",
            _context_text("Ngu canh truoc", before),
            f"Cau tieng Trung: {segment.text_zh}\n",
            _context_text("Ngu canh sau", after),
        ]
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        content = await _ollama_message_content(
            client,
            base_url,
            resolved_model,
            [{"role": "user", "content": prompt}],
            temperature=temperature,
        )
    text_vi = _clean_repair_text(content).strip('"').strip("'")
    if not text_vi:
        raise TranslationError(f"translation_repair_empty_for_segment_{segment.index}")
    text_vi = _finalize_translation_text(segment, text_vi)
    repaired = TranslationSegment(segment.index, segment.text_zh, text_vi)
    try:
        validate_translations_for_tts([repaired])
    except TranslationError:
        if not allow_generic_fallback or not _allow_generic_translation_repair():
            raise
        fallback = shorten_translation(_generic_translation_repair_text_for_segment(segment), _max_chars_for_segment(segment))
        repaired = TranslationSegment(segment.index, segment.text_zh, fallback)
    return repaired


async def _escalate_ollama_translation(segment: ASRSegment, batch: list[ASRSegment]) -> TranslationSegment:
    primary_model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    final_model = os.getenv("OLLAMA_ESCALATION_MODEL", "qwen3:8b")
    context_before, context_after = _segment_context(segment, batch, _env_int("CN2VN_TRANSLATION_CONTEXT_WINDOW", 4))

    try:
        logger.info("Sửa dịch bằng cùng model %s cho segment %s.", primary_model, segment.index)
        return await _repair_ollama_translation(
            segment,
            context_before=context_before,
            context_after=context_after,
            model=primary_model,
            temperature=_env_float("OLLAMA_CONTEXT_REPAIR_TEMPERATURE", 0.0),
            allow_generic_fallback=False,
        )
    except Exception as exc:
        logger.info(
            "Sửa dịch bằng cùng model chưa đạt cho segment %s: %s. Leo lên model %s.",
            segment.index,
            _exception_message(exc),
            final_model,
        )

    return await _repair_ollama_translation(
        segment,
        context_before=context_before,
        context_after=context_after,
        model=final_model,
        temperature=_env_float("OLLAMA_ESCALATION_TEMPERATURE", 0.0),
        allow_generic_fallback=True,
    )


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
                if _translation_escalation_enabled():
                    by_index[index] = await _escalate_ollama_translation(segment, batch)
                else:
                    by_index[index] = await _repair_ollama_translation(segment)
    completed = [by_index.get(segment.index) for segment in batch]
    if any(item is None for item in completed):
        present = sum(item is not None for item in completed)
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={present}")
    return [item for item in completed if item is not None]


async def _complete_openrouter_translations(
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
            if segment is None:
                continue
            context_before, context_after = _segment_context(segment, batch, _env_int("CN2VN_TRANSLATION_CONTEXT_WINDOW", 4))
            try:
                repaired = await _repair_ollama_translation(
                    segment,
                    context_before=context_before,
                    context_after=context_after,
                    model=os.getenv("OLLAMA_REPAIR_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
                    temperature=_env_float("OLLAMA_CONTEXT_REPAIR_TEMPERATURE", 0.0),
                    allow_generic_fallback=False,
                )
                validate_translations_for_tts([repaired])
                by_index[index] = repaired
                continue
            except Exception as exc:
                logger.warning("Ollama repair failed for OpenRouter segment %s: %s", index, _exception_message(exc))

            try:
                repaired = await _repair_openrouter_translation(
                    segment,
                    context_before=context_before,
                    context_after=context_after,
                )
                by_index[index] = repaired
                continue
            except Exception as exc:
                logger.warning("OpenRouter repair failed for segment %s: %s", index, _exception_message(exc))

            if _allow_generic_translation_repair():
                fallback = _finalize_translation_text(segment, _generic_translation_repair_text_for_segment(segment))
                by_index[index] = TranslationSegment(index, segment.text_zh, fallback)
            else:
                raise TranslationError(f"repair_exhausted_all_options_for_segment_{index}")

    completed = [by_index.get(segment.index) for segment in batch]
    if any(item is None for item in completed):
        present = sum(item is not None for item in completed)
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={present}")
    return [item for item in completed if item is not None]


async def _complete_deepseek_translations(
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
    if not repair_indexes:
        return _require_complete_translations(batch, translations)

    segment_by_index = {segment.index: segment for segment in batch}
    for index in sorted(repair_indexes):
        segment = segment_by_index.get(index)
        if segment is None:
            continue
        context_before, context_after = _segment_context(segment, batch, _env_int("CN2VN_TRANSLATION_CONTEXT_WINDOW", 4))
        try:
            repaired = await _repair_ollama_translation(
                segment,
                context_before=context_before,
                context_after=context_after,
                model=os.getenv("OLLAMA_REPAIR_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
                temperature=_env_float("OLLAMA_CONTEXT_REPAIR_TEMPERATURE", 0.0),
                allow_generic_fallback=False,
            )
            validate_translations_for_tts([repaired])
            by_index[index] = repaired
            continue
        except Exception as exc:
            logger.warning("Ollama repair failed for DeepSeek segment %s: %s", index, _exception_message(exc))

        try:
            repaired = await _repair_deepseek_translation(
                segment,
                context_before=context_before,
                context_after=context_after,
            )
            by_index[index] = repaired
            continue
        except Exception as exc:
            logger.warning("DeepSeek repair failed for segment %s: %s", index, _exception_message(exc))

        if _allow_generic_translation_repair():
            fallback = _finalize_translation_text(segment, _generic_translation_repair_text_for_segment(segment))
            by_index[index] = TranslationSegment(index, segment.text_zh, fallback)
        else:
            raise TranslationError(f"repair_exhausted_deepseek_segment_{index}")

    completed = [by_index.get(segment.index) for segment in batch]
    if any(item is None for item in completed):
        present = sum(item is not None for item in completed)
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={present}")
    return [item for item in completed if item is not None]


def _allow_offline_fallback() -> bool:
    return _fallback_provider() == "offline"


def _fallback_provider() -> str:
    raw = os.getenv("CN2VN_TRANSLATION_FALLBACK", "offline").strip().lower()
    if raw in {"0", "false", "no", "none", "off"}:
        return ""
    if raw in {"1", "true", "yes"}:
        return "offline"
    return raw


def _offline_translate_batch(batch: list[ASRSegment]) -> list[TranslationSegment]:
    return [
        TranslationSegment(
            segment.index,
            segment.text_zh,
            shorten_translation(_offline_translate(segment.text_zh), _max_chars_for_segment(segment)),
        )
        for segment in batch
    ]


def _require_complete_translations(
    batch: list[ASRSegment],
    translations: list[TranslationSegment],
) -> list[TranslationSegment]:
    by_index = {item.index: item for item in translations}
    completed = [by_index.get(segment.index) for segment in batch]
    if any(item is None for item in completed):
        present = sum(item is not None for item in completed)
        raise TranslationError(f"translation_count_mismatch expected={len(batch)} actual={present}")
    return [item for item in completed if item is not None]


def _emit_progress(callback: ProgressCallback | None, event: dict[str, Any]) -> None:
    if callback is None:
        return
    try:
        callback(event)
    except Exception:
        logger.warning("Không gửi được progress dịch: %s", event, exc_info=True)


async def _translate_provider_batch(
    batch: list[ASRSegment],
    *,
    provider: str,
    previous_context: list[ASRSegment],
    next_context: list[ASRSegment],
) -> list[TranslationSegment]:
    if provider == "offline":
        return _offline_translate_batch(batch)
    if provider == "ollama":
        try:
            translated = await _translate_with_ollama(
                batch,
                context_before=previous_context,
                context_after=next_context,
            )
        except Exception as exc:
            logger.warning("Ollama batch translate failed; repairing per segment: %s", _exception_message(exc))
            if _translation_escalation_enabled():
                translated = [await _escalate_ollama_translation(segment, batch) for segment in batch]
            else:
                translated = [await _repair_ollama_translation(segment) for segment in batch]
        return await _complete_ollama_translations(batch, translated)
    if provider == "deepseek":
        translated = await _translate_with_deepseek(
            batch,
            context_before=previous_context,
            context_after=next_context,
        )
        return await _complete_deepseek_translations(batch, translated)
    if provider == "openrouter":
        translated = await _translate_with_openrouter(
            batch,
            context_before=previous_context,
            context_after=next_context,
        )
        return await _complete_openrouter_translations(batch, translated)
    raise TranslationError(f"unsupported_translation_provider:{provider}")


async def _fallback_translate_batch(
    batch: list[ASRSegment],
    *,
    provider: str,
    fallback_provider: str,
    previous_context: list[ASRSegment],
    next_context: list[ASRSegment],
    batch_timeout: float,
) -> list[TranslationSegment]:
    if not fallback_provider or fallback_provider == provider:
        raise TranslationError(f"translation_fallback_disabled_or_same_provider:{fallback_provider or 'none'}")
    if fallback_provider == "offline" and not _allow_placeholder_translation():
        raise TranslationError("offline_fallback_not_allowed")
    logger.warning("Provider %s failed; falling back to %s.", provider, fallback_provider)
    fallback_operation = _translate_provider_batch(
        batch,
        provider=fallback_provider,
        previous_context=previous_context,
        next_context=next_context,
    )
    if batch_timeout > 0:
        return await asyncio.wait_for(fallback_operation, timeout=batch_timeout)
    return await fallback_operation


async def _translate_batch_with_retry(
    batch: list[ASRSegment],
    *,
    provider: str,
    fallback_provider: str,
    previous_context: list[ASRSegment],
    next_context: list[ASRSegment],
    batch_timeout: float,
    batch_number: int,
    total_batches: int,
    first_index: int | str,
    last_index: int | str,
) -> list[TranslationSegment]:
    last_error: Exception | None = None
    for attempt in range(_translation_retry_count() + 1):
        try:
            try:
                translate_operation = _translate_provider_batch(
                    batch,
                    provider=provider,
                    previous_context=previous_context,
                    next_context=next_context,
                )
                if batch_timeout > 0:
                    translated = await asyncio.wait_for(translate_operation, timeout=batch_timeout)
                else:
                    translated = await translate_operation
            except asyncio.TimeoutError as exc:
                error = (
                    f"batch_translate_timeout after {batch_timeout:g}s "
                    f"(batch={batch_number}/{total_batches}, segments={first_index}-{last_index}, provider={provider})"
                )
                logger.error(error)
                try:
                    translated = await _fallback_translate_batch(
                        batch,
                        provider=provider,
                        fallback_provider=fallback_provider,
                        previous_context=previous_context,
                        next_context=next_context,
                        batch_timeout=batch_timeout,
                    )
                except Exception as fallback_exc:
                    if _allow_placeholder_translation():
                        translated = _offline_translate_batch(batch)
                    else:
                        raise TranslationError(
                            f"{error}; fallback_failed:{_exception_message(fallback_exc)}"
                        ) from fallback_exc
                if translated is None:
                    raise TranslationError(error) from exc
            except Exception as exc:
                try:
                    translated = await _fallback_translate_batch(
                        batch,
                        provider=provider,
                        fallback_provider=fallback_provider,
                        previous_context=previous_context,
                        next_context=next_context,
                        batch_timeout=batch_timeout,
                    )
                except Exception as fallback_exc:
                    if _allow_placeholder_translation():
                        translated = _offline_translate_batch(batch)
                    else:
                        raise TranslationError(
                            f"translation_failed:{_exception_message(exc)}; "
                            f"fallback_failed:{_exception_message(fallback_exc)}"
                        ) from fallback_exc

            translated = await _repair_with_escalation(batch, translated, primary_provider=provider)
            validate_translations_for_tts(translated)
            if _has_repeated_translation_run(translated):
                raise TranslationError("repeated_translation_run")
            return translated
        except Exception as exc:
            last_error = exc
            if attempt >= _translation_retry_count():
                raise
            logger.warning(
                "Dich batch %s/%s that bai lan %s/%s: %s. Thu lai.",
                batch_number,
                total_batches,
                attempt + 1,
                _translation_retry_count() + 1,
                _exception_message(exc),
            )
    raise TranslationError(f"translation_batch_failed:{_exception_message(last_error or TranslationError('unknown'))}")


async def _repair_with_escalation(
    batch: list[ASRSegment],
    translations: list[TranslationSegment],
    *,
    primary_provider: str,
) -> list[TranslationSegment]:
    if _allow_placeholder_translation():
        return translations
    bad_indexes = set(_bad_translation_indexes(translations))
    if not bad_indexes:
        return translations

    segment_by_index = {segment.index: segment for segment in batch}
    repaired_by_index: dict[int, TranslationSegment] = {}
    for index in sorted(bad_indexes):
        segment = segment_by_index.get(index)
        if segment is None:
            continue
        context_before, context_after = _segment_context(segment, batch, _env_int("CN2VN_TRANSLATION_CONTEXT_WINDOW", 4))

        repaired: TranslationSegment | None = None

        if os.getenv("DEEPSEEK_API_KEY", "").strip():
            try:
                repaired = await _repair_deepseek_translation(
                    segment,
                    context_before=context_before,
                    context_after=context_after,
                )
                logger.info("DeepSeek repair OK segment %s.", index)
            except Exception as exc:
                logger.warning("DeepSeek repair failed segment %s: %s", index, _exception_message(exc))

        if repaired is None and os.getenv("OPENROUTER_API_KEY", "").strip():
            try:
                repaired = await _repair_openrouter_translation(
                    segment,
                    context_before=context_before,
                    context_after=context_after,
                )
                logger.info("OpenRouter repair OK segment %s.", index)
            except Exception as exc:
                logger.warning("OpenRouter repair failed segment %s: %s", index, _exception_message(exc))

        if repaired is None:
            try:
                repaired = await _repair_ollama_translation(
                    segment,
                    context_before=context_before,
                    context_after=context_after,
                    model=os.getenv("OLLAMA_REPAIR_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
                    temperature=_env_float("OLLAMA_CONTEXT_REPAIR_TEMPERATURE", 0.0),
                    allow_generic_fallback=False,
                )
                validate_translations_for_tts([repaired])
                logger.info("Ollama repair OK segment %s.", index)
            except Exception as exc:
                logger.warning("Ollama repair failed segment %s: %s", index, _exception_message(exc))
                repaired = None

        if repaired is None:
            if _allow_generic_translation_repair():
                fallback = _finalize_translation_text(segment, _generic_translation_repair_text_for_segment(segment))
                repaired = TranslationSegment(index, segment.text_zh, fallback)
                logger.warning("Generic fallback segment %s: '%s'", index, segment.text_zh[:30])
            else:
                raise TranslationError(f"repair_exhausted_all_options_for_segment_{index}")

        repaired_by_index[index] = repaired

    return [repaired_by_index.get(item.index, item) for item in translations]


async def translate_segments(
    segments: list[ASRSegment],
    provider: str | None = None,
    batch_size: int | None = None,
    progress_callback: ProgressCallback | None = None,
) -> list[TranslationSegment]:
    """Translate ASR segments using the configured provider.

    OpenRouter or DeepSeek can be the primary provider while Ollama remains the
    automatic local fallback via CN2VN_TRANSLATION_FALLBACK=ollama.
    """
    provider = (provider or os.getenv("LLM_PROVIDER", "offline")).strip().lower()
    segments = _normalize_segments_for_translation(segments)
    resolved_batch_size = max(1, batch_size or _env_int("CN2VN_TRANSLATE_BATCH_SIZE", 20))
    batch_timeout = _env_float("CN2VN_BATCH_TRANSLATE_TIMEOUT", 120.0)
    fallback_provider = _fallback_provider()
    track_deepseek_cost = provider == "deepseek" or fallback_provider == "deepseek"
    if track_deepseek_cost:
        from .cost_tracker import reset_session

        reset_session()
    results: list[TranslationSegment] = []
    context_window = _env_int("CN2VN_TRANSLATION_CONTEXT_WINDOW", 10)
    total_batches = (len(segments) + resolved_batch_size - 1) // resolved_batch_size if segments else 0
    for offset in range(0, len(segments), resolved_batch_size):
        batch = segments[offset : offset + resolved_batch_size]
        end = min(offset + resolved_batch_size, len(segments))
        previous_context = segments[max(0, offset - context_window) : offset]
        next_context = segments[end : min(len(segments), end + context_window)]
        batch_number = (offset // resolved_batch_size) + 1
        first_index = batch[0].index if batch else "-"
        last_index = batch[-1].index if batch else "-"
        garbled_segments = [segment for segment in batch if _ocr_text_looks_garbled(segment.text_zh)]
        if garbled_segments:
            logger.warning(
                "Phat hien %s segment OCR co the loi trong batch %s/%s: %s",
                len(garbled_segments),
                batch_number,
                total_batches,
                [segment.text_zh[:20] for segment in garbled_segments[:3]],
            )
        logger.info(
            "Bắt đầu dịch batch %s/%s bằng provider=%s, số đoạn=%s, index=%s-%s.",
            batch_number,
            total_batches,
            provider,
            len(batch),
            first_index,
            last_index,
        )
        _emit_progress(
            progress_callback,
            {
                "event": "batch_start",
                "provider": provider,
                "batch_number": batch_number,
                "total_batches": total_batches,
                "batch_size": len(batch),
                "total_segments": len(segments),
                "completed_batches": batch_number - 1,
                "completed_segments": len(results),
                "first_index": first_index,
                "last_index": last_index,
            },
        )
        translated = await _translate_batch_with_retry(
            batch,
            provider=provider,
            fallback_provider=fallback_provider,
            previous_context=previous_context,
            next_context=next_context,
            batch_timeout=batch_timeout,
            batch_number=batch_number,
            total_batches=total_batches,
            first_index=first_index,
            last_index=last_index,
        )
        results.extend(translated)
        logger.info(
            "Dịch xong batch %s/%s, đã có %s/%s đoạn.",
            batch_number,
            total_batches,
            len(results),
            len(segments),
        )
        _emit_progress(
            progress_callback,
            {
                "event": "batch_done",
                "provider": provider,
                "batch_number": batch_number,
                "total_batches": total_batches,
                "batch_size": len(batch),
                "total_segments": len(segments),
                "completed_batches": batch_number,
                "completed_segments": len(results),
                "first_index": first_index,
                "last_index": last_index,
            },
        )
    if track_deepseek_cost:
        from .cost_tracker import log_session_cost

        log_session_cost()
    return results
