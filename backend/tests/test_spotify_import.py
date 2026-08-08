"""Tests for the Spotify genre mapper and the import aggregator.

These cover the logic that OAuth alone can't: does Spotify's real genre
vocabulary land in the right canonical buckets, and does a listening
history actually move the DNA?
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from fixtures import spotify as fx  # noqa: E402

from ml.spotify_map import coverage, genre_affinities, map_genre, normalize  # noqa: E402
from ml.taste import GENRES, obscurity, taste_drift  # noqa: E402
from services.spotify_import import build_summary  # noqa: E402


# --------------------------------------------------------------- mapping


@pytest.mark.parametrize(
    "spotify_genre,expected",
    [
        ("nu gaze", "shoegaze"),
        ("shoegaze", "shoegaze"),
        ("dream pop", "dream pop"),
        ("chillwave", "dream pop"),
        ("intelligent dance music", "electronic"),
        ("uk experimental electronic", "electronic"),
        ("future garage", "electronic"),
        ("belgian techno", "techno"),
        ("acid techno", "techno"),
        ("deep house", "house"),
        ("alternative hip hop", "hip-hop"),
        ("jazz rap", "hip-hop"),          # jazz+rap must resolve to hip-hop
        ("spiritual jazz", "jazz"),
        ("neo soul", "soul"),             # longer needle beats "soul"
        ("modern classical", "classical"),
        ("baroque pop", "pop"),           # explicit override, not classical
        ("german post-minimalism", "classical"),
        ("progressive metal", "metal"),
        ("hardcore punk", "punk"),
        ("post-punk", "punk"),
        ("indie pop", "pop"),
        ("indie rock", "indie rock"),
        ("oxford indie", "indie rock"),
        ("compositional ambient", "ambient"),
        ("americana", "folk"),
        ("alternative r&b", "r&b"),
    ],
)
def test_genre_mapping(spotify_genre, expected):
    result = map_genre(spotify_genre)
    assert result is not None, f"{spotify_genre!r} did not map at all"
    assert result[0] == expected


def test_unmappable_genre_returns_none():
    assert map_genre("escape room") is None
    assert map_genre("zzzzz") is None


def test_every_rule_targets_a_canonical_genre():
    from ml.spotify_map import RULES

    for needle, canonical, confidence in RULES:
        assert canonical in GENRES, f"{needle} -> unknown genre {canonical}"
        assert 0 < confidence <= 1.0


def test_affinities_rank_weighting():
    """The same artist must count for more at rank 1 than at rank 5."""
    filler = [fx.artist(f"Mid{i}", ["folk"], 50) for i in range(4)]
    techno = fx.artist("Techno Act", ["techno"], 50)

    ranked_first = genre_affinities([techno, *filler])
    ranked_last = genre_affinities([*filler, techno])

    assert ranked_first["techno"] > ranked_last["techno"]
    # and the folk block correspondingly gains when it moves up
    assert ranked_last["folk"] > ranked_first["folk"]


def test_affinities_split_across_multi_genre_artists():
    """A 3-genre artist shouldn't outvote a focused one 3-to-1."""
    focused = genre_affinities([fx.artist("A", ["techno"], 50)])
    spread = genre_affinities([fx.artist("B", ["techno", "house", "ambient"], 50)])
    assert focused["techno"] > spread["techno"]


def test_coverage_metric():
    assert coverage(fx.MEDIUM_TERM) == 1.0
    assert coverage([fx.artist("X", ["escape room"], 10)]) == 0.0
    assert coverage([]) == 0.0


# ------------------------------------------------------------- aggregate


@pytest.fixture(scope="module")
def summary():
    return build_summary(fx.payload())


def test_summary_identifies_dominant_genres(summary):
    top = [g["genre"] for g in summary["genre_affinities"]]
    # The fixture listener is ambient/electronic/dream-pop leaning
    assert top[0] in {"ambient", "electronic", "dream pop", "shoegaze"}
    assert "electronic" in top
    assert sum(g["weight"] for g in summary["genre_affinities"]) <= 1.001


