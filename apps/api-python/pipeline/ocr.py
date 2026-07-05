from __future__ import annotations

import os
import re
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .asr import ASRSegment
from .ffmpeg_utils import run_ffmpeg


class OCRUnavailableError(RuntimeError):
    """Raised when the configured OCR provider is not installed or configured."""


@dataclass(frozen=True)
class OCRSettings:
    provider: str
    sample_fps: float
    crop_bottom_ratio: float
    min_confidence: float


@dataclass(frozen=True)
class OCRFrameResult:
    time: float
    text: str
    confidence: float


def ocr_settings() -> OCRSettings:
    return OCRSettings(
        provider=os.getenv("CN2VN_OCR_PROVIDER", "rapidocr").strip().lower(),
        sample_fps=float(os.getenv("CN2VN_OCR_SAMPLE_FPS", "1.0")),
        crop_bottom_ratio=float(os.getenv("CN2VN_OCR_CROP_BOTTOM_RATIO", "0.42")),
        min_confidence=float(os.getenv("CN2VN_OCR_MIN_CONFIDENCE", "0.55")),
    )


def _contains_cjk(text: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", text))


def _normalize_ocr_text(text: str) -> str:
    text = re.sub(r"\s+", "", text.strip())
    text = re.sub(r"[^\u3400-\u9fffA-Za-z0-9，。！？、：；“”《》…—-]", "", text)
    return text


def _load_rapidocr() -> Any:
    try:
        from rapidocr_onnxruntime import RapidOCR
    except Exception as exc:
        raise OCRUnavailableError("rapidocr_onnxruntime_not_installed") from exc
    return RapidOCR()


def _load_paddleocr() -> Any:
    try:
        from paddleocr import PaddleOCR
    except Exception as exc:
        raise OCRUnavailableError("paddleocr_not_installed") from exc
    return PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)


def _read_with_rapidocr(reader: Any, image_path: Path) -> tuple[str, float]:
    result, _ = reader(str(image_path))
    lines: list[str] = []
    scores: list[float] = []
    for item in result or []:
        if len(item) < 3:
            continue
        text = _normalize_ocr_text(str(item[1]))
        score = float(item[2] or 0.0)
        if text and _contains_cjk(text):
            lines.append(text)
            scores.append(score)
    return "".join(lines), (sum(scores) / len(scores) if scores else 0.0)


def _read_with_paddleocr(reader: Any, image_path: Path) -> tuple[str, float]:
    raw = reader.ocr(str(image_path), cls=True)
    lines: list[str] = []
    scores: list[float] = []
    for page in raw or []:
        for item in page or []:
            if len(item) < 2 or len(item[1]) < 2:
                continue
            text = _normalize_ocr_text(str(item[1][0]))
            score = float(item[1][1] or 0.0)
            if text and _contains_cjk(text):
                lines.append(text)
                scores.append(score)
    return "".join(lines), (sum(scores) / len(scores) if scores else 0.0)


def _extract_subtitle_frames(video_path: Path, frame_dir: Path, settings: OCRSettings) -> list[Path]:
    frame_dir.mkdir(parents=True, exist_ok=True)
    existing_frames = sorted(frame_dir.glob("frame_*.png"))
    if existing_frames and os.getenv("CN2VN_OCR_REUSE_FRAMES", "true").lower() in {"1", "true", "yes", "on"}:
        print(f"OCR: dùng lại {len(existing_frames)} frame đã trích xuất trong {frame_dir}")
        return existing_frames
    ratio = max(0.1, min(1.0, settings.crop_bottom_ratio))
    run_ffmpeg([
        "-i",
        str(video_path),
        "-vf",
        f"fps={settings.sample_fps},crop=iw:ih*{ratio}:0:ih*(1-{ratio})",
        str(frame_dir / "frame_%06d.png"),
    ])
    return sorted(frame_dir.glob("frame_*.png"))


