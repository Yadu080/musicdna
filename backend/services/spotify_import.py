"""Turn raw Spotify payloads into a MusicDNA profile.

Deliberately pure: no HTTP, no database, no globals. Everything here is a
function of its arguments, which is what makes the import testable
against recorded API shapes instead of hoping in production.

Signal sources, in descending trust:

    top artists (3 ranges)  the algorithm's own read of what you play most
    top tracks  (3 ranges)  same, at track resolution
    saved library           songs you deliberately kept
    followed artists        an explicit, standing declaration
    recently played         what's actually on right now
    playlist names          how you talk about music

Every source resolves to canonical genres, is weighted by how much it
says about taste, and folds into one affinity distribution.
"""

import math
from typing import Any

from ml.cv.palette import analyze_image
from ml.nlp.emotion import analyze_text
from ml.nlp.playlist import analyze_playlist_titles
from ml.spotify_map import coverage, genre_affinities, merge, normalize
from ml.confidence import drift_reading, obscurity_reading
from ml.taste import (
    features_from_weights,
    obscurity,
    personality,
    taste_drift,
    taste_vector,
)
from services.spotify_client import ERA_LABELS, TIME_RANGES

# How much each time range counts toward "who you are overall".
# medium_term (6 months) is the truest self-portrait; short_term is a mood,
# long_term is history.
RANGE_WEIGHTS = {"short_term": 0.9, "medium_term": 1.0, "long_term": 0.75}

# Weight per source relative to a top-artist list.
SOURCE_WEIGHTS = {
    "top_tracks": 0.80,   # strong, but a track is a weaker vote than an artist
    "saved": 0.70,        # deliberate curation, unranked
    "playlist": 0.60,     # you put it in a playlist on purpose
    "albums": 0.60,       # saving a whole album is a real commitment
    "followed": 0.55,     # explicit but says nothing about volume
    "recent": 0.45,       # a snapshot, easily skewed by one evening
}


def _listeners_to_popularity(listeners: int) -> float:
    """Map a listener count onto Spotify's old 0-100 popularity shape.
    ~1k listeners reads as 0, ~50M as 100. A proxy, labelled as one."""
    if listeners <= 0:
        return 0.0
    scaled = (math.log10(listeners) - 3.0) / 4.7
    return max(0.0, min(100.0, scaled * 100))


def _artist_view(artist: dict) -> dict[str, Any]:
    images = artist.get("images") or []
    # smallest image at least 160px wide keeps the download tiny
    usable = sorted(
        (i for i in images if (i.get("width") or 0) >= 160),
        key=lambda i: i.get("width", 0),
    )
    image = (usable or images or [{}])[0].get("url")
    return {
        "id": artist.get("id"),
        "name": artist.get("name", "Unknown"),
        "genres": (artist.get("genres") or [])[:4],
        "popularity": artist.get("popularity", 0),
        "image": image,
        "url": (artist.get("external_urls") or {}).get("spotify"),
    }


def _normalize_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """Accept both the current multi-source payload and the original
    top-artists-only shape, so older fixtures keep working."""
    artists = raw.get("artists") or {}
    tracks = raw.get("tracks")
    if isinstance(tracks, list):  # legacy: a single flat top-tracks list
        tracks = {"medium_term": tracks, "short_term": [], "long_term": []}
    tracks = tracks or {}
    return {
        "me": raw.get("me") or {},
        "artists": {tr: artists.get(tr) or [] for tr in TIME_RANGES},
        "tracks": {tr: tracks.get(tr) or [] for tr in TIME_RANGES},
        "saved_tracks": raw.get("saved_tracks") or [],
        "playlist_tracks": raw.get("playlist_tracks") or [],
        "album_artists": raw.get("album_artists") or [],
        "followed_artists": raw.get("followed_artists") or [],
        "recently_played": raw.get("recently_played") or [],
        "playlists": raw.get("playlists") or [],
        "artist_details": raw.get("artist_details") or {},
    }


def artists_from_tracks(
    tracks: list[dict], lookup: dict[str, dict]
) -> list[dict]:
    """A ranked track list implies a ranked artist list. Genres come from
    the batch /artists lookup, since track objects don't carry them."""
    seen: set[str] = set()
    out: list[dict] = []
    for track in tracks:
        for artist in (track or {}).get("artists") or []:
            aid = artist.get("id")
            if not aid or aid in seen:
                continue
            seen.add(aid)
            detail = lookup.get(aid)
            if detail:
                out.append(detail)
            elif artist.get("name"):
                # No genres available — still counts toward obscurity/counts
                out.append({**artist, "genres": []})
    return out


def _era(range_key: str, artists: list[dict], affinities: dict[str, float]) -> dict:
    label, window = ERA_LABELS[range_key]
    top_genres = list(affinities)[:3]
    names = [a.get("name", "?") for a in artists[:3]]
    if not names:
        note = f"Nothing recorded for {window}."
    elif top_genres:
        genre_phrase = top_genres[0] if len(top_genres) == 1 else (
            f"{top_genres[0]} and {top_genres[1]}"
        )
        note = f"{', '.join(names)} — mostly {genre_phrase}, across {window}."
    else:
        note = f"{', '.join(names)} — across {window}."
    return {
        "era": label,
        "genres": top_genres,
        "note": note,
        "range": range_key,
        "artists": names,
    }