def test_summary_produces_full_dna(summary):
    dna = summary["personality"]
    assert dna["archetype"]
    assert dna["tagline"]
    assert "discovery" in dna["traits"]  # obscurity feeds a real trait
    assert len(summary["taste_vector"]) == len(GENRES) + 6
    assert all(0 <= v <= 1 for v in summary["audio_features"].values())


def test_low_energy_library_reads_as_low_energy(summary):
    """Ambient + dream pop must not come out as a stadium profile."""
    assert summary["audio_features"]["energy"] < 0.6
    assert summary["audio_features"]["acousticness"] < 0.6


def test_obscurity_reading(summary):
    obs = summary["obscurity"]
    assert 0 <= obs["score"] <= 1
    assert obs["label"]
    # fixture popularity averages ~55 -> score ~0.45
    assert 0.3 < obs["score"] < 0.6


def test_obscurity_extremes():
    assert obscurity([95, 98, 92])["label"] == "main sequence"
    assert obscurity([10, 5, 12])["label"] == "deep field"
    assert obscurity([])["mean_popularity"] is None


def test_drift_detects_movement(summary):
    """Fixture history moves from shoegaze/dream-pop to techno/house."""
    drift = summary["drift"]
    assert drift["score"] > 0.1
    assert drift["label"] in {"drifting", "reinventing", "steady with new light"}
    assert drift["emerging"]


def test_drift_is_zero_for_identical_history():
    same = normalize(genre_affinities(fx.MEDIUM_TERM))
    assert taste_drift(same, same)["score"] == pytest.approx(0.0, abs=1e-6)
    assert taste_drift(same, same)["label"] == "anchored"


def test_drift_handles_empty_history():
    assert taste_drift({}, {})["label"] == "not enough history"


def test_eras_are_ordered_oldest_first(summary):
    ranges = [e["range"] for e in summary["eras"]]
    assert ranges == ["long_term", "medium_term", "short_term"]
    assert all(e["note"] for e in summary["eras"])
    assert summary["timeline"][0]["era"] == "The foundation"


def test_playlist_naming_style_is_read(summary):
    read = summary["playlist_read"]
    assert read["count"] == len(fx.PLAYLISTS)
    assert read["naming_style"] == "lowercase intimacy"
    assert read["dominant_emotion"]


def test_top_artists_carry_display_fields(summary):
    first = summary["top_artists"][0]
    assert first["name"]
    assert first["image"]  # smallest image >=160px chosen
    assert "160" in first["image"] or "320" in first["image"]
    assert first["url"]


def test_favorites_feed_the_profile(summary):
    assert len(summary["favorite_artists"]) > 0
    assert all(g in GENRES for g in summary["favorite_genres"])


def test_counts_deduplicate_across_ranges(summary):
    # Beach House, Slowdive, Four Tet, Boards of Canada, Bicep repeat
    total_rows = len(fx.LONG_TERM) + len(fx.MEDIUM_TERM) + len(fx.SHORT_TERM)
    assert summary["counts"]["artists"] < total_rows
    assert summary["counts"]["playlists"] == len(fx.PLAYLISTS)


def test_empty_playlists_do_not_break_import():
    result = build_summary(fx.payload(playlists=[]))
    assert result["playlist_read"]["count"] == 0
    assert result["personality"]["archetype"]


def test_unmappable_library_degrades_gracefully():
    """Every artist tagged with genres we don't know must not crash."""
    weird = [fx.artist(f"X{i}", ["escape room", "vapor twitch"], 30) for i in range(5)]
    result = build_summary(
        fx.payload(
            weird, weird, weird, saved_tracks=[], followed=[], recently_played=[]
        )
    )
    assert result["genre_affinities"] == []
    assert result["genre_coverage"] == 0.0
    assert result["personality"]["archetype"]  # still produces a DNA
    assert result["audio_features"]["energy"] == 0.5  # neutral prior


def test_free_text_shifts_the_vector():
    neutral = build_summary(fx.payload())
    bleak = build_summary(fx.payload(), free_text="alone, empty, cold, tears, gone")
    assert neutral["taste_vector"] != bleak["taste_vector"]
    assert bleak["personality"]["dominant_emotion"] == "melancholy"


