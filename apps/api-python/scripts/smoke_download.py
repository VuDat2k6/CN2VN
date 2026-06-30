from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.download import VideoDownloadError, download_video
from pipeline.download import _normalize_url, _ydl_options


def _file_info(path: Path) -> dict:
    return {
        "path": str(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }


def _write_report(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _print_json(payload: dict) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    try:
        print(text)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(text.encode("utf-8", errors="replace"))
        sys.stdout.buffer.write(b"\n")


def run_smoke(url: str, output_dir: Path) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "smoke_download_report.json"
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        result = download_video(url, output_dir)
    except VideoDownloadError as exc:
        payload = {
            "ok": False,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "input_url": url,
            "output_dir": str(output_dir),
            "error": str(exc),
            "cookie_file": os.getenv("BILIBILI_COOKIE_FILE") or os.getenv("YTDLP_COOKIE_FILE"),
            "cookies_from_browser": os.getenv("BILIBILI_COOKIES_FROM_BROWSER") or os.getenv("YTDLP_COOKIES_FROM_BROWSER"),
        }
        _write_report(report_path, payload)
        _print_json(payload)
        return 1

    payload = {
        "ok": True,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "input_url": url,
        "output_dir": str(output_dir),
        "video": _file_info(result.video_path),
        "audio": _file_info(result.audio_path),
        "metadata_path": str(output_dir / "download_metadata.json"),
    }
    _write_report(report_path, payload)
    _print_json(payload)
    return 0


def run_metadata_probe(url: str, output_dir: Path) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "smoke_metadata_report.json"
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        import yt_dlp

        options = _ydl_options(output_dir)
        options["skip_download"] = True
        options["extract_flat"] = False
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(_normalize_url(url), download=False)
    except Exception as exc:
        payload = {
            "ok": False,
            "mode": "metadata_only",
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "input_url": url,
            "output_dir": str(output_dir),
            "error": str(exc)[:500],
            "cookie_file": os.getenv("BILIBILI_COOKIE_FILE") or os.getenv("YTDLP_COOKIE_FILE"),
            "cookies_from_browser": os.getenv("BILIBILI_COOKIES_FROM_BROWSER") or os.getenv("YTDLP_COOKIES_FROM_BROWSER"),
        }
        _write_report(report_path, payload)
        _print_json(payload)
        return 1

    entries = info.get("entries") if isinstance(info, dict) else None
    first = entries[0] if entries else info
    formats = []
    if isinstance(first, dict):
        for item in first.get("formats", [])[:20]:
            formats.append(
                {
                    "format_id": item.get("format_id"),
                    "ext": item.get("ext"),
                    "resolution": item.get("resolution"),
                    "vcodec": item.get("vcodec"),
                    "acodec": item.get("acodec"),
                    "filesize": item.get("filesize"),
                    "tbr": item.get("tbr"),
                }
            )
    payload = {
        "ok": True,
        "mode": "metadata_only",
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "input_url": url,
        "canonical_url": first.get("webpage_url") if isinstance(first, dict) else None,
        "title": info.get("title") if isinstance(info, dict) else None,
        "first_entry_title": first.get("title") if isinstance(first, dict) else None,
        "entry_count": len(entries) if entries else 1,
        "duration": first.get("duration") if isinstance(first, dict) else None,
        "cookie_file": os.getenv("BILIBILI_COOKIE_FILE") or os.getenv("YTDLP_COOKIE_FILE"),
        "cookies_from_browser": os.getenv("BILIBILI_COOKIES_FROM_BROWSER") or os.getenv("YTDLP_COOKIES_FROM_BROWSER"),
        "formats_sample": formats,
    }
    _write_report(report_path, payload)
    _print_json(payload)
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smoke test CN2VN source download and audio extraction.")
    parser.add_argument("url", help="A Bilibili URL, direct video URL, local path, or file:// URL.")
    parser.add_argument(
        "--output-dir",
        default="storage/manual-download-smoke",
        help="Directory for video.mp4, audio.wav, metadata, and the smoke report.",
    )
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Check extraction, cookies, title, duration, and formats without downloading media.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.metadata_only:
        raise SystemExit(run_metadata_probe(args.url, Path(args.output_dir)))
    raise SystemExit(run_smoke(args.url, Path(args.output_dir)))


if __name__ == "__main__":
    main()
