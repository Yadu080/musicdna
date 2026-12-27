"""Grow the recommendation catalogue from what people actually import.

The problem this solves
-----------------------
The galaxy shipped with 118 hand-seeded artists, and the recommender drew
exclusively from them. Import a real Spotify account and the profile was
built from *your* artists, but the recommendations came from the seed —
so an account whose top artists were Lana Del Rey, Dua Lipa, ABBA and
Shashwat Sachdev got recommended Stars of the Lid and Aphex Twin, and the
galaxy was a constellation of strangers.

Ingestion closes that loop. Every artist an import touches, once it has at
least one canonical genre, becomes a catalogue row: positioned by the same
deterministic geometry as the seed, embedded in the same 22-dimensional
taste space, and linked into the same constellation graph. The catalogue
grows toward its users, recommendations come from a pool that contains
people like them, and the offline benchmark gains a real-listener cohort
it can actually evaluate.

Identity and merging
--------------------
Artist ids are `artist-<sha256(name)[:12]>`, the same formula the seed
uses, so an imported "Dua Lipa" *is* the seeded "Dua Lipa" rather than a
duplicate beside it. Updates only ever add information: a row never loses
genres it already had, and a known popularity is never overwritten with an
unknown one. An import with thin data therefore cannot degrade a row that
an earlier, richer import or the seed already filled in.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Artist, ArtistRelation
from ml.determinism import rank
from ml.layout import all_centroids, artist_color, artist_position
from ml.taste import GENRES, TASTE_DIM, features_from_weights, taste_vector
from ml.vector_store.store import get_store

logger = logging.getLogger(__name__)

# Each newly ingested artist is wired to this many nearest same-genre
# neighbours. Two keeps the constellation readable; more turns the galaxy
# into a hairball at 500+ stars.
EDGES_PER_ARTIST = 2

# Ingestion is capped per import so one enormous library cannot stall a
# request. The cap is well above what the Spotify Web API will return.
MAX_PER_IMPORT = 1200


def artist_id(name: str) -> str:
    """Stable id from the display name — identical to the seed's formula."""
    return "artist-" + hashlib.sha256(name.encode()).hexdigest()[:12]


def _canonical(genres: Iterable[str]) -> list[str]:
    """Keep only genres the taste space knows, order-stable and deduped."""
    seen: list[str] = []
    for g in genres:
        key = (g or "").strip().lower()
        if key in GENRES and key not in seen:
            seen.append(key)
    return seen


def ingest_artists(
    db: Session,
    entries: Iterable[Mapping[str, Any]],
    *,
    source: str = "import",
    commit: bool = True,
) -> dict[str, Any]:
    """Upsert artists into the catalogue. Returns a short ingestion report.

    `entries` are mappings with `name`, `genres` and optionally
    `popularity` — the shape the Spotify import already produces.

    Deliberately tolerant: an entry with no canonical genre is skipped
    rather than guessed at, because an artist with no genre cannot be
    placed in the galaxy or embedded in the taste space, and inventing one
    would corrupt both. Skips are counted and returned so the caller can
    surface "we couldn't place 12 of your artists" instead of silently
    dropping them.
    """
    centroids = all_centroids()
    store = get_store("artists", dim=TASTE_DIM)

    # One query for everything already present, rather than one per artist.
    existing: dict[str, Artist] = {
        a.id: a for a in db.execute(select(Artist)).scalars()
    }

    added: list[Artist] = []
    updated = 0
    skipped_no_genre = 0
    seen: set[str] = set()
    # Accumulated and written in one batch. Per-artist upserts would
    # reallocate the matrix and rewrite the index file once per artist —
    # quadratic, and the dominant cost of a large import.
    vectors: dict[str, list[float]] = {}

    for entry in list(entries)[:MAX_PER_IMPORT]:
        name = (entry.get("name") or "").strip()
        if not name:
            continue
        genres = _canonical(entry.get("genres") or ())
        if not genres:
            skipped_no_genre += 1
            continue

        aid = artist_id(name)
        if aid in seen:
            continue
        seen.add(aid)

        raw_pop = entry.get("popularity")
        # Spotify sends 0–100; the catalogue stores 0–1. Values already in
        # 0–1 (the resolver's own scale) are passed through untouched.
        popularity = None
        if isinstance(raw_pop, (int, float)) and raw_pop > 0:
            popularity = float(raw_pop) / 100.0 if raw_pop > 1 else float(raw_pop)

        row = existing.get(aid)
        if row is not None:
            merged = row.genres or []
            merged = merged + [g for g in genres if g not in merged]
            changed = False
            if merged != (row.genres or []):
                row.genres = merged
                row.position = artist_position(name, merged, centroids)
                changed = True
            # Never replace a known popularity with a weaker signal.
            if popularity is not None and popularity > float(row.popularity or 0.0):
                row.popularity = popularity
                changed = True
            if changed:
                row.color = artist_color(row.genres, float(row.popularity or 0.0))
                weights = {g: 1.0 for g in row.genres}
                vectors[aid] = taste_vector(
                    [], features_from_weights(weights), weights=weights
                )
                updated += 1
            continue

        weights = {g: 1.0 for g in genres}
        pop = popularity if popularity is not None else 0.35
        row = Artist(
            id=aid,
            name=name,
            genres=genres,
            popularity=pop,
            color=artist_color(genres, pop),
            position=artist_position(name, genres, centroids),
        )
        db.add(row)
        existing[aid] = row
        added.append(row)
        vectors[aid] = taste_vector(
            [], features_from_weights(weights), weights=weights
        )

    store.upsert_many(vectors)
    _link(db, added, existing)

    if commit:
        db.commit()

    report = {
        "added": len(added),
        "updated": updated,
        "skipped_no_genre": skipped_no_genre,
        "catalogue_size": len(existing),
        "source": source,
    }
    logger.info("catalogue ingest: %s", report)
    return report


def _link(db: Session, added: list[Artist], existing: Mapping[str, Artist]) -> None:
    """Wire each new artist to its nearest same-genre neighbours.

    Only new artists get edges, so ingestion stays linear in the number
    added rather than quadratic in catalogue size. Edges are stored once,
    undirected, with the lexicographically smaller id first — the same
    convention the seed uses, so the two sets of edges are compatible.
    """
    if not added:
        return

    by_genre: dict[str, list[Artist]] = {}
    for a in existing.values():
        for g in a.genres or ():
            by_genre.setdefault(g, []).append(a)

    have: set[tuple[str, str]] = {
        (e.from_id, e.to_id)
        for e in db.execute(select(ArtistRelation)).scalars()
    }

    for a in added:
        pos = np.asarray(a.position, dtype=np.float64)
        siblings = [
            s for g in (a.genres or ()) for s in by_genre.get(g, []) if s.id != a.id
        ]
        if not siblings:
            continue
        nearest = rank(
            {s.id: s for s in siblings}.values(),
            lambda s: -float(np.linalg.norm(pos - np.asarray(s.position, dtype=np.float64))),
            lambda s: s.id,
        )[:EDGES_PER_ARTIST]
        for other in nearest:
            edge = (min(a.id, other.id), max(a.id, other.id))
            if edge not in have:
                have.add(edge)
                db.add(ArtistRelation(from_id=edge[0], to_id=edge[1], weight=1.0))