def test_palette_is_empty_without_images(summary):
    assert summary["palette"] == []


def test_palette_from_real_image_bytes():
    """The CV rail must actually run on downloaded artwork."""
    import io

    from PIL import Image

    images = []
    for color in [(180, 40, 30), (30, 60, 140)]:
        buf = io.BytesIO()
        Image.new("RGB", (200, 200), color).save(buf, format="PNG")
        images.append(buf.getvalue())

    result = build_summary(fx.payload(), images=images)
    assert len(result["palette"]) >= 2
    assert all(s["hex"].startswith("#") for s in result["palette"])


def test_breadth_distinguishes_focus_from_spread():
    """A raw genre count saturates; entropy must not."""
    from ml.taste import breadth

    focused = {"ambient": 0.9, "techno": 0.03, "folk": 0.03, "pop": 0.04}
    spread = {"ambient": 0.25, "techno": 0.25, "folk": 0.25, "pop": 0.25}

    assert breadth(focused, []) < breadth(spread, [])
    assert breadth({"ambient": 1.0}, []) == 0.0
    # falls back to the count heuristic when no weights exist
    assert breadth(None, ["a", "b", "c"]) == 0.5


def test_adventurousness_is_not_saturated(summary):
    assert summary["personality"]["traits"]["adventurousness"] < 1.0


# ------------------------------------------------- multi-source coverage


def test_sources_are_all_reported(summary):
    """The UI shows what was read; every source must be counted."""
    s = summary["sources"]
    for key in (
        "top_artists", "top_tracks", "saved_tracks",
        "followed_artists", "recently_played", "playlists",
    ):
        assert key in s
    assert s["saved_tracks"] > 0
    assert s["followed_artists"] > 0
    assert s["top_tracks"] > 0


def test_saved_library_moves_the_affinities():
    """Saved tracks must actually change the DNA, not just be counted."""
    without = build_summary(fx.payload(saved_tracks=[], recently_played=[]))
    with_saved = build_summary(fx.payload())
    assert without["genre_affinities"] != with_saved["genre_affinities"]


def test_followed_artists_contribute_genres():
    base = build_summary(fx.payload(followed=[]))
    followed = build_summary(fx.payload())
    assert followed["sources"]["followed_artists"] > 0
    assert base["sources"]["followed_artists"] == 0
    assert followed["counts"]["artists"] > base["counts"]["artists"]


def test_track_artists_resolve_genres_via_lookup():
    """Track objects carry no genres — the batch /artists lookup is what
    turns a saved library into usable signal."""
    from services.spotify_import import artists_from_tracks

    lookup = {
        "beach-house": fx.artist(
            "Beach House", ["dream pop", "shoegaze"], 68, "beach-house"
        )
    }
    resolved = artists_from_tracks(
        [fx.track("Space Song", "Beach House", "Depression Cherry", "beach-house")],
        lookup,
    )
    assert resolved[0]["genres"] == ["dream pop", "shoegaze"]

    # and without a lookup entry it degrades to a genre-less artist
    bare = artists_from_tracks(
        [fx.track("Unknown", "Nobody", "Nowhere", "nobody")], {}
    )
    assert bare[0]["genres"] == []


def test_top_tracks_now_span_all_three_ranges(summary):
    """The old import only read medium_term tracks."""
    assert summary["sources"]["top_tracks"] > len(fx.TRACKS)


def test_legacy_payload_shape_still_works():
    """Older recorded payloads (flat track list, no new sources) must not
    crash the importer."""
    legacy = {
        "me": {"id": "x", "display_name": "X"},
        "artists": {"long_term": fx.LONG_TERM, "medium_term": fx.MEDIUM_TERM,
                    "short_term": fx.SHORT_TERM},
        "tracks": fx.TRACKS,
        "playlists": fx.PLAYLISTS,
    }
    result = build_summary(legacy)
    assert result["personality"]["archetype"]
    assert result["sources"]["saved_tracks"] == 0