def build_palette(images: list[bytes]) -> list[dict]:
    """A mood board from the artwork the user actually listens to."""
    swatches: list[dict] = []
    for raw in images:
        try:
            result = analyze_image(raw)
        except Exception:
            continue
        for swatch in result["palette"][:2]:
            if all(_hex_distance(swatch["hex"], s["hex"]) > 40 for s in swatches):
                swatches.append(
                    {
                        "hex": swatch["hex"],
                        "share": swatch["share"],
                        "mood": result["mood"],
                    }
                )
        if len(swatches) >= 6:
            break
    return swatches[:6]


def _hex_distance(a: str, b: str) -> float:
    def rgb(h: str) -> tuple[int, int, int]:
        h = h.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    ar, ag, ab = rgb(a)
    br, bg, bb = rgb(b)
    return ((ar - br) ** 2 + (ag - bg) ** 2 + (ab - bb) ** 2) ** 0.5


def _apply_resolved_genres(
    artists: list[dict], resolved: dict[str, dict[str, Any]]
) -> list[dict]:
    """Spotify no longer sends `genres` or `popularity`, so fill both from
    the independent resolver. Anything Spotify *does* still provide wins."""
    if not resolved:
        return artists
    out = []
    for artist in artists:
        hit = resolved.get((artist.get("name") or "").strip().lower())
        if not hit:
            out.append(artist)
            continue
        merged = dict(artist)
        if not merged.get("genres"):
            merged["genres"] = hit.get("genres") or []
        if merged.get("popularity") in (None, 0) and hit.get("listeners"):
            merged["listeners"] = hit["listeners"]
        out.append(merged)
    return out


