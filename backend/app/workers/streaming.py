"""Streaming platform connectors: pull play-counts from Spotify/Audiomack/Boomplay.

Each connector returns a list of normalized play rows. Real API access for
these platforms is gated (Spotify has no public play-count API for third
parties; Audiomack/Boomplay require partner agreements), so connectors are
written against a clean interface and fall back to a documented no-op when
credentials are missing. Swap the ``_fetch`` bodies for live calls once
partner keys are provisioned.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx

from app.config import settings


@dataclass
class StreamPlayRow:
    external_track_id: str | None
    detected_title: str | None
    detected_artist: str | None
    play_count: int
    played_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class BaseConnector:
    platform: str = "base"

    def enabled(self) -> bool:  # pragma: no cover - trivial
        return False

    def fetch(self) -> list[StreamPlayRow]:
        if not self.enabled():
            return []
        return self._fetch()

    def _fetch(self) -> list[StreamPlayRow]:  # pragma: no cover - overridden
        raise NotImplementedError


class SpotifyConnector(BaseConnector):
    platform = "spotify"

    def enabled(self) -> bool:
        return bool(settings.spotify_client_id and settings.spotify_client_secret)

    def _token(self) -> str:
        resp = httpx.post(
            "https://accounts.spotify.com/api/token",
            data={"grant_type": "client_credentials"},
            auth=(settings.spotify_client_id, settings.spotify_client_secret),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["access_token"]

    def _fetch(self) -> list[StreamPlayRow]:
        # Spotify exposes stream counts only to rights-holders via S4A, not a
        # public API. This method authenticates and is the integration point
        # for a partner/S4A feed; returns [] until wired to that feed.
        _ = self._token()
        return []


class AudiomackConnector(BaseConnector):
    platform = "audiomack"

    def enabled(self) -> bool:
        return bool(settings.audiomack_api_key)

    def _fetch(self) -> list[StreamPlayRow]:  # pragma: no cover - partner API
        headers = {"Authorization": f"Bearer {settings.audiomack_api_key}"}
        resp = httpx.get("https://api.audiomack.com/v1/plays", headers=headers, timeout=30)
        resp.raise_for_status()
        rows = []
        for item in resp.json().get("results", []):
            rows.append(
                StreamPlayRow(
                    external_track_id=str(item.get("id")),
                    detected_title=item.get("title"),
                    detected_artist=item.get("artist"),
                    play_count=int(item.get("plays", 0)),
                )
            )
        return rows


class BoomplayConnector(BaseConnector):
    platform = "boomplay"

    def enabled(self) -> bool:
        return bool(settings.boomplay_api_key)

    def _fetch(self) -> list[StreamPlayRow]:  # pragma: no cover - partner API
        headers = {"Authorization": f"Bearer {settings.boomplay_api_key}"}
        resp = httpx.get("https://api.boomplay.com/v2/reports/plays", headers=headers, timeout=30)
        resp.raise_for_status()
        rows = []
        for item in resp.json().get("data", []):
            rows.append(
                StreamPlayRow(
                    external_track_id=str(item.get("songId")),
                    detected_title=item.get("songName"),
                    detected_artist=item.get("artistName"),
                    play_count=int(item.get("playCount", 0)),
                )
            )
        return rows


CONNECTORS: dict[str, BaseConnector] = {
    "spotify": SpotifyConnector(),
    "audiomack": AudiomackConnector(),
    "boomplay": BoomplayConnector(),
}
