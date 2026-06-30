import pytest

from agents.publishing_agent import publish_youtube, upload_to_youtube
from publishing.youtube_auth import DryRunYouTubeClient, get_youtube_credentials


def test_upload_must_start_private() -> None:
    with pytest.raises(ValueError):
        upload_to_youtube("out-1", {}, privacy="public")


def test_publish_requires_confirm_reviewed() -> None:
    with pytest.raises(ValueError):
        publish_youtube("yt_1", confirm_reviewed=False)


def test_dry_run_upload_uses_private_studio_url() -> None:
    result = upload_to_youtube("out-1", {"title": "demo"}, youtube_client=DryRunYouTubeClient())
    assert result.privacy_status == "private"
    assert result.platform_url.startswith("https://studio.youtube.com/video/")


def test_credentials_read_from_env_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "client")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("YOUTUBE_REFRESH_TOKEN", "refresh")
    credentials = get_youtube_credentials()
    assert credentials.refresh_token == "refresh"
