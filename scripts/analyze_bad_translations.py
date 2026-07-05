from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


VIETNAMESE_DIACRITICS = (
    "àáảãạăắằẳẵặâấầẩẫậ"
    "èéẻẽẹêếềểễệ"
    "ìíỉĩị"
    "òóỏõọôốồổỗộơớờởỡợ"
    "ùúủũụưứừửữự"
    "ỳýỷỹỵđ"
    "ÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬ"
    "ÈÉẺẼẸÊẾỀỂỄỆ"
    "ÌÍỈĨỊ"
    "ÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢ"
    "ÙÚỦŨỤƯỨỪỬỮỰ"
    "ỲÝỶỸỴĐ"
)

WRAPPED_RE = re.compile(r"\*.*?\*|\([^)]*\)|\[[^\]]*\]")
ENGLISH_ONLY_RE = re.compile(r"^[A-Za-z0-9\s\.,!?'\-]+$")
PLACEHOLDERS = {"", "...", "???", "....", "can xem lai", "cần xem lại", "n/a", "none", "unknown"}
UNNATURAL_PREFIXES = (
    "tôi không biết",
    "không có gì",
    "không có",
    "không rõ",
    "i don't know",
)


def load_translations(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("translations", [])
    if not isinstance(payload, list):
        raise SystemExit(f"{path} khong phai file translations hop le")
    return [item for item in payload if isinstance(item, dict)]


def has_vietnamese_diacritic(text: str) -> bool:
    return any(char in VIETNAMESE_DIACRITICS for char in text)


def categorize(item: dict[str, Any]) -> list[str]:
    vi = str(item.get("text_vi") or item.get("vi") or item.get("translation") or "").strip()
    lowered = vi.lower()
    labels: list[str] = []
    if WRAPPED_RE.search(vi):
        labels.append("asterisk_bracket")
    if lowered in PLACEHOLDERS:
        labels.append("empty_or_placeholder")
    if len(vi) < 3:
        labels.append("too_short")
    if len(vi) > 2 and ENGLISH_ONLY_RE.fullmatch(vi) and not has_vietnamese_diacritic(vi):
        labels.append("english_or_no_diacritics")
    if any(lowered.startswith(prefix) for prefix in UNNATURAL_PREFIXES):
        labels.append("unnatural")
    return labels or ["ok"]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Phan loai cac dong dich CN2VN co dau hieu loi.")
    parser.add_argument(
        "path",
        nargs="?",
        default="translations.json",
        help="Duong dan toi translations.json",
    )
    parser.add_argument("--examples", type=int, default=5, help="So vi du in ra moi nhom loi")
    args = parser.parse_args()

    path = Path(args.path)
    translations = load_translations(path)
    categories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    counter: Counter[str] = Counter()
    for item in translations:
        labels = categorize(item)
        for label in labels:
            counter[label] += 1
            categories[label].append(item)

    total = len(translations)
    print(f"File: {path}")
    print(f"Tong dong: {total}")
    for label, count in counter.most_common():
        print(f"{label}: {count}")
        if label == "ok":
            continue
        for item in categories[label][: args.examples]:
            index = item.get("index", "?")
            zh = str(item.get("text_zh", ""))[:60]
            vi = str(item.get("text_vi", ""))
            print(f"  [{index}] ZH={zh} | VI={vi}")


if __name__ == "__main__":
    main()
