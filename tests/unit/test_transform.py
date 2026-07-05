from pathlib import PureWindowsPath

import pytest

from pipeline import transform
from pipeline.transform import (
    TransformOptions,
    _apply_logo,
    _apply_channel_text,
    _apply_source_subtitle_blur,
    _decode_text_escapes,
    _apply_watermark_removal,
    _escape_subtitle_path,
    _logo_overlay_expr,
    _normalize_watermark_box,
    _text_overlay_expr,
)


def test_escape_subtitle_path_escapes_windows_drive_colon() -> None:
    path = PureWindowsPath("C:/Users/ACER/AppData/Local/Temp/subtitle.srt")

    escaped = _escape_subtitle_path(path)

    assert escaped.startswith("C\\:/")
    assert "C:/" not in escaped


def test_normalize_watermark_box_accepts_absolute_values() -> None:
    assert _normalize_watermark_box("10:20:180:64") == ("10", "20", "180", "64")
    assert _normalize_watermark_box("10,20,180,64") == ("10", "20", "180", "64")


def test_normalize_watermark_box_accepts_top_right_anchor() -> None:
    assert _normalize_watermark_box("top_right:180:64:16:12") == ("iw-180-16", "12", "180", "64")


def test_apply_watermark_removal_uses_full_video_delogo(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_watermark_removal(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        TransformOptions(watermark_box="top_right:180:64:16:12"),
    )

    assert calls
    assert "delogo=x=iw-180-16:y=12:w=180:h=64:show=0" in calls[0]


def test_apply_watermark_removal_can_cover_region(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_watermark_removal(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        TransformOptions(watermark_box="10:20:180:64", watermark_mode="cover", watermark_cover_color="black@0.85"),
    )

    assert "drawbox=x=10:y=20:w=180:h=64:color=black@0.85:t=fill" in calls[0]


def test_apply_watermark_removal_can_blur_region(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_watermark_removal(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        TransformOptions(watermark_box="top_right:260:56:0:8", watermark_mode="blur"),
    )

    assert "-filter_complex" in calls[0]
    assert "[0:v]crop=260:56:iw-260-0:8,boxblur=8:2[wm];[0:v][wm]overlay=W-260-0:8" in calls[0]


def test_apply_source_subtitle_blur_blurs_and_dims_bottom_band(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_source_subtitle_blur(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        TransformOptions(
            source_subtitle_blur=True,
            source_subtitle_blur_ratio=0.2,
            source_subtitle_blur_strength=18,
            source_subtitle_dim_color="black@0.18",
        ),
    )

    assert "-filter_complex" in calls[0]
    filter_arg = calls[0][calls[0].index("-filter_complex") + 1]
    assert "crop=iw:ih*0.2000:0:ih*(1-0.2000),boxblur=18:2[subblur]" in filter_arg
    assert "[0:v][subblur]overlay=0:H-h" in filter_arg
    assert "drawbox=x=0:y=ih*(1-0.2000):w=iw:h=ih*0.2000:color=black@0.18:t=fill" in filter_arg


def test_apply_logo_uses_configured_size_and_position(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.delenv("CN2VN_CHANNEL_LOGO_MARGIN", raising=False)
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_logo(tmp_path / "input.mp4", tmp_path / "output.mp4", tmp_path / "logo.png", "bottom_right", 72)

    assert "[1:v]scale=72:72[logo];[0:v][logo]overlay=W-w-16:H-h-16" in calls[0]


def test_apply_logo_can_target_content_top_right_after_pillarbox(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.delenv("CN2VN_CHANNEL_LOGO_MARGIN", raising=False)
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_logo(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        tmp_path / "logo.png",
        "content_top_right",
        72,
        pillarbox_width_each_side=60,
    )

    assert "[1:v]scale=72:72[logo];[0:v][logo]overlay=W-60-w-16:16" in calls[0]


def test_overlay_margins_can_be_configured_with_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CN2VN_CHANNEL_LOGO_MARGIN", "20")
    monkeypatch.setenv("CN2VN_CHANNEL_TEXT_MARGIN", "24")

    assert _logo_overlay_expr("content_top_right", pillarbox_width_each_side=60) == "W-60-w-20:20"
    assert _text_overlay_expr("content_top_right", pillarbox_width_each_side=60) == ("W-60-text_w-24", "24")


def test_apply_channel_text_draws_name_on_content_top_right(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.delenv("CN2VN_CHANNEL_TEXT_MARGIN", raising=False)
    monkeypatch.setattr(transform, "run_ffmpeg", lambda args: calls.append(args))

    _apply_channel_text(
        tmp_path / "input.mp4",
        tmp_path / "output.mp4",
        TransformOptions(
            channel_text="Góc Tiệm Hoa",
            channel_text_position="content_top_right",
            channel_text_font_file=tmp_path / "font.ttf",
            channel_text_font_size=22,
            channel_text_font_color="white@0.90",
            channel_text_box_color="black@0.20",
            channel_text_box_border_width=6,
        ),
    )

    assert "-vf" in calls[0]
    filter_arg = calls[0][calls[0].index("-vf") + 1]
    assert "drawtext=textfile=" in filter_arg
    assert (tmp_path / "output.channel-text.txt").read_text(encoding="utf-8") == "Góc Tiệm Hoa"
    assert "x=W-60-text_w-16:y=16" in filter_arg
    assert "fontsize=22" in filter_arg
    assert "fontcolor=white@0.90" in filter_arg
    assert "boxcolor=black@0.20" in filter_arg
    assert "boxborderw=6" in filter_arg
    assert "shadowcolor=black@0.35:shadowx=1:shadowy=1" in filter_arg


def test_decode_text_escapes_supports_windows_safe_channel_name() -> None:
    assert _decode_text_escapes(r"G\u00f3c Ti\u1ec7m Hoa") == "Góc Tiệm Hoa"
