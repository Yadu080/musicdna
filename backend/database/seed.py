"""Seed the galaxy: ~130 artists across 16 genres, positioned on spiral
arms, with constellation edges and taste-space embeddings. Deterministic —
re-running produces identical coordinates."""

import hashlib
import math

import numpy as np
from sqlalchemy.orm import Session

from database.models import Artist, ArtistRelation, Genre
from ml.taste import GENRE_HUES, GENRES, features_from_genres, taste_vector
from ml.vector_store.store import get_store, VectorStore

# name, genres, popularity 0..1
ARTISTS: list[tuple[str, list[str], float]] = [
    ("Arctic Monkeys", ["indie rock"], .95), ("The Strokes", ["indie rock"], .88),
    ("Radiohead", ["indie rock", "electronic"], .93), ("Interpol", ["indie rock"], .70),
    ("Arcade Fire", ["indie rock"], .78), ("The National", ["indie rock"], .74),
    ("Fontaines D.C.", ["indie rock", "punk"], .72), ("Big Thief", ["indie rock", "folk"], .68),
    ("Pixies", ["indie rock", "punk"], .76), ("Wilco", ["indie rock", "folk"], .60),
    ("Beach House", ["dream pop", "shoegaze"], .82), ("Cocteau Twins", ["dream pop", "shoegaze"], .74),
    ("Mazzy Star", ["dream pop"], .78), ("Cigarettes After Sex", ["dream pop"], .80),
    ("Alvvays", ["dream pop", "indie rock"], .66), ("Japanese Breakfast", ["dream pop", "indie rock"], .64),
    ("Slowdive", ["shoegaze", "dream pop"], .70), ("My Bloody Valentine", ["shoegaze"], .72),
    ("Ride", ["shoegaze"], .52), ("DIIV", ["shoegaze", "indie rock"], .58),
    ("Aphex Twin", ["electronic", "ambient"], .84), ("Boards of Canada", ["electronic", "ambient"], .72),
    ("Four Tet", ["electronic", "house"], .74), ("Caribou", ["electronic", "house"], .68),
    ("Jamie xx", ["electronic", "house"], .76), ("Bonobo", ["electronic", "ambient"], .70),
    ("Flying Lotus", ["electronic", "hip-hop"], .66), ("Bicep", ["electronic", "techno"], .70),
    ("Daft Punk", ["electronic", "house"], .95), ("Justice", ["electronic", "house"], .74),
    ("Charlotte de Witte", ["techno"], .68), ("Amelie Lens", ["techno"], .64),
    ("Ben Klock", ["techno"], .52), ("Nina Kraviz", ["techno"], .60),
    ("Jeff Mills", ["techno"], .50), ("Richie Hawtin", ["techno"], .54),
    ("Kendrick Lamar", ["hip-hop"], .98), ("MF DOOM", ["hip-hop"], .78),
    ("Tyler, the Creator", ["hip-hop"], .92), ("J Dilla", ["hip-hop", "jazz"], .70),
    ("OutKast", ["hip-hop"], .86), ("A Tribe Called Quest", ["hip-hop", "jazz"], .76),
    ("Run the Jewels", ["hip-hop"], .68), ("Little Simz", ["hip-hop"], .72),
    ("Denzel Curry", ["hip-hop"], .70), ("JPEGMAFIA", ["hip-hop", "punk"], .62),
    ("Miles Davis", ["jazz"], .90), ("John Coltrane", ["jazz"], .86),
    ("Kamasi Washington", ["jazz"], .68), ("Thelonious Monk", ["jazz"], .78),
    ("Alice Coltrane", ["jazz", "ambient"], .62), ("Charles Mingus", ["jazz"], .72),
    ("Bill Evans", ["jazz", "classical"], .74), ("Nubya Garcia", ["jazz"], .52),
    ("Philip Glass", ["classical", "ambient"], .76), ("Max Richter", ["classical", "ambient"], .74),
    ("Ludovico Einaudi", ["classical"], .80), ("Arvo Pärt", ["classical"], .64),
    ("Nils Frahm", ["classical", "electronic"], .66), ("Hania Rani", ["classical"], .56),
    ("Claude Debussy", ["classical"], .82), ("Erik Satie", ["classical"], .78),
    ("Black Sabbath", ["metal"], .88), ("Metallica", ["metal"], .94),
    ("Gojira", ["metal"], .70), ("Deftones", ["metal", "shoegaze"], .84),
    ("Tool", ["metal"], .82), ("Sleep Token", ["metal", "r&b"], .76),
    ("Mastodon", ["metal"], .64), ("Meshuggah", ["metal"], .58),
    ("Nick Drake", ["folk"], .74), ("Sufjan Stevens", ["folk", "indie rock"], .76),
    ("Fleet Foxes", ["folk", "indie rock"], .72), ("Joni Mitchell", ["folk", "jazz"], .84),
    ("Bon Iver", ["folk", "electronic"], .80), ("Iron & Wine", ["folk"], .60),
    ("José González", ["folk"], .62), ("Adrianne Lenker", ["folk"], .64),
    ("Frank Ocean", ["r&b", "hip-hop"], .95), ("SZA", ["r&b"], .93),
    ("Daniel Caesar", ["r&b"], .78), ("Solange", ["r&b", "soul"], .72),
    ("The Weeknd", ["r&b", "pop"], .96), ("Erykah Badu", ["r&b", "soul"], .78),
    ("D'Angelo", ["r&b", "soul"], .70), ("Steve Lacy", ["r&b", "indie rock"], .80),
    ("Dua Lipa", ["pop"], .93), ("Charli XCX", ["pop", "electronic"], .88),
    ("Lorde", ["pop", "indie rock"], .84), ("Billie Eilish", ["pop"], .95),
    ("Caroline Polachek", ["pop", "electronic"], .70), ("Rosalía", ["pop"], .82),
    ("Carly Rae Jepsen", ["pop"], .72), ("Troye Sivan", ["pop"], .74),
    ("Brian Eno", ["ambient"], .78), ("Stars of the Lid", ["ambient"], .52),
    ("Tim Hecker", ["ambient", "electronic"], .56), ("Grouper", ["ambient", "dream pop"], .54),
    ("William Basinski", ["ambient"], .50), ("Hiroshi Yoshimura", ["ambient"], .58),
    ("IDLES", ["punk"], .74), ("Turnstile", ["punk", "metal"], .76),
    ("Fugazi", ["punk"], .66), ("The Clash", ["punk"], .84),
    ("Viagra Boys", ["punk"], .60), ("Amyl and the Sniffers", ["punk"], .62),
    ("Aretha Franklin", ["soul"], .90), ("Otis Redding", ["soul"], .84),
    ("Sam Cooke", ["soul"], .80), ("Al Green", ["soul"], .76),
    ("Curtis Mayfield", ["soul"], .72), ("Leon Bridges", ["soul", "r&b"], .66),
    ("Disclosure", ["house", "electronic"], .78), ("Kaytranada", ["house", "r&b"], .80),
    ("Peggy Gou", ["house"], .72), ("Fred again..", ["house", "electronic"], .88),
    ("Honey Dijon", ["house"], .58), ("Mall Grab", ["house"], .54),
]


