from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
import re

from .ffmpeg_utils import run_ffmpeg


@dataclass(frozen=True)
class TransformOptions:
    logo_path: Path | None = None
    logo_position: str = "content_top_right"
    logo_size: int = 80
    channel_text: str | None = None
    channel_text_position: str = "content_top_right"
    channel_text_font_file: Path | None = None
    channel_text_font_size: int = 24
    channel_text_font_color: str = "white@0.90"
    channel_text_box_color: str = "black@0.20"
    channel_text_box_border_width: int = 6
    channel_text_shadow_color: str = "black@0.35"
    channel_text_shadow_x: int = 1
    channel_text_shadow_y: int = 1
    bgm_path: Path | None = None
    subtitle_path: Path | None = None
    source_subtitle_blur: bool = False
    source_subtitle_blur_ratio: float = 0.12
    source_subtitle_blur_strength: int = 10
    source_subtitle_dim_color: str = "black@0.12"
    voiceover_audio_path: Path | None = None
    watermark_box: str | None = None
    watermark_mode: str = "delogo"
    watermark_cover_color: str = "black@1"
    pillarbox_color: str = "#1a1a2e"
    pillarbox_width_each_side: int = 60
    bgm_volume: float = 0.08
    no_transform: bool = False


def apply_standard_transform(input_video: Path, output_video: Path, options: TransformOptions) -> Path:
    """Apply watermark cleanup, pillarbox, logo overlay, BGM, subtitle burn, and mux dubbed audio."""
    output_video.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix="cn2vn-pipeline-transform-"))
    current = input_video
    try:
        if options.no_transform:
            command = ["-i", str(input_video)]
            if options.voiceover_audio_path:
                command += [
                    "-i",
                    str(options.voiceover_audio_path),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-shortest",
                ]
            else:
                command += ["-c", "copy"]
            # -map selects streams when dubbed audio is present; -shortest prevents trailing media.
            run_ffmpeg([*command, str(output_video)])
            return output_video

        if options.watermark_box:
            current = _apply_watermark_removal(current, temp_dir / "00_watermark.mp4", options)
        current = _apply_pillarbox(current, temp_dir / "01_pillarbox.mp4", options)
        if options.logo_path:
            current = _apply_logo(
                current,
                temp_dir / "02_logo.mp4",
                options.logo_path,
                options.logo_position,
                options.logo_size,
                options.pillarbox_width_each_side,
            )
        if options.channel_text:
            current = _apply_channel_text(current, temp_dir / "02_channel_text.mp4", options)
        if options.subtitle_path:
            if options.source_subtitle_blur:
                current = _apply_source_subtitle_blur(current, temp_dir / "02_subtitle_blur.mp4", options)
            current = _burn_subtitle(current, temp_dir / "03_subtitle.mp4", options.subtitle_path)
        _mux_audio_and_bgm(current, output_video, options)
        return output_video
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _apply_pillarbox(input_video: Path, output_video: Path, options: TransformOptions) -> Path:
    width = options.pillarbox_width_each_side
    # pad adds side bars, while -c:a copy preserves existing audio without re-encoding.
    run_ffmpeg([
        "-i",
        str(input_video),
        "-vf",
        f"pad=iw+{width * 2}:ih:{width}:0:color={options.pillarbox_color}",
        "-c:a",
        "copy",
        str(output_video),
    ])
    return output_video


def _logo_overlay_expr(position: str, margin: int = 16, pillarbox_width_each_side: int = 60) -> str:
    side = pillarbox_width_each_side
    margin = _env_int("CN2VN_CHANNEL_LOGO_MARGIN", margin)
    positions = {
        "top_right": f"W-w-{margin}:{margin}",
        "top_left": f"{margin}:{margin}",
        "bottom_right": f"W-w-{margin}:H-h-{margin}",
        "bottom_left": f"{margin}:H-h-{margin}",
        "content_top_right": f"W-{side}-w-{margin}:{margin}",
        "content_top_left": f"{side}+{margin}:{margin}",
        "content_bottom_right": f"W-{side}-w-{margin}:H-h-{margin}",
        "content_bottom_left": f"{side}+{margin}:H-h-{margin}",
    }
    if position not in positions:
        raise ValueError(f"unsupported_logo_position:{position}")
    return positions[position]


