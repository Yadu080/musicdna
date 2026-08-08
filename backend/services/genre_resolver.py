"""Resolve genres for an artist name, independently of Spotify.

Spotify removed `genres` and `popularity` from artist objects for apps
without extended quota, and blocked the batch `/artists` endpoint
outright. Verified against a live token:

    /me/top/artists      -> no genres, no popularity
    /artists/{id}        -> no genres, no popularity
    /search?type=artist  -> no genres, no popularity
    /artists?ids=...     -> 403 Forbidden

The only durable identifier left is the artist *name*, so genre signal
now comes from open music databases instead. Resolution is layered,
cheapest first, and every answer is cached in the database permanently:

    1. the cache table            (instant)
    2. MusicDNA's own seeded artists (instant, curated)
    3. Last.fm                    (fast, needs a free key, gives listeners)
    4. MusicBrainz                (keyless, rate limited to 1 req/sec)

Last.fm is optional but strongly preferred: it has no meaningful rate
limit and returns listener counts, which restore the obscurity reading
that Spotify's popularity used to provide.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from core.config import get_settings
from database.models import Artist, ArtistGenreCache

logger = logging.getLogger(__name__)

LASTFM_API = "https://ws.audioscrobbler.com/2.0/"
MUSICBRAINZ_API = "https://musicbrainz.org/ws/2/artist"

# MusicBrainz asks for a descriptive User-Agent and enforces ~1 req/sec.
USER_AGENT = "MusicDNA/0.1 (https://github.com/Yadu080/musicdna)"
MB_DELAY_SECONDS = 1.1

# How many unknown artists to look up in a single import. MusicBrainz is
# the slow path, so this bounds worst-case request time; everything
# resolved is cached, so later imports get further down the list for free.
MB_BUDGET = 25
LASTFM_BUDGET = 120


def name_key(name: str) -> str:
    return name.strip().lower()


def _from_cache(db: Session, names: list[str]) -> dict[str, dict[str, Any]]:
    keys = [name_key(n) for n in names]
    rows = (
        db.query(ArtistGenreCache)
        .filter(ArtistGenreCache.name_key.in_(keys))
        .all()
    )
    return {
        r.name_key: {"genres": list(r.genres or []), "listeners": r.listeners}
        for r in rows
    }


def _from_seed(db: Session, names: list[str]) -> dict[str, dict[str, Any]]:
    """MusicDNA already ships curated genres for 118 artists."""
    keys = {name_key(n) for n in names}
    hits: dict[str, dict[str, Any]] = {}
    for artist in db.query(Artist).all():
        key = name_key(artist.name)
        if key in keys and artist.genres:
            hits[key] = {"genres": list(artist.genres), "listeners": None}
    return hits


async def _lastfm(names: list[str], api_key: str) -> dict[str, dict[str, Any]]:
    """artist.getInfo gives both tags and a listener count in one call."""
    out: dict[str, dict[str, Any]] = {}

    async with httpx.AsyncClient(timeout=15.0) as client:
        semaphore = asyncio.Semaphore(5)

        async def one(name: str) -> None:
            async with semaphore:
                try:
                    res = await client.get(
                        LASTFM_API,
                        params={
                            "method": "artist.getinfo",
                            "artist": name,
                            "api_key": api_key,
                            "format": "json",
                            "autocorrect": 1,
                        },
                    )
                    if res.status_code != 200:
                        return
                    payload = res.json().get("artist") or {}
                except (httpx.HTTPError, ValueError):
                    return

                tags = [
                    t.get("name", "").lower()
                    for t in ((payload.get("tags") or {}).get("tag") or [])
                    if t.get("name")
                ]
                listeners = (payload.get("stats") or {}).get("listeners")
                try:
                    listeners = int(listeners) if listeners else None
                except (TypeError, ValueError):
                    listeners = None
                if tags or listeners:
                    out[name_key(name)] = {"genres": tags[:6], "listeners": listeners}

        await asyncio.gather(*(one(n) for n in names[:LASTFM_BUDGET]))
    return out


async def _musicbrainz(names: list[str]) -> dict[str, dict[str, Any]]:
    """Keyless fallback. Sequential by necessity — MusicBrainz enforces
    roughly one request per second and will 503 if you exceed it."""
    out: dict[str, dict[str, Any]] = {}

    async with httpx.AsyncClient(
        timeout=15.0, headers={"User-Agent": USER_AGENT}
    ) as client:
        for i, name in enumerate(names[:MB_BUDGET]):
            if i:
                await asyncio.sleep(MB_DELAY_SECONDS)
            try:
                res = await client.get(
                    MUSICBRAINZ_API,
                    params={
                        "query": f'artist:"{name}"',
                        "fmt": "json",
                        "limit": 1,
                    },
                )
                if res.status_code != 200:
                    continue
                artists = res.json().get("artists") or []
            except (httpx.HTTPError, ValueError):
                continue
            if not artists:
                continue

            best = artists[0]
            tags = [
                t.get("name", "").lower()
                for t in (best.get("tags") or [])
                if t.get("name")
            ]
            genres = [
                g.get("name", "").lower()
                for g in (best.get("genres") or [])
                if g.get("name")
            ]
            combined = genres + [t for t in tags if t not in genres]
            if combined:
                out[name_key(name)] = {"genres": combined[:6], "listeners": None}
    return out


def _write_cache(
    db: Session, resolved: dict[str, dict[str, Any]], names: dict[str, str], source: str
) -> None:
    for key, data in resolved.items():
        db.merge(
            ArtistGenreCache(
                name_key=key,
                display_name=names.get(key, key),
                genres=data.get("genres") or [],
                listeners=data.get("listeners"),
                source=source,
                resolved_at=datetime.now(timezone.utc),
            )
        )
    db.commit()


async def resolve(
    db: Session, names: list[str], allow_network: bool = True
) -> dict[str, dict[str, Any]]:
    """Genres (and listener counts where known) keyed by lowercase name.

    Names are expected in priority order — the network budgets are spent
    on the ones that matter most.
    """
    ordered = list(dict.fromkeys(n for n in names if n and n.strip()))
    display = {name_key(n): n for n in ordered}
    resolved: dict[str, dict[str, Any]] = {}

    resolved.update(_from_cache(db, ordered))
    for key, data in _from_seed(db, ordered).items():
        resolved.setdefault(key, data)

    settings_early = get_settings()
    network_enabled = (
        allow_network and settings_early.genre_lookup.lower() not in {"off", "0", "false"}
    )
    missing = [n for n in ordered if name_key(n) not in resolved]
    if not missing or not network_enabled:
        return resolved

    settings = get_settings()
    if settings.lastfm_api_key:
        try:
            found = await _lastfm(missing, settings.lastfm_api_key)
        except Exception:
            logger.exception("last.fm lookup failed")
            found = {}
        if found:
            _write_cache(db, found, display, "lastfm")
            resolved.update(found)
            missing = [n for n in ordered if name_key(n) not in resolved]

    if missing:
        try:
            found = await _musicbrainz(missing)
        except Exception:
            logger.exception("musicbrainz lookup failed")
            found = {}
        if found:
            _write_cache(db, found, display, "musicbrainz")
            resolved.update(found)

    return resolved
