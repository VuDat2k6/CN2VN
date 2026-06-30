from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> bool:
        return False


@dataclass(frozen=True)
class YouTubeCredentials:
    client_id: str
    client_secret: str
    refresh_token: str
    access_token: str | None = None


def get_youtube_credentials() -> YouTubeCredentials:
    """Read OAuth values from .env/environment only; tokens are never stored in DB."""
    load_dotenv()
    required = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    values = {key: os.getenv(key, "") for key in required}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise RuntimeError(f"Missing YouTube OAuth settings: {', '.join(missing)}")
    return YouTubeCredentials(
        client_id=values["YOUTUBE_CLIENT_ID"],
        client_secret=values["YOUTUBE_CLIENT_SECRET"],
        refresh_token=values["YOUTUBE_REFRESH_TOKEN"],
        access_token=os.getenv("YOUTUBE_ACCESS_TOKEN") or None,
    )


class DryRunYouTubeClient:
    """Local test client that mirrors the small subset of YouTube API calls we need."""

    def insert_video(self, metadata: dict[str, Any], file_path: str | None, privacy_status: str) -> dict[str, Any]:
        video_id = f"yt_{metadata.get('output_video_id', 'local')}"
        return {
            "id": video_id,
            "privacyStatus": privacy_status,
            "studioUrl": f"https://studio.youtube.com/video/{video_id}",
            "filePath": file_path,
        }

    def update_privacy(self, platform_video_id: str, privacy_status: str) -> dict[str, Any]:
        return {
            "id": platform_video_id,
            "privacyStatus": privacy_status,
            "watchUrl": f"https://youtube.com/watch?v={platform_video_id}",
        }


def build_youtube_client() -> Any:
    """Build a Google API client when enabled; otherwise use a deterministic dry-run client."""
    if os.getenv("YOUTUBE_DRY_RUN", "true").lower() in {"1", "true", "yes"}:
        return DryRunYouTubeClient()

    credentials = get_youtube_credentials()
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        google_credentials = Credentials(
            token=credentials.access_token,
            refresh_token=credentials.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=credentials.client_id,
            client_secret=credentials.client_secret,
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        return build("youtube", "v3", credentials=google_credentials)
    except ImportError as exc:
        raise RuntimeError("google-api-python-client and google-auth-oauthlib are required for live YouTube uploads") from exc
