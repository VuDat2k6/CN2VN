from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
from urllib.parse import parse_qs, unquote, urlencode, urlparse, urlunparse

from .ffmpeg_utils import run_ffmpeg


@dataclass(frozen=True)
class DownloadResult:
    video_path: Path
    audio_path: Path


class VideoDownloadError(RuntimeError):
    """Raised when a source video cannot be downloaded into the local pipeline."""


VIDEO_SUFFIXES = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".flv", ".avi"}
TRACKING_QUERY_KEYS = {"spm_id_from", "vd_source", "from", "share_source", "share_medium", "bbid"}


def _cookie_paths(output_dir: Path) -> list[Path]:
    env_paths = [
        os.getenv("BILIBILI_COOKIE_FILE"),
        os.getenv("YTDLP_COOKIE_FILE"),
    ]
    candidates = [Path(value).expanduser() for value in env_paths if value]
    candidates.extend(
        [
            Path("cookies.txt"),
            output_dir.parent.parent / "cookies.txt",
            Path(__file__).resolve().parents[2] / "cookies.txt",
        ]
    )
    return candidates


def _cookies_from_browser() -> tuple[str, ...] | None:
    value = os.getenv("BILIBILI_COOKIES_FROM_BROWSER") or os.getenv("YTDLP_COOKIES_FROM_BROWSER")
    if not value:
        return None
    parts = [part.strip() for part in value.split(":") if part.strip()]
    return tuple(parts) if parts else None


def _ffmpeg_location() -> str | None:
    ffmpeg = shutil.which("ffmpeg")
    return str(Path(ffmpeg).parent) if ffmpeg else None


def _normalize_url(url: str) -> str:
    """Normalize common platform URLs before passing them to yt-dlp."""
    value = url.strip().strip('"')
    if not value:
        return value

    parsed = urlparse(value)
    host = parsed.netloc.lower()

    if "douyin.com" in host:
        query = parse_qs(parsed.query)
        modal_id = query.get("modal_id", [None])[0]
        if modal_id and modal_id.isdigit():
            return f"https://www.douyin.com/video/{modal_id}"

    if host in {"bilibili.com", "m.bilibili.com"} or host.endswith(".bilibili.com"):
        query = parse_qs(parsed.query)
        clean_query = {
            key: values
            for key, values in query.items()
            if key not in TRACKING_QUERY_KEYS
        }
        return urlunparse(
            (
                parsed.scheme or "https",
                "www.bilibili.com" if host in {"bilibili.com", "m.bilibili.com"} else parsed.netloc,
                parsed.path.rstrip("/") or parsed.path,
                "",
                urlencode(clean_query, doseq=True),
                "",
            )
        )

    return value


def _local_video_candidate(value: str) -> Path | None:
    """Return a local video path when input is a path/file URL instead of a web URL."""
    raw = value.strip().strip('"')
    if not raw:
        return None

    path = Path(raw).expanduser()
    if path.exists() and path.is_file():
        return path

    parsed = urlparse(raw)
    if parsed.scheme != "file":
        return None
    file_path = unquote(parsed.path)
    if os.name == "nt" and file_path.startswith("/") and len(file_path) > 3 and file_path[2] == ":":
        file_path = file_path[1:]
    path = Path(file_path).expanduser()
    return path if path.exists() and path.is_file() else None


