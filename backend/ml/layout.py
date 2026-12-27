"""Deterministic galaxy geometry.

Where a star sits is a pure function of the artist's name and genres, so
the same artist lands in the same place on every machine, every run, and
whether they arrived from the seed file or from somebody's Spotify import.
That matters more than it sounds: the galaxy is persisted, so a layout
that drifted between runs would quietly scatter a user's constellation
every time the catalogue grew.

Extracted from `database/seed.py` so that seeding and live ingestion share
one implementation rather than two that agree today and diverge later. The
hash formula is kept bit-for-bit identical to the original so positions
already written to the database stay put.
"""

from __future__ import annotations

import hashlib
import math

import numpy as np

from ml.taste import GENRE_HUES, GENRES


def rng_for(name: str) -> np.random.Generator:
    """Per-artist jitter stream, keyed by name.

    Deliberately not `ml.determinism.rng`: that derives from the root seed,
    and changing this formula would move every star already stored. This
    is a persisted layout, so it is frozen on purpose.
    """
    seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
    return np.random.default_rng(seed)


def genre_centroid(index: int, total: int) -> list[float]:
    """Spiral-arm placement: two arms, genres wind outward."""
    t = index / total
    arm = index % 2
    angle = t * math.pi * 3.0 + arm * math.pi
    radius = 10 + t * 17
    return [
        round(math.cos(angle) * radius, 2),
        round(math.sin(index * 2.1) * 2.5, 2),
        round(math.sin(angle) * radius, 2),
    ]


def all_centroids() -> dict[str, list[float]]:
    """The canonical centroid per genre — the same map `seed()` builds."""
    return {g: genre_centroid(i, len(GENRES)) for i, g in enumerate(GENRES)}


def artist_position(name: str, genres: list[str],
                    centroids: dict[str, list[float]]) -> list[float]:
    """Mean of the artist's genre centroids, plus name-keyed jitter."""
    known = [g for g in genres if g in centroids]
    if not known:
        known = list(centroids)[:1]
    base = np.mean([centroids[g] for g in known], axis=0)
    jitter = rng_for(name).normal(0, [2.6, 1.1, 2.6])
    return [round(float(v), 2) for v in base + jitter]


def artist_color(genres: list[str], popularity: float) -> str:
    """OKLCH, hue from the primary genre, lightness/chroma from popularity."""
    hue = GENRE_HUES.get(genres[0] if genres else "", 80)
    return f"oklch({0.72 + popularity * 0.16:.2f} {0.11 + popularity * 0.06:.2f} {hue:.0f})"
