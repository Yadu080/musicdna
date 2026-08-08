"""Import Spotify's GDPR "Download your data" export.

The Web API cannot give you listening history. `/me/player/recently-played`
is hard-capped at 50 items, `/me/top/*` at ~50 per time range, and playlist
contents are 403 for apps without extended quota. Verified live — those are
Spotify's limits, not ours.

The one complete source is the data export Spotify sends on request
(Account → Privacy → "Download your data"). It contains every stream ever,
with timestamps and play durations, as JSON. Years of history instead of
fifty rows.

Two file shapes ship in those exports:

    StreamingHistory_music_0.json   (the smaller "account data" export)
      { endTime, artistName, trackName, msPlayed }

    Streaming_History_Audio_2023_1.json   (the "extended streaming history")
      { ts, master_metadata_album_artist_name,
        master_metadata_track_name, ms_played, ... }

Both are handled. Plays under 30 seconds are treated as skips and excluded,
matching how Spotify itself counts a stream.
"""

import json
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO
from typing import Any

# Spotify counts a play at 30 seconds; anything shorter is a skip.
MIN_MS_PLAYED = 30_000

# Guard rails for a single upload.
MAX_FILES = 200
MAX_ROWS = 400_000


class HistoryParseError(ValueError):
    """The upload wasn't a recognisable Spotify export."""


def _rows_from_json(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        return []
    rows: list[dict[str, Any]] = []
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        artist = (
            entry.get("master_metadata_album_artist_name")
            or entry.get("artistName")
        )
        track = entry.get("master_metadata_track_name") or entry.get("trackName")
        played = entry.get("ms_played")
        if played is None:
            played = entry.get("msPlayed")
        when = entry.get("ts") or entry.get("endTime")
        if not artist or not track:
            continue  # podcasts and local files have no artist metadata
        try:
            played = int(played or 0)
        except (TypeError, ValueError):
            played = 0
        rows.append(
            {"artist": artist, "track": track, "ms": played, "ts": when}
        )
    return rows


def parse_export(data: bytes, filename: str = "") -> list[dict[str, Any]]:
    """Accept either a whole export .zip or a single .json file."""
    rows: list[dict[str, Any]] = []

    if data[:2] == b"PK":  # zip archive
        try:
            archive = zipfile.ZipFile(BytesIO(data))
        except zipfile.BadZipFile as exc:
            raise HistoryParseError("That .zip could not be opened.") from exc
        names = [
            n
            for n in archive.namelist()
            if n.lower().endswith(".json")
            and "streaming" in n.lower()
            and "history" in n.lower()
        ]
        if not names:
            raise HistoryParseError(
                "No streaming-history files found in that archive. Look for "
                "StreamingHistory_music_*.json or "
                "Streaming_History_Audio_*.json."
            )
        for name in names[:MAX_FILES]:
            try:
                rows += _rows_from_json(json.loads(archive.read(name)))
            except (json.JSONDecodeError, KeyError):
                continue
    else:
        try:
            rows = _rows_from_json(json.loads(data))
        except json.JSONDecodeError as exc:
            raise HistoryParseError(
                f"{filename or 'That file'} isn't valid JSON."
            ) from exc

    if not rows:
        raise HistoryParseError(
            "No plays could be read. Make sure you're uploading the "
            "streaming-history JSON (or the whole export .zip)."
        )
    return rows[:MAX_ROWS]


def _year(ts: Any) -> str | None:
    if not isinstance(ts, str) or len(ts) < 4:
        return None
    return ts[:4] if ts[:4].isdigit() else None


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Collapse raw plays into ranked artists, eras and listening stats."""
    counted = [r for r in rows if r["ms"] >= MIN_MS_PLAYED]
    if not counted:
        raise HistoryParseError(
            "Every play in that file was shorter than 30 seconds, so there's "
            "nothing to count."
        )

    plays = Counter(r["artist"] for r in counted)
    ms_by_artist: dict[str, int] = defaultdict(int)
    tracks = Counter(f"{r['artist']} — {r['track']}" for r in counted)
    by_year: dict[str, Counter] = defaultdict(Counter)

    for r in counted:
        ms_by_artist[r["artist"]] += r["ms"]
        year = _year(r["ts"])
        if year:
            by_year[year][r["artist"]] += 1

    total_ms = sum(r["ms"] for r in counted)
    stamps = sorted(y for y in by_year)

    # Ranked by listening time, which is a truer signal than play count —
    # it doesn't reward whoever makes the shortest songs.
    ranked = sorted(ms_by_artist.items(), key=lambda kv: -kv[1])

    return {
        "artists_ranked": [name for name, _ in ranked],
        "artist_plays": {name: plays[name] for name, _ in ranked[:200]},
        "artist_minutes": {
            name: round(ms / 60000) for name, ms in ranked[:200]
        },
        "top_tracks": [
            {"label": label, "plays": n} for label, n in tracks.most_common(10)
        ],
        "by_year": {
            year: [a for a, _ in counter.most_common(5)]
            for year, counter in sorted(by_year.items())
        },
        "stats": {
            "plays_counted": len(counted),
            "plays_skipped": len(rows) - len(counted),
            "distinct_artists": len(ms_by_artist),
            "distinct_tracks": len(tracks),
            "total_minutes": round(total_ms / 60000),
            "total_hours": round(total_ms / 3_600_000, 1),
            "first_year": stamps[0] if stamps else None,
            "last_year": stamps[-1] if stamps else None,
            "years_covered": len(stamps),
        },
    }


def as_artist_records(summary: dict[str, Any]) -> list[dict[str, Any]]:
    """Shape the ranking like Spotify artist objects so the existing
    affinity engine consumes it unchanged."""
    minutes = summary["artist_minutes"]
    return [
        {
            "id": f"hist:{name.lower()}",
            "name": name,
            "genres": [],  # filled by the genre resolver
            "popularity": None,
            "minutes": minutes.get(name, 0),
        }
        for name in summary["artists_ranked"][:200]
    ]
