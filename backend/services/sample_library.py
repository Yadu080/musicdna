"""A synthetic Spotify library, in the exact shape the Web API returns.

Two jobs:
  1. Fixture data for the import tests.
  2. The sample-data preview on /import, so someone without Spotify
     credentials can still see what the import produces. Anything built
     from this is labelled as sample data in the UI — it is never written
     to a user profile.

Field names and nesting mirror GET /me, /me/top/artists, /me/top/tracks
and /me/playlists. Genre strings are real Spotify tags (it really does
emit "nu gaze" and "escape room"), which is the point: the mapper has to
survive the actual vocabulary.
"""

from typing import Any


def artist(
    name: str, genres: list[str], popularity: int, aid: str | None = None
) -> dict[str, Any]:
    return {
        "id": aid or name.lower().replace(" ", "-"),
        "name": name,
        "genres": genres,
        "popularity": popularity,
        "images": [
            {"url": f"https://i.scdn.co/image/{name[:4].lower()}-640", "width": 640, "height": 640},
            {"url": f"https://i.scdn.co/image/{name[:4].lower()}-320", "width": 320, "height": 320},
            {"url": f"https://i.scdn.co/image/{name[:4].lower()}-160", "width": 160, "height": 160},
        ],
        "external_urls": {"spotify": f"https://open.spotify.com/artist/{aid or name}"},
        "type": "artist",
    }


LONG_TERM = [
    artist("Beach House", ["dream pop", "shoegaze", "baltimore indie"], 68),
    artist("Slowdive", ["shoegaze", "nu gaze", "dream pop"], 61),
    artist("Cocteau Twins", ["dream pop", "ethereal wave", "shoegaze"], 58),
    artist("Radiohead", ["alternative rock", "art rock", "oxford indie"], 82),
    artist("Mazzy Star", ["dream pop", "paisley underground"], 66),
    artist("My Bloody Valentine", ["shoegaze", "noise pop"], 55),
    artist("Grouper", ["ambient", "drone", "experimental"], 41),
    artist("Sigur Ros", ["post-rock", "icelandic indie", "ambient"], 59),
]

MEDIUM_TERM = [
    artist("Boards of Canada", ["intelligent dance music", "ambient", "electronica"], 57),
    artist("Beach House", ["dream pop", "shoegaze", "baltimore indie"], 68),
    artist("Aphex Twin", ["intelligent dance music", "electronica", "ambient"], 62),
    artist("Tim Hecker", ["ambient", "drone", "compositional ambient"], 38),
    artist("Slowdive", ["shoegaze", "nu gaze", "dream pop"], 61),
    artist("Four Tet", ["electronica", "downtempo", "uk experimental electronic"], 60),
    artist("Burial", ["future garage", "dubstep", "uk bass"], 56),
    artist("Nils Frahm", ["neoclassical", "modern classical", "german post-minimalism"], 54),
    artist("Stars of the Lid", ["ambient", "drone"], 32),
    artist("Bicep", ["electronica", "techno", "belfast electronic"], 63),
]

SHORT_TERM = [
    artist("Bicep", ["electronica", "techno", "belfast electronic"], 63),
    artist("Charlotte de Witte", ["techno", "belgian techno", "acid techno"], 58),
    artist("Four Tet", ["electronica", "downtempo", "uk experimental electronic"], 60),
    artist("Bonobo", ["electronica", "downtempo", "trip hop"], 61),
    artist("Peggy Gou", ["deep house", "house", "korean electronic"], 59),
    artist("Boards of Canada", ["intelligent dance music", "ambient", "electronica"], 57),
]

TRACKS = [
    {
        "name": "Space Song",
        "artists": [{"name": "Beach House"}],
        "album": {"name": "Depression Cherry"},
    },
    {
        "name": "Roygbiv",
        "artists": [{"name": "Boards of Canada"}],
        "album": {"name": "Music Has the Right to Children"},
    },
    {
        "name": "Alison",
        "artists": [{"name": "Slowdive"}],
        "album": {"name": "Souvlaki"},
    },
]

PLAYLISTS = [
    {"name": "songs for the drive home"},
    {"name": "3am and the rain won't stop"},
    {"name": "quiet light"},
    {"name": "for when i miss the city"},
    {"name": "slow morning, no plans"},
    {"name": "hold on until spring"},
]


def payload(
    long_term: list | None = None,
    medium_term: list | None = None,
    short_term: list | None = None,
    playlists: list | None = None,
    saved_tracks: list | None = None,
    followed: list | None = None,
    recently_played: list | None = None,
) -> dict[str, Any]:
    """Every source is overridable so tests can isolate one at a time."""
    followed_artists = FOLLOWED if followed is None else followed
    ranges = [
        LONG_TERM if long_term is None else long_term,
        MEDIUM_TERM if medium_term is None else medium_term,
        SHORT_TERM if short_term is None else short_term,
    ]
    details = {
        a["id"]: a for group in [*ranges, followed_artists] for a in group
    }
    return {
        "me": {
            "id": "nova_listener",
            "display_name": "Nova",
            "followers": {"total": 42},
            "country": "GB",
        },
        "artists": {
            "long_term": LONG_TERM if long_term is None else long_term,
            "medium_term": MEDIUM_TERM if medium_term is None else medium_term,
            "short_term": SHORT_TERM if short_term is None else short_term,
        },
        "tracks": {
            "medium_term": TRACKS,
            "short_term": TRACKS[:2],
            "long_term": TRACKS,
        },
        "saved_tracks": SAVED_TRACKS if saved_tracks is None else saved_tracks,
        "recently_played": (
            RECENTLY_PLAYED if recently_played is None else recently_played
        ),
        "followed_artists": followed_artists,
        "playlists": PLAYLISTS if playlists is None else playlists,
        "artist_details": details,
    }


def track(name: str, artist_name: str, album: str, aid: str | None = None) -> dict[str, Any]:
    return {
        "name": name,
        "album": {"name": album},
        "artists": [{"id": aid or artist_name.lower().replace(" ", "-"),
                     "name": artist_name}],
    }


SAVED_TRACKS = [
    track("Space Song", "Beach House", "Depression Cherry"),
    track("Dayvan Cowboy", "Boards of Canada", "The Campfire Headphase"),
    track("Alison", "Slowdive", "Souvlaki"),
    track("Windowlicker", "Aphex Twin", "Windowlicker"),
    track("Glue", "Bicep", "Bicep"),
    track("Two Thousand and Seventeen", "Four Tet", "New Energy"),
    track("Archangel", "Burial", "Untrue"),
    track("Kerala", "Bonobo", "Migration"),
    track("Says", "Nils Frahm", "Spaces"),
    track("Teardrop", "Massive Attack", "Mezzanine", "massive-attack"),
]

RECENTLY_PLAYED = SAVED_TRACKS[:6]

FOLLOWED = [
    artist("Jamie xx", ["electronica", "uk dance"], 65),
    artist("Caribou", ["electronica", "indietronica"], 62),
    artist("Floating Points", ["electronica", "modern jazz"], 55),
]