def _frame_time(index: int, settings: OCRSettings) -> float:
    return max(0.0, index / max(settings.sample_fps, 0.001))


def _merge_frame_results(results: list[OCRFrameResult], settings: OCRSettings) -> list[ASRSegment]:
    segments: list[ASRSegment] = []
    active_text = ""
    active_start = 0.0
    active_scores: list[float] = []
    frame_duration = 1.0 / max(settings.sample_fps, 0.001)

    def flush(end_time: float) -> None:
        nonlocal active_text, active_start, active_scores
        if not active_text:
            return
        confidence = sum(active_scores) / len(active_scores) if active_scores else 0.0
        if confidence >= settings.min_confidence:
            segments.append(ASRSegment(len(segments), active_start, max(end_time, active_start + frame_duration), active_text, confidence))
        active_text = ""
        active_scores = []

    for result in results:
        if result.confidence < settings.min_confidence or not result.text:
            flush(result.time)
            continue
        if not active_text:
            active_text = result.text
            active_start = result.time
            active_scores = [result.confidence]
            continue
        if result.text == active_text:
            active_scores.append(result.confidence)
            continue
        flush(result.time)
        active_text = result.text
        active_start = result.time
        active_scores = [result.confidence]
    last_end = (results[-1].time + frame_duration) if results else 0.0
    flush(last_end)
    return segments


def extract_ocr_segments(video_path: Path, output_dir: Path | None = None, settings: OCRSettings | None = None) -> list[ASRSegment]:
    """Extract Chinese hard subtitles from sampled video frames using an optional OCR engine."""
    resolved = settings or ocr_settings()
    if resolved.sample_fps <= 0:
        raise ValueError("ocr_sample_fps_must_be_positive")

    provider = resolved.provider
    if provider == "rapidocr":
        reader = _load_rapidocr()
        read_frame = lambda path: _read_with_rapidocr(reader, path)
    elif provider == "paddleocr":
        reader = _load_paddleocr()
        read_frame = lambda path: _read_with_paddleocr(reader, path)
    else:
        raise OCRUnavailableError(f"unsupported_ocr_provider:{provider}")

    temp_root = Path(tempfile.mkdtemp(prefix="cn2vn-ocr-")) if output_dir is None else output_dir
    frame_dir = temp_root / "frames"
    frame_results_path = temp_root / "ocr_frame_results.json"
    segments_path = temp_root / "ocr_segments.json"
    try:
        if output_dir is not None and segments_path.exists() and segments_path.stat().st_size > 0:
            cached_segments = json.loads(segments_path.read_text(encoding="utf-8"))
            print(f"OCR: dùng cache {len(cached_segments)} segment từ {segments_path}")
            return [ASRSegment(**segment) for segment in cached_segments]
        frames = _extract_subtitle_frames(video_path, frame_dir, resolved)
        results: list[OCRFrameResult] = []
        for index, frame in enumerate(frames, start=1):
            text, confidence = read_frame(frame)
            results.append(OCRFrameResult(time=_frame_time(index - 1, resolved), text=text, confidence=confidence))
            if output_dir is not None and (index == 1 or index == len(frames) or index % 25 == 0):
                progress = {
                    "frames_done": index,
                    "frames_total": len(frames),
                    "latest_frame": frame.name,
                }
                (temp_root / "ocr_progress.json").write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"OCR: đã đọc {index}/{len(frames)} frame")
        if output_dir is not None:
            frame_results_path.write_text(
                json.dumps([result.__dict__ for result in results], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        segments = _merge_frame_results(results, resolved)
        if output_dir is not None:
            segments_path.write_text(
                json.dumps([segment.__dict__ for segment in segments], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        print(f"OCR: hoàn tất {len(frames)} frame, tạo {len(segments)} segment")
        return segments
    finally:
        if output_dir is None:
            shutil.rmtree(temp_root, ignore_errors=True)