def _apply_logo(
    input_video: Path,
    output_video: Path,
    logo_path: Path,
    position: str = "top_right",
    size: int = 64,
    pillarbox_width_each_side: int = 60,
) -> Path:
    # scale normalizes logo size before overlaying it in the top-right corner.
    run_ffmpeg([
        "-i",
        str(input_video),
        "-i",
        str(logo_path),
        "-filter_complex",
        f"[1:v]scale={size}:{size}[logo];[0:v][logo]overlay={_logo_overlay_expr(position, pillarbox_width_each_side=pillarbox_width_each_side)}",
        "-c:a",
        "copy",
        str(output_video),
    ])
    return output_video


def _text_overlay_expr(position: str, margin: int = 16, pillarbox_width_each_side: int = 60) -> tuple[str, str]:
    side = pillarbox_width_each_side
    margin = _env_int("CN2VN_CHANNEL_TEXT_MARGIN", margin)
    positions = {
        "top_right": (f"W-text_w-{margin}", f"{margin}"),
        "top_left": (f"{margin}", f"{margin}"),
        "bottom_right": (f"W-text_w-{margin}", f"H-text_h-{margin}"),
        "bottom_left": (f"{margin}", f"H-text_h-{margin}"),
        "content_top_right": (f"W-{side}-text_w-{margin}", f"{margin}"),
        "content_top_left": (f"{side}+{margin}", f"{margin}"),
        "content_bottom_right": (f"W-{side}-text_w-{margin}", f"H-text_h-{margin}"),
        "content_bottom_left": (f"{side}+{margin}", f"H-text_h-{margin}"),
    }
    if position not in positions:
        raise ValueError(f"unsupported_channel_text_position:{position}")
    return positions[position]


def _escape_filter_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _escape_drawtext_path(path: Path) -> str:
    return _escape_filter_value(path.as_posix())


def _decode_text_escapes(text: str) -> str:
    if re.search(r"\\u[0-9a-fA-F]{4}", text):
        return text.encode("utf-8").decode("unicode_escape")
    return text


def _apply_channel_text(input_video: Path, output_video: Path, options: TransformOptions) -> Path:
    font_file = options.channel_text_font_file or Path("C:/Windows/Fonts/segoeuib.ttf")
    x, y = _text_overlay_expr(options.channel_text_position, pillarbox_width_each_side=options.pillarbox_width_each_side)
    text_file = output_video.with_suffix(".channel-text.txt")
    text_file.write_text(_decode_text_escapes(options.channel_text or ""), encoding="utf-8")
    font_arg = f":fontfile='{_escape_drawtext_path(font_file)}'" if font_file.exists() else ""
    filter_arg = (
        f"drawtext=textfile='{_escape_drawtext_path(text_file)}'{font_arg}:"
        f"x={x}:y={y}:fontsize={options.channel_text_font_size}:"
        f"fontcolor={options.channel_text_font_color}:"
        f"box=1:boxcolor={options.channel_text_box_color}:boxborderw={options.channel_text_box_border_width}:"
        f"shadowcolor={options.channel_text_shadow_color}:shadowx={options.channel_text_shadow_x}:shadowy={options.channel_text_shadow_y}"
    )
    run_ffmpeg([
        "-i",
        str(input_video),
        "-vf",
        filter_arg,
        "-c:a",
        "copy",
        str(output_video),
    ])
    return output_video


def _normalize_watermark_box(value: str) -> tuple[str, str, str, str]:
    """Return FFmpeg x/y/w/h values from an absolute or anchored box string.

    Supported formats:
    - x:y:w:h or x,y,w,h
    - top_right:w:h:margin_x:margin_y
    - top_left:w:h:margin_x:margin_y
    - bottom_right:w:h:margin_x:margin_y
    - bottom_left:w:h:margin_x:margin_y
    """
    clean = value.strip()
    if not clean:
        raise ValueError("watermark_box_empty")

    absolute_parts = [part for part in re.split(r"[:,\s]+", clean) if part]
    if len(absolute_parts) == 4 and all(part.isdigit() for part in absolute_parts):
        x, y, width, height = absolute_parts
        if int(width) <= 0 or int(height) <= 0:
            raise ValueError("watermark_box_size_must_be_positive")
        return x, y, width, height

    parts = [part.strip() for part in clean.replace(",", ":").split(":") if part.strip()]
    if len(parts) not in {3, 5}:
        raise ValueError("watermark_box_format")
    anchor = parts[0].lower()
    if anchor not in {"top_right", "top_left", "bottom_right", "bottom_left"}:
        raise ValueError(f"unsupported_watermark_anchor:{anchor}")
    width, height = parts[1], parts[2]
    margin_x = parts[3] if len(parts) == 5 else "16"
    margin_y = parts[4] if len(parts) == 5 else "16"
    if not all(part.isdigit() for part in [width, height, margin_x, margin_y]):
        raise ValueError("watermark_box_anchor_values_must_be_numeric")
    if int(width) <= 0 or int(height) <= 0:
        raise ValueError("watermark_box_size_must_be_positive")

    x = margin_x if anchor.endswith("left") else f"iw-{width}-{margin_x}"
    y = margin_y if anchor.startswith("top") else f"ih-{height}-{margin_y}"
    return x, y, width, height


