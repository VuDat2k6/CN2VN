from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.asr import ASRSegment
from pipeline.asr import transcribe, validate_asr_confidence
from pipeline.background import prepare_background_audio
from pipeline.download import download_video
from pipeline.subtitles import write_srt
from pipeline.sync import build_audio_canvas, mix_voiceover, sync_tts_segments
from pipeline.transform import TransformOptions, apply_standard_transform
from pipeline.translate import TranslationSegment, translate_segments
from pipeline.tts import synthesize_segments

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_segments(path: Path) -> list[ASRSegment]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [ASRSegment(**item) for item in payload]


def _load_translations(path: Path, segments: list[ASRSegment]) -> list[TranslationSegment]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    source = {segment.index: segment for segment in segments}
    translations: list[TranslationSegment] = []
    for item in payload:
        index = int(item.get("index", item.get("id", -1)))
        segment = source.get(index)
        if segment is None:
            continue
        text_vi = str(item.get("text_vi") or item.get("vi") or item.get("translation") or "").strip()
        if text_vi:
            translations.append(TranslationSegment(index=index, text_zh=segment.text_zh, text_vi=text_vi))
    if len(translations) != len(segments):
        raise ValueError(f"translated transcript mismatch: expected {len(segments)}, got {len(translations)}")
    return sorted(translations, key=lambda item: item.index)


def _segment_json(segment: ASRSegment) -> dict:
    data = asdict(segment)
    data["duration"] = round(segment.end - segment.start, 3)
    return data