def _rng_for(name: str) -> np.random.Generator:
    seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
    return np.random.default_rng(seed)


def genre_centroid(index: int, total: int) -> list[float]:
    """Spiral-arm placement: two arms, genres wind outward."""
    t = index / total
    arm = index % 2
    angle = t * math.pi * 3.0 + arm * math.pi
    radius = 10 + t * 17
    x = math.cos(angle) * radius
    z = math.sin(angle) * radius
    y = math.sin(index * 2.1) * 2.5
    return [round(x, 2), round(y, 2), round(z, 2)]


def artist_position(name: str, genres: list[str], centroids: dict[str, list[float]]) -> list[float]:
    known = [g for g in genres if g in centroids]
    if not known:
        known = list(centroids)[:1]
    base = np.mean([centroids[g] for g in known], axis=0)
    rng = _rng_for(name)
    jitter = rng.normal(0, [2.6, 1.1, 2.6])
    return [round(float(v), 2) for v in base + jitter]


def artist_color(genres: list[str], popularity: float) -> str:
    hue = GENRE_HUES.get(genres[0], 80)
    light = 0.72 + popularity * 0.16
    chroma = 0.11 + popularity * 0.06
    return f"oklch({light:.2f} {chroma:.2f} {hue:.0f})"


def seed(db: Session) -> None:
    if db.query(Artist).count() > 0:
        return

    centroids: dict[str, list[float]] = {}
    for i, gname in enumerate(GENRES):
        centroids[gname] = genre_centroid(i, len(GENRES))
        db.add(Genre(id=f"genre-{i}", name=gname, position=centroids[gname]))

    store: VectorStore = get_store("artists", dim=22)
    artist_ids: dict[str, str] = {}
    by_genre: dict[str, list[tuple[str, list[float]]]] = {g: [] for g in GENRES}

    for name, genres, pop in ARTISTS:
        aid = "artist-" + hashlib.sha256(name.encode()).hexdigest()[:12]
        pos = artist_position(name, genres, centroids)
        db.add(
            Artist(
                id=aid, name=name, genres=genres, popularity=pop,
                color=artist_color(genres, pop), position=pos,
            )
        )
        artist_ids[name] = aid
        feats = features_from_genres(genres)
        store.upsert(aid, taste_vector(genres, feats))
        for g in genres:
            if g in by_genre:
                by_genre[g].append((aid, pos))

    # Constellation edges: within each genre, link each star to its two
    # nearest siblings (deduped, undirected stored once).
    edges: set[tuple[str, str]] = set()
    for g, members in by_genre.items():
        for aid, pos in members:
            dists = sorted(
                (
                    (float(np.linalg.norm(np.subtract(pos, p2))), other)
                    for other, p2 in members
                    if other != aid
                ),
            )[:2]
            for _, other in dists:
                edges.add((min(aid, other), max(aid, other)))

    for a, b in edges:
        db.add(ArtistRelation(from_id=a, to_id=b, weight=1.0))

    db.commit()