def _apply_watermark_removal(input_video: Path, output_video: Path, options: TransformOptions) -> Path:
    x, y, width, height = _normalize_watermark_box(options.watermark_box or "")
    mode = options.watermark_mode.lower()
    if mode == "delogo":
        filter_arg = f"delogo=x={x}:y={y}:w={width}:h={height}:show=0"
        run_ffmpeg([
            "-i",
            str(input_video),
            "-vf",
            filter_arg,
            "-c:a",
            "copy",
            str(output_video),
        ])
    elif mode == "cover":
        filter_arg = f"drawbox=x={x}:y={y}:w={width}:h={height}:color={options.watermark_cover_color}:t=fill"
        run_ffmpeg([
            "-i",
            str(input_video),
            "-vf",
            filter_arg,
            "-c:a",
            "copy",
            str(output_video),
        ])
    elif mode == "blur":
        overlay_x = x.replace("iw", "W").replace("ih", "H")
        overlay_y = y.replace("iw", "W").replace("ih", "H")
        filter_arg = f"[0:v]crop={width}:{height}:{x}:{y},boxblur=8:2[wm];[0:v][wm]overlay={overlay_x}:{overlay_y}"
        run_ffmpeg([
            "-i",
            str(input_video),
            "-filter_complex",
            filter_arg,
            "-c:a",
            "copy",
            str(output_video),
        ])
    else:
        raise ValueError(f"unsupported_watermark_mode:{options.watermark_mode}")
    return output_video


def _apply_source_subtitle_blur(input_video: Path, output_video: Path, options: TransformOptions) -> Path:
    ratio = max(0.05, min(0.45, options.source_subtitle_blur_ratio))
    blur = max(1, min(40, options.source_subtitle_blur_strength))
    y_expr = f"ih*(1-{ratio:.4f})"
    h_expr = f"ih*{ratio:.4f}"
    filter_arg = (
        f"[0:v]crop=iw:{h_expr}:0:{y_expr},boxblur={blur}:2[subblur];"
        f"[0:v][subblur]overlay=0:H-h,"
        f"drawbox=x=0:y={y_expr}:w=iw:h={h_expr}:color={options.source_subtitle_dim_color}:t=fill"
    )
    run_ffmpeg([
        "-i",
        str(input_video),
        "-filter_complex",
        filter_arg,
        "-c:a",
        "copy",
        str(output_video),
    ])
    return output_video


def _escape_subtitle_path(path: Path) -> str:
    return path.as_posix().replace(":", "\\:").replace("'", "\\'")


def _burn_subtitle(input_video: Path, output_video: Path, subtitle_path: Path) -> Path:
    utf8_srt = output_video.with_suffix(".utf8.srt")
    utf8_srt.write_text(subtitle_path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
    # subtitles burns UTF-8 SRT text into frames; -c:a copy leaves the audio stream untouched.
    run_ffmpeg([
        "-i",
        str(input_video),
        "-vf",
        f"subtitles='{_escape_subtitle_path(utf8_srt)}':force_style='Fontsize=18'",
        "-c:a",
        "copy",
        str(output_video),
    ])
    return output_video


def _mux_audio_and_bgm(input_video: Path, output_video: Path, options: TransformOptions) -> None:
    command = ["-i", str(input_video)]
    if options.voiceover_audio_path and options.bgm_path:
        # -stream_loop -1 repeats BGM, volume lowers it, and amix combines dubbed voice with music.
        command += [
            "-i",
            str(options.voiceover_audio_path),
            "-stream_loop",
            "-1",
            "-i",
            str(options.bgm_path),
            "-filter_complex",
            f"[2:a]volume={options.bgm_volume}[bgm];[1:a][bgm]amix=inputs=2:duration=first[aout]",
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
        ]
    elif options.voiceover_audio_path:
        command += [
            "-i",
            str(options.voiceover_audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
        ]
    else:
        command += ["-c", "copy"]
    run_ffmpeg([*command, str(output_video)])
