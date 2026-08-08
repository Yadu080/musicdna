"""Async Spotify Web API client.

Deliberately excludes /audio-features, /audio-analysis, /recommendations
and /related-artists: Spotify withdrew those from apps registered after
2024-11-27, so building on them would be building on sand.

Everything MusicDNA needs comes from what a listener has demonstrably
chosen — top artists and tracks across three time ranges, the library
they saved, the artists they follow, what they played recently, and how
they name their playlists.

Work is bounded by PAGE_CAPS so a single import always finishes inside a
free-tier request timeout.
"""

import asyncio
import base64
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from core.config import get_settings

logger = logging.getLogger(__name__)

API = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
AUTHORIZE_URL = "https://accounts.spotify.com/authorize"

SCOPES = [
    "user-top-read",
    "user-read-private",
    "user-read-email",
    "playlist-read-private",
    "user-library-read",          # saved tracks — the strongest curation signal
    "user-follow-read",           # followed artists — an explicit declaration
    "user-read-recently-played",  # what's actually on right now
]

# Scopes without which the import loses a whole data source. Checked before
# calling Spotify so an old connection is told to reconnect rather than
# collecting 403s.
REQUIRED_SCOPES = {"user-top-read"}
OPTIONAL_SCOPES = {
    "user-library-read",
    "user-follow-read",
    "user-read-recently-played",
    "playlist-read-private",
}

TIME_RANGES = ["short_term", "medium_term", "long_term"]

ERA_LABELS = {
    "short_term": ("Right now", "the last four weeks"),
    "medium_term": ("This season", "the last six months"),
    "long_term": ("The foundation", "years of listening"),
}

# Max pages (50 items each) per source. Keeps a deep import to ~40 HTTP
# calls, which comfortably fits a 60s serverless budget.
# What Spotify actually allows, for reference — several of these are hard
# ceilings in the API, not choices made here:
#
#   /me/top/{artists,tracks}   ~50 per time range. No pagination past it.
#   /me/player/recently-played  50 items. HARD CAP. Full listening history
#                               is only available via Spotify's GDPR
#                               "Download your data" export.
#   /me/tracks    (liked)       fully paginated — no ceiling
#   /me/albums    (saved)       fully paginated — no ceiling
#   /me/playlists               fully paginated, and each playlist's tracks
#                               can be read separately
#   /me/following?type=artist   cursor paginated — no ceiling
#
# So the caps below bound only the sources Spotify would happily keep
# serving. Raise them if you have request-time headroom.
PAGE_CAPS = {
    "standard": {
        "saved_tracks": 6,
        "saved_albums": 2,
        "followed": 2,
        "playlists": 2,
        "playlist_tracks": 8,
    },
    "deep": {
        "saved_tracks": 20,      # 1,000 liked songs
        "saved_albums": 6,       # 300 saved albums
        "followed": 6,           # 300 followed artists
        "playlists": 4,          # 200 playlists
        "playlist_tracks": 25,   # tracks from your 25 biggest playlists
    },
}


class SpotifyAuthError(RuntimeError):
    """The connection is no longer usable — user must reconnect."""


class SpotifyScopeError(RuntimeError):
    """The connection predates a scope we now need."""


def missing_scopes(granted: str) -> set[str]:
    have = set((granted or "").split())
    return REQUIRED_SCOPES - have


def stale_scopes(granted: str) -> set[str]:
    """Optional scopes the user hasn't granted — the import still runs, it
    just has less to work with."""
    return OPTIONAL_SCOPES - set((granted or "").split())