async def run_pipeline(args: argparse.Namespace) -> Path:
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = output_dir / "processing"
    work_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []

    source = args.file or args.url
    video_path = work_dir / "video.mp4"
    audio_path = work_dir / "audio.wav"
    if args.resume and video_path.exists() and audio_path.exists():
        from pipeline.download import DownloadResult

        download = DownloadResult(video_path=video_path, audio_path=audio_path)
    else:
        download = download_video(str(source), work_dir)

    transcript_original_path = output_dir / "transcript_original.json"
    if args.resume and transcript_original_path.exists():
        segments = _load_segments(transcript_original_path)
    else:
        segments = transcribe(download.audio_path, args.model)
        _write_json(transcript_original_path, [_segment_json(segment) for segment in segments])

    for warning in validate_asr_confidence(segments):
        print(f"WARNING: {warning}")
        warnings.append(warning)

    transcript_vi_json = output_dir / "transcript_vi.json"
    if args.resume and transcript_vi_json.exists():
        translations = _load_translations(transcript_vi_json, segments)
    else:
        translations = await translate_segments(
            segments,
            provider=args.llm,
            batch_size=args.translate_batch_size,
        )
        _write_json(transcript_vi_json, [asdict(item) for item in translations])

    transcript_path = output_dir / "transcript_vi.txt"
    transcript_path.write_text("\n".join(item.text_vi for item in translations), encoding="utf-8")
    srt_path = write_srt(segments, translations, output_dir / "subtitles.vi.srt")

    tts_segments = await synthesize_segments(translations, work_dir / "tts_raw", voice=args.voice)
    synced_plans = sync_tts_segments(tts_segments, segments, work_dir / "tts_synced")
    dubbed_canvas = build_audio_canvas(synced_plans, segments, work_dir / "dubbed_canvas.wav")
    background = prepare_background_audio(
        download.audio_path,
        work_dir / "background",
        mode=args.bg_mode,
        duck_volume=args.original_volume,
    )
    if background.warning:
        print(f"WARNING: {background.warning}")
        warnings.append(background.warning)
    mixed_voiceover = mix_voiceover(
        background.background_path,
        dubbed_canvas,
        work_dir / "mixed_voiceover.wav",
        original_volume=1.0,
        dubbed_volume=1.0,
    )

    final_path = output_dir / "final.mp4"
    apply_standard_transform(
        download.video_path,
        final_path,
        TransformOptions(
            logo_path=args.logo_path if args.logo_path and args.logo_path.exists() else None,
            logo_position=args.logo_position,
            logo_size=args.logo_size,
            channel_text=args.channel_text,
            channel_text_position=args.channel_text_position,
            channel_text_font_file=args.channel_text_font_file,
            channel_text_font_size=args.channel_text_font_size,
            channel_text_font_color=args.channel_text_font_color,
            channel_text_box_color=args.channel_text_box_color,
            channel_text_box_border_width=args.channel_text_box_border_width,
            channel_text_shadow_color=args.channel_text_shadow_color,
            channel_text_shadow_x=args.channel_text_shadow_x,
            channel_text_shadow_y=args.channel_text_shadow_y,
            bgm_path=args.bgm_path if args.bgm_path and args.bgm_path.exists() else None,
            subtitle_path=srt_path,
            voiceover_audio_path=mixed_voiceover,
            watermark_box=args.watermark_box if args.remove_source_watermark else None,
            watermark_mode=args.watermark_mode,
            watermark_cover_color=args.watermark_cover_color,
            no_transform=args.no_transform,
        ),
    )
    _write_json(
        output_dir / "pipeline_manifest.json",
        {
            "source": str(source),
            "final_path": str(final_path),
            "video_path": str(download.video_path),
            "audio_path": str(download.audio_path),
            "transcript_original": str(transcript_original_path),
            "transcript_vi": str(transcript_vi_json),
            "subtitles": str(srt_path),
            "voiceover_audio": str(mixed_voiceover),
            "background_mode": background.mode,
            "background_path": str(background.background_path),
            "warnings": warnings,
        },
    )
    return final_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CN2VN dubbing pipeline")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--file", type=Path)
    parser.add_argument("--mode", choices=["dubbing", "original"], default="dubbing")
    parser.add_argument("--voice", default="vi-VN-HoaiMyNeural")
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default="large-v2")
    parser.add_argument("--llm", default="ollama")
    parser.add_argument(
        "--translate-batch-size",
        type=int,
        default=None,
        help="Number of segments per translation batch; defaults to CN2VN_TRANSLATE_BATCH_SIZE.",
    )
    parser.add_argument("--bg-mode", choices=["duck", "demucs", "none"], default="duck")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--logo-path", type=Path, default=PROJECT_ROOT / "assets" / "logo.png")
    parser.add_argument("--logo-position", default=os.getenv("CN2VN_CHANNEL_LOGO_POSITION", "top_right"))
    parser.add_argument("--logo-size", type=int, default=int(os.getenv("CN2VN_CHANNEL_LOGO_SIZE", "64")))
    parser.add_argument("--channel-text", default=os.getenv("CN2VN_CHANNEL_TEXT", "G\\u00f3c Ti\\u1ec7m Hoa"))
    parser.add_argument("--channel-text-position", default=os.getenv("CN2VN_CHANNEL_TEXT_POSITION", "content_top_right"))
    parser.add_argument("--channel-text-font-file", type=Path, default=Path(os.getenv("CN2VN_CHANNEL_TEXT_FONT_FILE", "C:/Windows/Fonts/segoeuib.ttf")))
    parser.add_argument("--channel-text-font-size", type=int, default=int(os.getenv("CN2VN_CHANNEL_TEXT_FONT_SIZE", "22")))
    parser.add_argument("--channel-text-font-color", default=os.getenv("CN2VN_CHANNEL_TEXT_FONT_COLOR", "white@0.90"))
    parser.add_argument("--channel-text-box-color", default=os.getenv("CN2VN_CHANNEL_TEXT_BOX_COLOR", "black@0.20"))
    parser.add_argument("--channel-text-box-border-width", type=int, default=int(os.getenv("CN2VN_CHANNEL_TEXT_BOX_BORDER_WIDTH", "6")))
    parser.add_argument("--channel-text-shadow-color", default=os.getenv("CN2VN_CHANNEL_TEXT_SHADOW_COLOR", "black@0.35"))
    parser.add_argument("--channel-text-shadow-x", type=int, default=int(os.getenv("CN2VN_CHANNEL_TEXT_SHADOW_X", "1")))
    parser.add_argument("--channel-text-shadow-y", type=int, default=int(os.getenv("CN2VN_CHANNEL_TEXT_SHADOW_Y", "1")))
    parser.add_argument("--bgm-path", type=Path, default=PROJECT_ROOT / "assets" / "bgm_free.mp3")
    parser.add_argument("--original-volume", type=float, default=0.15)
    parser.add_argument("--remove-source-watermark", action="store_true", default=os.getenv("CN2VN_REMOVE_SOURCE_WATERMARK", "").lower() in {"1", "true", "yes", "on"})
    parser.add_argument("--watermark-box", default=os.getenv("CN2VN_WATERMARK_BOX", ""))
    parser.add_argument("--watermark-mode", choices=["blur", "delogo", "cover"], default=os.getenv("CN2VN_WATERMARK_MODE", "blur"))
    parser.add_argument("--watermark-cover-color", default=os.getenv("CN2VN_WATERMARK_COVER_COLOR", "black@1"))
    parser.add_argument("--no-transform", action="store_true")
    return parser.parse_args()


def main() -> None:
    final_path = asyncio.run(run_pipeline(parse_args()))
    print(final_path)


if __name__ == "__main__":
    main()
