"""Tests for the Spotify GDPR export importer.

The Web API cannot supply listening history — recently-played is capped at
50 rows and playlist contents are 403. The data export is the only complete
source, and it ships in two different JSON shapes.
"""

import io
import json
import zipfile

import pytest

from services.history_import import (
    HistoryParseError,
    as_artist_records,
    parse_export,
    summarize,
)

# The older "account data" shape
BASIC = [
    {"endTime": "2024-03-01 21:14", "artistName": "Beach House",
     "trackName": "Space Song", "msPlayed": 320000},
    {"endTime": "2024-03-01 21:20", "artistName": "Slowdive",
     "trackName": "Alison", "msPlayed": 210000},
    {"endTime": "2024-03-01 21:21", "artistName": "Skipped Act",
     "trackName": "Nope", "msPlayed": 4000},   # under 30s → a skip
]

# The "extended streaming history" shape
EXTENDED = [
    {"ts": "2022-11-04T18:02:11Z",
     "master_metadata_album_artist_name": "Bicep",
     "master_metadata_track_name": "Glue", "ms_played": 280000},
    {"ts": "2023-06-21T08:31:00Z",
     "master_metadata_album_artist_name": "Beach House",
     "master_metadata_track_name": "Myth", "ms_played": 260000},
    {"ts": "2023-06-21T08:36:00Z",
     "master_metadata_album_artist_name": "Bicep",
     "master_metadata_track_name": "Apricots", "ms_played": 300000},
    # a podcast row — no artist metadata, must be ignored not crash
    {"ts": "2023-06-22T09:00:00Z", "episode_name": "Some Podcast",
     "ms_played": 900000},
]


def test_parses_the_basic_export_shape():
    rows = parse_export(json.dumps(BASIC).encode())
    assert len(rows) == 3
    assert rows[0]["artist"] == "Beach House"


def test_parses_the_extended_export_shape():
    rows = parse_export(json.dumps(EXTENDED).encode())
    assert len(rows) == 3          # podcast row dropped
    assert {r["artist"] for r in rows} == {"Bicep", "Beach House"}


def test_parses_a_whole_export_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("MyData/StreamingHistory_music_0.json", json.dumps(BASIC))
        z.writestr("MyData/Streaming_History_Audio_2023_1.json", json.dumps(EXTENDED))
        z.writestr("MyData/Userdata.json", json.dumps({"email": "x@y.z"}))
    rows = parse_export(buf.getvalue(), "my_spotify_data.zip")
    assert len(rows) == 6   # both history files, other files ignored


def test_zip_without_history_files_is_rejected_clearly():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("MyData/Userdata.json", json.dumps({"email": "x@y.z"}))
    with pytest.raises(HistoryParseError, match="streaming-history"):
        parse_export(buf.getvalue(), "data.zip")


def test_garbage_upload_is_rejected_clearly():
    with pytest.raises(HistoryParseError, match="valid JSON"):
        parse_export(b"this is not json", "notes.txt")


def test_short_plays_are_treated_as_skips():
    summary = summarize(parse_export(json.dumps(BASIC).encode()))
    assert summary["stats"]["plays_counted"] == 2
    assert summary["stats"]["plays_skipped"] == 1
    assert "Skipped Act" not in summary["artist_plays"]


def test_ranking_is_by_listening_time_not_play_count():
    """Whoever makes the shortest songs shouldn't win."""
    rows = parse_export(json.dumps([
        {"ts": "2024-01-01T00:00:00Z", "master_metadata_album_artist_name": "Shorty",
         "master_metadata_track_name": "a", "ms_played": 31000},
        {"ts": "2024-01-01T00:01:00Z", "master_metadata_album_artist_name": "Shorty",
         "master_metadata_track_name": "b", "ms_played": 31000},
        {"ts": "2024-01-01T00:02:00Z", "master_metadata_album_artist_name": "Epic",
         "master_metadata_track_name": "c", "ms_played": 600000},
    ]).encode())
    summary = summarize(rows)
    assert summary["artists_ranked"][0] == "Epic"      # fewer plays, more time
    assert summary["artist_plays"]["Shorty"] == 2


def test_summary_reports_real_span_and_totals():
    summary = summarize(parse_export(json.dumps(EXTENDED).encode()))
    stats = summary["stats"]
    assert stats["first_year"] == "2022"
    assert stats["last_year"] == "2023"
    assert stats["years_covered"] == 2
    assert stats["distinct_artists"] == 2
    assert stats["total_minutes"] > 0
    assert summary["by_year"]["2023"][0] in {"Bicep", "Beach House"}


def test_records_feed_the_existing_affinity_engine():
    summary = summarize(parse_export(json.dumps(EXTENDED).encode()))
    records = as_artist_records(summary)
    assert records[0]["name"] in {"Bicep", "Beach House"}
    assert records[0]["genres"] == []       # resolver fills these
    assert "minutes" in records[0]


def test_all_skips_is_an_honest_error():
    with pytest.raises(HistoryParseError, match="30 seconds"):
        summarize(parse_export(json.dumps([
            {"ts": "2024-01-01T00:00:00Z",
             "master_metadata_album_artist_name": "A",
             "master_metadata_track_name": "b", "ms_played": 500},
        ]).encode()))