def _ydl_options(output_dir: Path) -> dict:
    options = {
        "outtmpl": str(output_dir / "source.%(extractor_key)s_%(id)s.%(ext)s"),
        "format": os.getenv("YTDLP_FORMAT", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b"),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "overwrites": True,
        "continuedl": True,
        "retries": int(os.getenv("YTDLP_RETRIES", "5")),
        "fragment_retries": int(os.getenv("YTDLP_FRAGMENT_RETRIES", "5")),
        "socket_timeout": int(os.getenv("YTDLP_SOCKET_TIMEOUT", "30")),
        "quiet": True,
        "no_warnings": True,
        "windowsfilenames": True,
        "http_headers": {
            "User-Agent": os.getenv(
                "YTDLP_USER_AGENT",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            ),
            "Referer": os.getenv("YTDLP_REFERER", "https://www.bilibili.com/"),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    }
    ffmpeg_location = _ffmpeg_location()
    if ffmpeg_location:
        options["ffmpeg_location"] = ffmpeg_location
    cookies_from_browser = _cookies_from_browser()
    if cookies_from_browser:
        options["cookiesfrombrowser"] = cookies_from_browser
    else:
        for cookie_path in _cookie_paths(output_dir):
            if cookie_path.exists():
                options["cookiefile"] = str(cookie_path.resolve())
                break
    return options


def _downloaded_video(output_dir: Path) -> Path:
    candidates = [
        path
        for path in output_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in VIDEO_SUFFIXES
        and path.name not in {"audio.wav", "final.mp4", "video.mp4"}
        and not path.name.endswith((".part", ".ytdl", ".temp"))
    ]
    if not candidates:
        video = output_dir / "video.mp4"
        if video.exists():
            return video
        raise VideoDownloadError("download_finished_but_no_video_file_found")
    return max(candidates, key=lambda path: path.stat().st_size)


def _normalize_video(downloaded: Path, video_path: Path) -> None:
    if downloaded.resolve() == video_path.resolve():
        return
    if video_path.exists():
        video_path.unlink()
    if downloaded.suffix.lower() == ".mp4":
        downloaded.replace(video_path)
        return
    run_ffmpeg(["-i", str(downloaded), "-c", "copy", str(video_path)])


def _write_download_metadata(info: dict, output_dir: Path, input_url: str, canonical_url: str) -> None:
    metadata = {
        "input_url": input_url,
        "canonical_url": canonical_url,
        "platform": info.get("extractor_key") or info.get("extractor"),
        "video_id": info.get("id"),
        "title": info.get("title"),
        "uploader": info.get("uploader"),
        "duration": info.get("duration"),
        "webpage_url": info.get("webpage_url"),
    }
    (output_dir / "download_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _friendly_download_error(error: Exception) -> VideoDownloadError:
    message = str(error).strip()
    lower = message.lower()
    if any(token in lower for token in ["login", "sign in", "cookie", "cookies", "403", "forbidden", "412", "precondition failed", "登录", "登入"]):
        return VideoDownloadError(
            "bilibili_download_requires_cookies: export Bilibili cookies to cookies.txt "
            "or set BILIBILI_COOKIE_FILE / BILIBILI_COOKIES_FROM_BROWSER"
        )
    if any(token in lower for token in ["geo", "region", "country", "not available in your location"]):
        return VideoDownloadError("download_region_restricted: this source is not available from the current network")
    if "ffmpeg" in lower:
        return VideoDownloadError("ffmpeg_unavailable_for_bilibili_merge")
    return VideoDownloadError(f"download_failed: {message[:500]}")


def download_video(url: str, output_dir: Path) -> DownloadResult:
    """Download source video with yt-dlp and extract 16kHz mono WAV audio."""
    output_dir.mkdir(parents=True, exist_ok=True)
    video_path = output_dir / "video.mp4"
    audio_path = output_dir / "audio.wav"

    local_video = _local_video_candidate(url)
    if local_video is not None:
        _normalize_video(local_video, video_path)
        run_ffmpeg(["-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(audio_path)])
        return DownloadResult(video_path=video_path, audio_path=audio_path)

    import yt_dlp

    canonical_url = _normalize_url(url)
    try:
        with yt_dlp.YoutubeDL(_ydl_options(output_dir)) as ydl:
            info = ydl.extract_info(canonical_url, download=True)
        if isinstance(info, dict):
            _write_download_metadata(info, output_dir, url, canonical_url)
        downloaded = _downloaded_video(output_dir)
        _normalize_video(downloaded, video_path)
    except VideoDownloadError:
        raise
    except Exception as exc:
        raise _friendly_download_error(exc) from exc

    # -vn strips video, -ac 1 makes mono, -ar 16000 matches Whisper-friendly ASR.
    run_ffmpeg(["-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(audio_path)])
    return DownloadResult(video_path=video_path, audio_path=audio_path)
