from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
API_PYTHON = ROOT / "apps" / "api-python"
if str(API_PYTHON) not in sys.path:
    sys.path.insert(0, str(API_PYTHON))

from pipeline.asr import ASRSegment
from pipeline.translate import translate_segments

DEFAULT_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "translation_eval_set.json"
DEFAULT_OUTPUT_PATH = ROOT / "tests" / "fixtures" / "translation_comparison_result.json"
DEFAULT_MODELS = ["qwen2.5:7b", "qwen3:8b", "qwen3.6:35b-a3b", "gemma2:9b"]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        clean = line.strip()
        if not clean or clean.startswith("#") or "=" not in clean:
            continue
        name, value = clean.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def _installed_ollama_models(base_url: str) -> set[str]:
    try:
        with urlopen(f"{base_url.rstrip('/')}/api/tags", timeout=10) as response:
            payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    except Exception:
        return set()
    return {
        str(item.get("name") or item.get("model"))
        for item in payload.get("models", [])
        if item.get("name") or item.get("model")
    }


def _run_command(command: list[str], timeout: int = 10) -> str:
    if shutil.which(command[0]) is None:
        return "not_available"
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except Exception as exc:
        return f"{exc.__class__.__name__}: {exc}"
    output = (completed.stdout or completed.stderr).strip()
    return output or f"exit_code={completed.returncode}"


def hardware_summary() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "free_h": _run_command(["free", "-h"]),
        "nvidia_smi": _run_command(["nvidia-smi"]),
        "ollama_version": _run_command(["ollama", "--version"]),
    }


async def run_for_model(model: str, items: list[dict[str, str]], batch_size: int, repair_model: str | None) -> dict[str, Any]:
    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["OLLAMA_MODEL"] = model
    os.environ["OLLAMA_REPAIR_MODEL"] = repair_model or model
    segments = [
        ASRSegment(
            index=index,
            start=float(index),
            end=float(index) + 1.0,
            text_zh=item["text_zh"],
            confidence=1.0,
        )
        for index, item in enumerate(items)
    ]

    started = time.time()
    record: dict[str, Any] = {
        "model": model,
        "repair_model": os.environ["OLLAMA_REPAIR_MODEL"],
        "ok": False,
        "seconds": None,
        "error": None,
        "items": [],
    }
    try:
        translations = await translate_segments(segments, provider="ollama", batch_size=batch_size)
        by_index = {translation.index: translation.text_vi for translation in translations}
        record["ok"] = len(translations) == len(items)
        record["items"] = [
            {
                "text_zh": item["text_zh"],
                "reference_vi": item["reference_vi"],
                "category": item.get("category", "khác"),
                "model_output": by_index.get(index, "<MISSING>"),
            }
            for index, item in enumerate(items)
        ]
    except Exception as exc:
        record["error"] = f"{exc.__class__.__name__}: {exc}"
    record["seconds"] = round(time.time() - started, 2)
    return record


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="So sánh các model dịch Ollama của CN2VN trên bộ câu cố định.")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    parser.add_argument("--repair-model", default=None)
    parser.add_argument("--batch-size", type=int, default=int(os.getenv("CN2VN_TRANSLATE_BATCH_SIZE", "20")))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--include-missing", action="store_true")
    return parser.parse_args()


async def main() -> None:
    _load_dotenv(ROOT / ".env")
    args = parse_args()
    items = json.loads(args.fixture.read_text(encoding="utf-8"))
    if args.limit is not None:
        items = items[: max(1, args.limit)]
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    installed = _installed_ollama_models(base_url)

    results: dict[str, Any] = {"_meta": {"hardware": hardware_summary(), "batch_size": max(1, args.batch_size)}}
    for model in args.models:
        if installed and model not in installed and not args.include_missing:
            print(f"--- Bỏ qua {model}: model chưa được cài trong Ollama ---")
            results[model] = {
                "model": model,
                "ok": False,
                "seconds": 0,
                "error": "model_not_installed",
                "items": [],
            }
            continue
        print(f"--- Đang chạy {model} ---")
        results[model] = await run_for_model(model, items, max(1, args.batch_size), args.repair_model)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã lưu kết quả so sánh vào {args.output}")

    for index, item in enumerate(items):
        print(f"\n[{index}] ZH: {item['text_zh']}")
        print(f"    Bản chuẩn: {item['reference_vi']}")
        for model in args.models:
            model_items = results.get(model, {}).get("items", [])
            output = model_items[index]["model_output"] if index < len(model_items) else results.get(model, {}).get("error")
            print(f"    {model}: {output}")


if __name__ == "__main__":
    asyncio.run(main())
