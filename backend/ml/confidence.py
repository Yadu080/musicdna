"""Every reading carries how much to trust it.

The failure this replaces
-------------------------
The dashboard used to print dead ends. Obscurity with no popularity data
rendered as `uncharted — Average popularity: — out of 100`. Drift with one
time range rendered as `not enough history`. Both are the same mistake:
the engine knew it was uncertain and expressed that by withholding the
number, which reads to a user as "this product is broken" rather than
"this needs more data".

A reading is now always three things: the best estimate available, how
confident the engine is in it, and — when confidence is low — the specific
thing that would raise it. A number with an honest error bar beats a blank
every time, and it is also the only version that is defensible in writing.

Confidence model
----------------
Sample-size confidence is `n / (n + enough)`: zero at no data, 0.5 at the
`enough` threshold, asymptotically 1. It is smooth, has no cliff edges a
user could notice by adding one artist, and needs no tuning per metric —
each caller just states what "enough" means for it.

Interval estimates use a seeded bootstrap, so the error bar on a profile
is identical every time that profile is recomputed. An error bar that
jittered between page loads would undermine the very thing it is for.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ml.determinism import quantize, rng

BOOTSTRAP_RESAMPLES = 400

def level_for(confidence: float) -> str:
    """Band a confidence for the UI.

    `none` is reserved for genuinely absent data. A thin-but-real reading
    is `low`, never `none` — the two mean different things to a reader and
    collapsing them is how "we measured this once" ends up looking
    identical to "we have never measured this".
    """
    if confidence <= 0.0:
        return "none"
    if confidence < 0.35:
        return "low"
    if confidence < 0.65:
        return "moderate"
    return "high"


def sufficiency(n: int, enough: int) -> float:
    """Smooth 0..1 confidence from a sample size."""
    if n <= 0 or enough <= 0:
        return 0.0
    return quantize(n / (n + enough))


@dataclass
class Reading:
    """A value plus everything needed to judge it."""

    value: float | None
    confidence: float
    n: int
    basis: str
    label: str = ""
    interval: tuple[float, float] | None = None
    needs: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def level(self) -> str:
        return level_for(self.confidence)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "value": self.value,
            "confidence": quantize(self.confidence, 3),
            "level": self.level,
            "n": self.n,
            "basis": self.basis,
        }
        if self.label:
            out["label"] = self.label
        if self.interval is not None:
            out["interval"] = [quantize(self.interval[0], 3), quantize(self.interval[1], 3)]
        if self.needs:
            out["needs"] = self.needs
        out.update(self.extra)
        return out


def bootstrap_interval(
    values: Sequence[float],
    statistic: Callable[[np.ndarray], float] = lambda a: float(np.mean(a)),
    *,
    stream: str = "bootstrap",
    resamples: int = BOOTSTRAP_RESAMPLES,
    level: float = 0.90,
) -> tuple[float, float] | None:
    """Percentile bootstrap interval, seeded by `stream`.

    Returns None below three observations: an interval from one or two
    points is arithmetic theatre, and showing one would be worse than
    showing none.
    """
    arr = np.asarray(values, dtype=np.float64)
    if arr.size < 3:
        return None
    gen = rng(f"ci:{stream}")
    draws = gen.integers(0, arr.size, size=(resamples, arr.size))
    stats = np.array([statistic(arr[row]) for row in draws])
    tail = (1.0 - level) / 2.0
    lo, hi = np.quantile(stats, [tail, 1.0 - tail])
    return (quantize(float(lo), 4), quantize(float(hi), 4))


# ─────────────────── readings for the headline metrics ───────────────────

OBSCURITY_ENOUGH = 20
DRIFT_ENOUGH = 8
BREADTH_ENOUGH = 15


def obscurity_reading(popularities: Sequence[float], basis: str) -> Reading:
    """How far from the charts someone lives, with an error bar.

    `popularities` are 0–100. Where they are missing entirely the reading
    is explicitly unknown — value None, confidence 0 — rather than a
    plausible-looking 0.5 that a reader would mistake for a measurement.
    """
    vals = [float(p) for p in popularities if p is not None]
    if not vals:
        return Reading(
            value=None, confidence=0.0, n=0, basis="unavailable",
            label="not measured yet",
            needs=(
                "No popularity signal for your artists yet. Connect Spotify "
                "or add a Last.fm API key so listener counts can be resolved."
            ),
            # Present-and-null rather than absent: a consumer should never
            # have to test for the key to find out the value is unknown.
            extra={"mean_popularity": None},
        )

    mean_pop = float(np.mean(vals))
    score = 1.0 - mean_pop / 100.0
    interval = bootstrap_interval(
        [1.0 - v / 100.0 for v in vals], stream=f"obscurity:{len(vals)}"
    )
    if score >= 0.62:
        label = "deep field"
    elif score >= 0.45:
        label = "off the main sequence"
    elif score >= 0.28:
        label = "bright but not blinding"
    else:
        label = "main sequence"

    conf = sufficiency(len(vals), OBSCURITY_ENOUGH)
    return Reading(
        value=quantize(score, 3),
        confidence=conf,
        n=len(vals),
        basis=basis,
        label=label,
        interval=interval,
        needs=(
            f"Based on {len(vals)} artists. Around {OBSCURITY_ENOUGH} gives a "
            "steady reading."
        ) if conf < 0.40 else None,
        extra={"mean_popularity": quantize(mean_pop, 1)},
    )


def drift_reading(long_term: dict[str, float], short_term: dict[str, float],
                  n_recent: int) -> Reading:
    """Movement between the all-time self and the recent self.

    When there is no recent data the reading is unknown *and says why* —
    the all-time picture is still valid and is shown beside it, instead of
    the whole panel collapsing to "not enough history".
    """
    if not long_term or not short_term:
        missing = "recent listening" if long_term else "all-time history"
        return Reading(
            value=None, confidence=0.0, n=n_recent, basis="single time range",
            label="no comparison yet",
            needs=(
                f"Drift compares your recent listening against your all-time "
                f"picture, and we only have one of the two ({missing} is "
                "missing). Keep listening and re-import in a few weeks."
            ),
        )

    keys = sorted(set(long_term) | set(short_term))
    a = np.array([long_term.get(k, 0.0) for k in keys])
    b = np.array([short_term.get(k, 0.0) for k in keys])
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return Reading(
            value=None, confidence=0.0, n=n_recent, basis="empty affinities",
            label="no comparison yet",
            needs="Neither time range produced genre weights to compare.",
        )

    score = float(1.0 - (a @ b) / (na * nb))
    if score >= 0.55:
        label = "reinventing"
    elif score >= 0.30:
        label = "drifting"
    elif score >= 0.12:
        label = "steady with new light"
    else:
        label = "anchored"

    conf = sufficiency(n_recent, DRIFT_ENOUGH)
    return Reading(
        value=quantize(score, 3),
        confidence=conf,
        n=n_recent,
        basis="long-term vs short-term genre affinity",
        label=label,
        needs=(
            f"Only {n_recent} recent artists to compare against. Spotify caps "
            "recently-played at 50; a data export gives the full history."
        ) if conf < 0.40 else None,
    )


def breadth_reading(weights: dict[str, float], n_artists: int,
                    value: float) -> Reading:
    """Adventurousness, with the sample size that produced it."""
    conf = sufficiency(n_artists, BREADTH_ENOUGH)
    live = sum(1 for w in weights.values() if w > 0)
    return Reading(
        value=quantize(value, 3),
        confidence=conf,
        n=n_artists,
        basis=f"normalized entropy over {live} active genres",
        label=(
            "wide open" if value >= 0.70
            else "exploratory" if value >= 0.45
            else "focused" if value >= 0.20
            else "singular"
        ),
        needs=(
            f"Measured over {n_artists} artists. More history sharpens this."
        ) if conf < 0.40 else None,
    )
