from pathlib import Path

from pipeline.download import _downloaded_video, _friendly_download_error, _local_video_candidate, _normalize_url, _ydl_options


def test_ydl_options_uses_cookie_file_from_env(tmp_path, monkeypatch) -> None:
    cookie_file = tmp_path / "bilibili-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("BILIBILI_COOKIE_FILE", str(cookie_file))
    monkeypatch.delenv("BILIBILI_COOKIES_FROM_BROWSER", raising=False)
    monkeypatch.delenv("YTDLP_COOKIES_FROM_BROWSER", raising=False)

    options = _ydl_options(tmp_path)

    assert options["cookiefile"] == str(cookie_file.resolve())


def test_ydl_options_prefers_browser_cookies(tmp_path, monkeypatch) -> None:
    cookie_file = tmp_path / "bilibili-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setenv("BILIBILI_COOKIE_FILE", str(cookie_file))
    monkeypatch.setenv("BILIBILI_COOKIES_FROM_BROWSER", "chrome")

    options = _ydl_options(tmp_path)

    assert options["cookiesfrombrowser"] == ("chrome",)
    assert "cookiefile" not in options


def test_downloaded_video_finds_largest_media_file(tmp_path) -> None:
    small = tmp_path / "source.f1.mp4"
    large = tmp_path / "source.f2.webm"
    small.write_bytes(b"small")
    large.write_bytes(b"large-video")

    assert _downloaded_video(tmp_path) == large


def test_normalize_url_rewrites_douyin_modal() -> None:
    assert (
        _normalize_url(" https://www.douyin.com/jingxuan?modal_id=7623494985249262886&foo=bar ")
        == "https://www.douyin.com/video/7623494985249262886"
    )


def test_normalize_url_cleans_bilibili_tracking_params() -> None:
    url = "https://m.bilibili.com/video/BV1234567/?spm_id_from=333.337.search-card.all.click&vd_source=x&p=2&t=34"

    assert _normalize_url(url) == "https://www.bilibili.com/video/BV1234567?p=2&t=34"


def test_bilibili_412_maps_to_cookie_error() -> None:
    error = _friendly_download_error(Exception("HTTP Error 412: Precondition Failed"))

    assert str(error).startswith("bilibili_download_requires_cookies")


def test_local_video_candidate_accepts_path(tmp_path) -> None:
    video = tmp_path / "input.mp4"
    video.write_bytes(b"video")

    assert _local_video_candidate(str(video)) == video


def test_local_video_candidate_accepts_file_url(tmp_path) -> None:
    video = tmp_path / "input.mp4"
    video.write_bytes(b"video")

    assert _local_video_candidate(video.as_uri()) == video