def build_summary(
    raw: dict[str, Any],
    images: list[bytes] | None = None,
    free_text: str | None = None,
    resolved_genres: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The whole import, as one pure transformation."""
    data = _normalize_payload(raw)
    lookup = data["artist_details"]
    all_ranges = data["artists"]

    if resolved_genres:
        all_ranges = {
            tr: _apply_resolved_genres(v, resolved_genres)
            for tr, v in all_ranges.items()
        }
        lookup = {
            k: _apply_resolved_genres([v], resolved_genres)[0]
            for k, v in lookup.items()
        }

    # --- genre affinities, per source -------------------------------------
    per_range = {
        tr: normalize(genre_affinities(artists))
        for tr, artists in all_ranges.items()
    }

    track_artists = {
        tr: artists_from_tracks(data["tracks"][tr], lookup) for tr in TIME_RANGES
    }
    saved_artists = artists_from_tracks(data["saved_tracks"], lookup)
    playlist_artists = artists_from_tracks(data["playlist_tracks"], lookup)
    album_artists = _apply_resolved_genres(
        [lookup.get(a["id"], a) for a in data["album_artists"] if a.get("id")],
        resolved_genres or {},
    )
    recent_artists = artists_from_tracks(data["recently_played"], lookup)
    followed = _apply_resolved_genres(
        data["followed_artists"], resolved_genres or {}
    )

    contributions = [
        *(
            genre_affinities(all_ranges[tr], RANGE_WEIGHTS[tr])
            for tr in TIME_RANGES
        ),
        *(
            genre_affinities(
                track_artists[tr], RANGE_WEIGHTS[tr] * SOURCE_WEIGHTS["top_tracks"]
            )
            for tr in TIME_RANGES
        ),
        genre_affinities(saved_artists, SOURCE_WEIGHTS["saved"]),
        genre_affinities(playlist_artists, SOURCE_WEIGHTS["playlist"]),
        genre_affinities(album_artists, SOURCE_WEIGHTS["albums"]),
        genre_affinities(followed, SOURCE_WEIGHTS["followed"]),
        genre_affinities(recent_artists, SOURCE_WEIGHTS["recent"]),
    ]
    overall = normalize(merge(*contributions))

    features = features_from_weights(overall)

    # --- every distinct artist we met, for obscurity and counts ------------
    seen: dict[str, dict] = {}
    for group in (
        *all_ranges.values(),
        *track_artists.values(),
        saved_artists,
        playlist_artists,
        album_artists,
        recent_artists,
        followed,
    ):
        for a in group:
            if a.get("id"):
                seen.setdefault(a["id"], a)
    # Spotify's popularity score is gone for development-mode apps. Where
    # the resolver supplied listener counts, log-scale those into the same
    # 0-100 shape; otherwise obscurity honestly reports itself as unknown.
    popularities = [a["popularity"] for a in seen.values() if a.get("popularity")]
    basis = "spotify popularity"
    if not popularities:
        listeners = [a["listeners"] for a in seen.values() if a.get("listeners")]
        if listeners:
            popularities = [_listeners_to_popularity(n) for n in listeners]
            basis = "listener counts"
    # Both of these go through the confidence layer, which returns the
    # value *and* how much to trust it *and* what would improve it. The
    # legacy `score` / `label` keys are kept alongside so existing
    # consumers keep working; the UI reads the richer form.
    reading = obscurity_reading(
        popularities, basis if popularities else "unavailable"
    ).as_dict()
    obscurity_read = {
        **reading,
        "score": reading["value"] if reading["value"] is not None else 0.5,
        "basis": basis if popularities else "unavailable",
    }

    drift_legacy = taste_drift(per_range["long_term"], per_range["short_term"])
    drift_read = drift_reading(
        per_range["long_term"],
        per_range["short_term"],
        n_recent=len(all_ranges.get("short_term") or []),
    ).as_dict()
    drift = {
        **drift_read,
        "score": drift_read["value"] if drift_read["value"] is not None else 0.0,
        "emerging": drift_legacy["emerging"],
        "fading": drift_legacy["fading"],
    }

    playlist_titles = [
        p.get("name", "") for p in data["playlists"] if p.get("name")
    ]
    playlist_read = analyze_playlist_titles(playlist_titles)

    sentiment = 0.0
    dominant_emotion = playlist_read.get("dominant_emotion")
    if free_text:
        text_result = analyze_text(free_text)
        sentiment = text_result["sentiment"]
        dominant_emotion = text_result["dominant_emotion"]

    genres = list(overall)
    dna = personality(
        features,
        genres,
        dominant_emotion,
        obscurity_score=obscurity_read["score"],
        weights=overall,
    )
    vector = taste_vector(genres, features, sentiment, weights=overall)

    eras = [_era(tr, all_ranges[tr], per_range[tr]) for tr in reversed(TIME_RANGES)]

    display_artists = [
        _artist_view(a)
        for a in (all_ranges["medium_term"] or all_ranges["long_term"] or followed)[:12]
    ]

    tracks_display = [
        {
            "name": t.get("name", "?"),
            "artist": ", ".join(
                a.get("name", "?") for a in (t.get("artists") or [])[:2]
            ),
            "album": (t.get("album") or {}).get("name"),
        }
        for t in (data["tracks"]["medium_term"] or data["tracks"]["long_term"])[:10]
    ]

    me = data["me"]

    # What each source actually contributed — shown in the UI so the number
    # of records read is never a mystery.
    sources = {
        "top_artists": sum(len(v) for v in all_ranges.values()),
        "top_tracks": sum(len(v) for v in data["tracks"].values()),
        "saved_tracks": len(data["saved_tracks"]),
        "playlist_tracks": len(data["playlist_tracks"]),
        "saved_albums": len(data["album_artists"]),
        "followed_artists": len(followed),
        "recently_played": len(data["recently_played"]),
        "playlists": len(playlist_titles),
        "artists_resolved": len(lookup),
    }

    return {
        "spotify": {
            "id": me.get("id"),
            "display_name": me.get("display_name"),
            "followers": (me.get("followers") or {}).get("total"),
            "country": me.get("country"),
        },
        "counts": {
            "artists": len(seen),
            "tracks": sources["top_tracks"]
            + sources["saved_tracks"]
            + sources["playlist_tracks"]
            + sources["recently_played"],
            "playlists": sources["playlists"],
        },
        "sources": sources,
        "genre_affinities": [
            {"genre": g, "weight": w} for g, w in list(overall.items())[:10]
        ],
        # Coverage over the artists that carry the signal — the ranked top
        # lists — not over every artist ever glimpsed in a track credit.
        # Measuring the latter buries a good result under hundreds of
        # featured artists we never tried to resolve.
        "genre_coverage": coverage(
            [a for group in all_ranges.values() for a in group]
        ),
        "audio_features": features,
        "personality": dna,
        "obscurity": obscurity_read,
        "drift": drift,
        "eras": eras,
        "top_artists": display_artists,
        "top_tracks": tracks_display,
        "playlist_read": playlist_read,
        "palette": build_palette(images or []),
        "taste_vector": vector,
        "favorite_genres": genres[:10],
        "favorite_artists": [a["name"] for a in display_artists[:10]],
        "timeline": [
            {"era": e["era"], "genres": e["genres"], "note": e["note"]} for e in eras
        ],
        # Every distinct artist this import touched, flattened for catalogue
        # ingestion. Consumed server-side by `services.catalogue.ingest_artists`
        # and popped before the response is serialised — it can run to several
        # hundred entries and the client has no use for it.
        "catalogue_entries": [
            {
                "name": a.get("name", ""),
                "genres": list(a.get("genres") or ()),
                "popularity": a.get("popularity"),
                "listeners": a.get("listeners"),
            }
            for a in seen.values()
            if a.get("name")
        ],
    }


def artwork_urls(raw: dict[str, Any], limit: int = 4) -> list[str]:
    """Pick the artwork worth downloading for the palette."""
    data = _normalize_payload(raw)
    pool = data["artists"]["medium_term"] or data["artists"]["long_term"] or data[
        "followed_artists"
    ]
    urls: list[str] = []
    for artist in pool[:limit]:
        view = _artist_view(artist)
        if view["image"]:
            urls.append(view["image"])
    return urls
