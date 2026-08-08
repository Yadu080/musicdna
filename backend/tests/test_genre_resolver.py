"""Tests for the independent genre resolver.

Spotify stopped sending `genres` and `popularity` to development-mode
apps, so genres now come from open music databases keyed on artist name.
Network calls are disabled in the suite (MUSICDNA_GENRE_LOOKUP=off), so
these cover the offline layers and the wiring into the importer.
"""

import asyncio

from fixtures import spotify as fx

from database.db import SessionLocal
from database.models import ArtistGenreCache
from services.genre_resolver import name_key, resolve
from services.spotify_import import _apply_resolved_genres, build_summary


def _resolve(names, **kw):
    with SessionLocal() as db:
        return asyncio.run(resolve(db, names, **kw))


def test_seeded_artists_resolve_without_network():
    """The 118 curated artists never need a lookup."""
    got = _resolve(["Beach House", "Aphex Twin"])
    assert "beach house" in got
    assert "dream pop" in got["beach house"]["genres"]


def test_cache_is_used_and_survives():
    with SessionLocal() as db:
        db.merge(
            ArtistGenreCache(
                name_key="lana del rey",
                display_name="Lana Del Rey",
                genres=["pop", "singer-songwriter"],
                listeners=9_000_000,
                source="test",
            )
        )
        db.commit()

    got = _resolve(["Lana Del Rey"])
    assert got["lana del rey"]["genres"] == ["pop", "singer-songwriter"]
    assert got["lana del rey"]["listeners"] == 9_000_000


def test_network_disabled_leaves_unknown_artists_unresolved():
    got = _resolve(["Definitely Not A Real Artist 12345"])
    assert got == {} or "definitely not a real artist 12345" not in got


def test_name_key_is_case_and_space_insensitive():
    assert name_key("  Lana Del Rey ") == name_key("lana del rey")


# ------------------------------------------------ wiring into the import


def test_resolved_genres_fill_empty_spotify_artists():
    """This is the whole point: Spotify sends genres=[] now."""
    stripped = [
        {"id": "1", "name": "Lana Del Rey", "genres": [], "images": []},
        {"id": "2", "name": "Bicep", "genres": [], "images": []},
    ]
    resolved = {
        "lana del rey": {"genres": ["dream pop"], "listeners": 9_000_000},
        "bicep": {"genres": ["techno"], "listeners": 1_000_000},
    }
    filled = _apply_resolved_genres(stripped, resolved)
    assert filled[0]["genres"] == ["dream pop"]
    assert filled[0]["listeners"] == 9_000_000
    assert filled[1]["genres"] == ["techno"]


def test_genres_spotify_still_sends_are_not_overwritten():
    original = [{"id": "1", "name": "Beach House", "genres": ["shoegaze"]}]
    filled = _apply_resolved_genres(
        original, {"beach house": {"genres": ["polka"], "listeners": None}}
    )
    assert filled[0]["genres"] == ["shoegaze"]


def test_import_recovers_from_a_genre_less_spotify_payload():
    """End to end: strip every genre and popularity the way Spotify now
    does, then confirm the resolver restores a real DNA."""
    def strip(artists):
        return [
            {k: v for k, v in a.items() if k not in ("genres", "popularity")}
            for a in artists
        ]

    payload = fx.payload(
        long_term=strip(fx.LONG_TERM),
        medium_term=strip(fx.MEDIUM_TERM),
        short_term=strip(fx.SHORT_TERM),
        # every other source must be blinded too, or the fixture's own
        # genre-carrying artists mask the failure being reproduced
        saved_tracks=[],
        recently_played=[],
        followed=[],
    )
    payload["artist_details"] = {}

    blind = build_summary(payload)
    assert blind["genre_affinities"] == []          # nothing to work with
    assert blind["genre_coverage"] == 0.0

    resolved = {
        "beach house": {"genres": ["dream pop"], "listeners": 5_000_000},
        "slowdive": {"genres": ["shoegaze"], "listeners": 2_000_000},
        "aphex twin": {"genres": ["electronic"], "listeners": 3_000_000},
        "boards of canada": {"genres": ["electronic"], "listeners": 2_500_000},
        "bicep": {"genres": ["techno"], "listeners": 1_500_000},
    }
    healed = build_summary(payload, resolved_genres=resolved)
    assert healed["genre_affinities"], "resolver failed to restore genres"
    assert healed["genre_coverage"] > 0
    assert healed["personality"]["archetype"]


def test_obscurity_falls_back_to_listener_counts():
    """Spotify popularity is gone; listeners must stand in, and the basis
    must say so rather than implying a Spotify number."""
    payload = fx.payload(
        long_term=[{"id": "1", "name": "Beach House", "images": []}],
        medium_term=[{"id": "1", "name": "Beach House", "images": []}],
        short_term=[],
        saved_tracks=[],
        recently_played=[],
        followed=[],
    )
    payload["artist_details"] = {}

    summary = build_summary(
        payload,
        resolved_genres={
            "beach house": {"genres": ["dream pop"], "listeners": 5_000_000}
        },
    )
    assert summary["obscurity"]["basis"] == "listener counts"
    assert summary["obscurity"]["mean_popularity"] is not None


def test_obscurity_admits_when_it_cannot_be_computed():
    payload = fx.payload(
        long_term=[{"id": "1", "name": "Nobody", "images": []}],
        medium_term=[], short_term=[], saved_tracks=[],
        recently_played=[], followed=[],
    )
    payload["artist_details"] = {}
    summary = build_summary(payload)
    assert summary["obscurity"]["basis"] == "unavailable"
    assert summary["obscurity"]["mean_popularity"] is None


def test_coverage_measures_top_artists_not_every_credit():
    """Hundreds of unresolved featured artists must not bury a good
    result — coverage is about the ranked lists that carry the signal."""
    payload = fx.payload(saved_tracks=[], recently_played=[], followed=[])
    summary = build_summary(payload)
    assert summary["genre_coverage"] == 1.0