class SpotifyClient:
    def __init__(self, access_token: str, granted_scopes: str = "") -> None:
        self.access_token = access_token
        self.granted = set((granted_scopes or "").split())

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}

    def _has(self, scope: str) -> bool:
        # An empty scope string means a legacy connection; try anyway and
        # let the per-request 403 handling degrade it.
        return not self.granted or scope in self.granted

    async def _get(
        self, client: httpx.AsyncClient, path: str, **params: Any
    ) -> dict:
        for attempt in range(3):
            res = await client.get(
                f"{API}{path}", headers=self._headers, params=params
            )
            if res.status_code == 429:
                wait = min(int(res.headers.get("Retry-After", "1")), 5)
                logger.warning("spotify rate limited on %s; waiting %ss", path, wait)
                await asyncio.sleep(wait)
                continue
            if res.status_code == 401:
                raise SpotifyAuthError("Spotify rejected the access token")
            if res.status_code == 403:
                # Missing scope for this endpoint — skip the source rather
                # than fail the whole import.
                logger.info("spotify denied %s (scope not granted)", path)
                return {}
            res.raise_for_status()
            return res.json()
        return {}

    async def _optional(
        self, client: httpx.AsyncClient, scope: str, path: str, **params: Any
    ) -> dict:
        if not self._has(scope):
            return {}
        try:
            return await self._get(client, path, **params)
        except httpx.HTTPError:
            return {}

    async def _paginate(
        self,
        client: httpx.AsyncClient,
        path: str,
        scope: str,
        max_pages: int,
        **params: Any,
    ) -> list[dict]:
        """Walk offset-paginated collections up to max_pages."""
        if not self._has(scope):
            return []
        items: list[dict] = []
        for page in range(max_pages):
            payload = await self._optional(
                client, scope, path, limit=50, offset=page * 50, **params
            )
            batch = payload.get("items") or []
            items.extend(batch)
            if len(batch) < 50:
                break
        return items

    async def _artist_details(
        self, client: httpx.AsyncClient, artist_ids: list[str]
    ) -> dict[str, dict]:
        """Tracks carry artist IDs but no genres. Resolve them in batches of
        50 — this is what turns a saved library into real genre signal."""
        details: dict[str, dict] = {}
        unique = [a for a in dict.fromkeys(artist_ids) if a]
        for i in range(0, min(len(unique), 300), 50):
            payload = await self._optional(
                client, "user-top-read", "/artists", ids=",".join(unique[i : i + 50])
            )
            for artist in payload.get("artists") or []:
                if artist and artist.get("id"):
                    details[artist["id"]] = artist
        return details

    async def fetch_all(self, depth: str = "deep") -> dict[str, Any]:
        """Every source the DNA uses, fetched with as much parallelism as
        Spotify's rate limits comfortably allow."""
        caps = PAGE_CAPS.get(depth, PAGE_CAPS["deep"])

        async with httpx.AsyncClient(timeout=25.0) as client:
            # Round 1 — everything independent, in parallel.
            results = await asyncio.gather(
                self._get(client, "/me"),
                *[
                    self._get(client, "/me/top/artists", limit=50, time_range=tr)
                    for tr in TIME_RANGES
                ],
                *[
                    self._get(client, "/me/top/tracks", limit=50, time_range=tr)
                    for tr in TIME_RANGES
                ],
                self._optional(
                    client,
                    "user-read-recently-played",
                    "/me/player/recently-played",
                    limit=50,
                ),
                return_exceptions=True,
            )
            for r in results:
                if isinstance(r, SpotifyAuthError):
                    raise r

            def ok(v: Any) -> dict:
                return v if isinstance(v, dict) else {}

            me = ok(results[0])
            artists_by_range = {
                tr: ok(results[1 + i]).get("items", [])
                for i, tr in enumerate(TIME_RANGES)
            }
            tracks_by_range = {
                tr: ok(results[4 + i]).get("items", [])
                for i, tr in enumerate(TIME_RANGES)
            }
            recently_played = [
                item.get("track") or {}
                for item in ok(results[7]).get("items", [])
            ]

            # Round 2 — the paginated collections, in parallel with each other.
            saved, followed_payload, playlists = await asyncio.gather(
                self._paginate(
                    client, "/me/tracks", "user-library-read", caps["saved_tracks"]
                ),
                self._optional(
                    client,
                    "user-follow-read",
                    "/me/following",
                    type="artist",
                    limit=50,
                ),
                self._paginate(
                    client, "/me/playlists", "playlist-read-private", caps["playlists"]
                ),
                return_exceptions=False,
            )

            saved_tracks = [row.get("track") or {} for row in saved]
            followed_artists = (followed_payload.get("artists") or {}).get("items", [])

            # Round 2b — the two richest sources the old import ignored:
            # what's actually *inside* your playlists, and saved albums.
            playlist_ids = [
                p.get("id")
                for p in playlists[: caps["playlist_tracks"]]
                if p.get("id")
            ]
            # Playlist *contents* are 403 for apps without extended quota
            # (verified live), so probe one playlist and give up on the rest
            # rather than burning 25 requests learning the same thing.
            albums_task = self._paginate(
                client, "/me/albums", "user-library-read", caps["saved_albums"]
            )
            nested: list[Any] = []
            if playlist_ids:
                probe = await self._optional(
                    client,
                    "playlist-read-private",
                    f"/playlists/{playlist_ids[0]}/tracks",
                    limit=100,
                )
                if probe.get("items"):
                    nested = [probe, *await asyncio.gather(
                        *(
                            self._optional(
                                client,
                                "playlist-read-private",
                                f"/playlists/{pid}/tracks",
                                limit=100,
                            )
                            for pid in playlist_ids[1:]
                        ),
                        return_exceptions=True,
                    )]
                else:
                    logger.info(
                        "playlist tracks unavailable for this app (403); "
                        "skipping the remaining %d playlists",
                        len(playlist_ids) - 1,
                    )
            albums = await albums_task
            playlist_tracks = [
                (row.get("track") or {})
                for payload in nested
                if isinstance(payload, dict)
                for row in (payload.get("items") or [])
                if row and row.get("track")
            ]
            saved_albums = [row.get("album") or {} for row in albums]
            album_artists = [
                a
                for album in saved_albums
                for a in (album.get("artists") or [])
                if a.get("id")
            ]

            # Round 3 — resolve genres for every artist we met through a
            # track rather than a top-artist list.
            known = {
                a.get("id")
                for group in artists_by_range.values()
                for a in group
                if a.get("id")
            } | {a.get("id") for a in followed_artists if a.get("id")}

            track_artist_ids: list[str] = []
            for group in (
                *tracks_by_range.values(),
                saved_tracks,
                recently_played,
                playlist_tracks,
            ):
                for track in group:
                    for artist in (track or {}).get("artists") or []:
                        if artist.get("id") and artist["id"] not in known:
                            track_artist_ids.append(artist["id"])

            artist_details = await self._artist_details(client, track_artist_ids)

        return {
            "me": me,
            "artists": artists_by_range,
            "tracks": tracks_by_range,
            "saved_tracks": saved_tracks,
            "playlist_tracks": playlist_tracks,
            "saved_albums": saved_albums,
            "album_artists": album_artists,
            "followed_artists": followed_artists,
            "recently_played": recently_played,
            "playlists": playlists,
            "artist_details": artist_details,
        }

    @staticmethod
    async def fetch_images(urls: list[str]) -> list[bytes]:
        """Download artwork for palette extraction. Best-effort: a failed
        image never fails the import."""
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:

            async def one(url: str) -> bytes | None:
                try:
                    res = await client.get(url)
                    return res.content if res.status_code == 200 else None
                except httpx.HTTPError:
                    return None

            results = await asyncio.gather(*(one(u) for u in urls))
        return [r for r in results if r]


async def exchange_refresh_token(refresh_token: str) -> dict[str, Any]:
    """Trade a refresh token for a fresh access token."""
    settings = get_settings()
    if not settings.spotify_client_id or not settings.spotify_client_secret:
        raise SpotifyAuthError(
            "Spotify credentials are not configured on the backend "
            "(MUSICDNA_SPOTIFY_CLIENT_ID / _SECRET)"
        )
    basic = base64.b64encode(
        f"{settings.spotify_client_id}:{settings.spotify_client_secret}".encode()
    ).decode()
    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            TOKEN_URL,
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
        )
    if res.status_code != 200:
        raise SpotifyAuthError(f"Token refresh failed ({res.status_code})")
    payload = res.json()
    payload["expires_at"] = datetime.now(timezone.utc) + timedelta(
        seconds=payload.get("expires_in", 3600)
    )
    return payload
