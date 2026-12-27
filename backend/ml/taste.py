"""The Music DNA engine: genre priors → audio-feature profile → taste
vector → personality archetype. Pure NumPy; deterministic; explainable."""

import math
from typing import Any

import numpy as np

# Canonical genre space. Order matters — it defines taste-vector dims 0-15.
GENRES: list[str] = [
    "indie rock", "dream pop", "electronic", "techno", "hip-hop", "jazz",
    "classical", "metal", "folk", "r&b", "pop", "ambient", "punk",
    "soul", "house", "shoegaze",
]

# Per-genre audio-feature priors (energy, valence, danceability,
# acousticness, intensity, tempo) — all 0..1, tempo normalized to /200 bpm.
GENRE_PRIORS: dict[str, dict[str, float]] = {
    "indie rock":  {"energy": .62, "valence": .55, "danceability": .48, "acousticness": .38, "intensity": .55, "tempo": .62},
    "dream pop":   {"energy": .42, "valence": .48, "danceability": .40, "acousticness": .45, "intensity": .30, "tempo": .52},
    "electronic":  {"energy": .70, "valence": .58, "danceability": .72, "acousticness": .08, "intensity": .60, "tempo": .62},
    "techno":      {"energy": .82, "valence": .50, "danceability": .85, "acousticness": .03, "intensity": .75, "tempo": .65},
    "hip-hop":     {"energy": .68, "valence": .55, "danceability": .78, "acousticness": .15, "intensity": .65, "tempo": .47},
    "jazz":        {"energy": .45, "valence": .60, "danceability": .50, "acousticness": .80, "intensity": .40, "tempo": .55},
    "classical":   {"energy": .30, "valence": .50, "danceability": .15, "acousticness": .95, "intensity": .45, "tempo": .45},
    "metal":       {"energy": .92, "valence": .35, "danceability": .40, "acousticness": .05, "intensity": .95, "tempo": .70},
    "folk":        {"energy": .35, "valence": .58, "danceability": .35, "acousticness": .90, "intensity": .25, "tempo": .48},
    "r&b":         {"energy": .55, "valence": .60, "danceability": .70, "acousticness": .30, "intensity": .45, "tempo": .45},
    "pop":         {"energy": .68, "valence": .72, "danceability": .72, "acousticness": .20, "intensity": .50, "tempo": .58},
    "ambient":     {"energy": .18, "valence": .45, "danceability": .10, "acousticness": .55, "intensity": .15, "tempo": .35},
    "punk":        {"energy": .90, "valence": .48, "danceability": .50, "acousticness": .10, "intensity": .88, "tempo": .80},
    "soul":        {"energy": .52, "valence": .65, "danceability": .62, "acousticness": .50, "intensity": .42, "tempo": .45},
    "house":       {"energy": .75, "valence": .68, "danceability": .88, "acousticness": .05, "intensity": .60, "tempo": .62},
    "shoegaze":    {"energy": .60, "valence": .40, "danceability": .35, "acousticness": .25, "intensity": .62, "tempo": .55},
}

# OKLCH hue per genre — drives star colors in the galaxy.
GENRE_HUES: dict[str, float] = {
    "indie rock": 29, "dream pop": 320, "electronic": 200, "techno": 220,
    "hip-hop": 60, "jazz": 78, "classical": 95, "metal": 15, "folk": 120,
    "r&b": 345, "pop": 40, "ambient": 250, "punk": 5, "soul": 55,
    "house": 185, "shoegaze": 300,
}

FEATURES = ["energy", "valence", "danceability", "acousticness", "intensity", "tempo"]

# Archetype prototypes: a point in the 6-dimensional feature space, not a
# threshold rule.
#
# The first version was a first-match-wins cascade of `if` conditions —
# `energy < .5 and acousticness < .55 and valence < .55` and so on. Three
# problems with that. It was order-dependent, so the archetype listed
# first swallowed every profile that satisfied its (loose) condition. It
# gave no runner-up and no margin, so "obviously a Storm Chaser" and
# "barely edged out of Basement Scholar" rendered identically. And being
# a hard boundary, a profile could flip archetype on a hundredth of a
# point of valence.
#
# Nearest-prototype with a softmax fixes all three: assignment is a
# *distribution*, so the UI can show how strongly someone matches and what
# they nearly were, and the result moves smoothly as the profile moves.
ARCHETYPES: list[dict[str, Any]] = [
    {
        "name": "Nocturnal Cartographer",
        "tagline": "You map feelings other people can't name yet.",
        "prototype": {"energy": .35, "valence": .42, "danceability": .40,
                      "acousticness": .30, "intensity": .40, "tempo": .48},
    },
    {
        "name": "Solar Anthemist",
        "tagline": "Your queue is a stadium waiting to happen.",
        "prototype": {"energy": .78, "valence": .76, "danceability": .72,
                      "acousticness": .18, "intensity": .55, "tempo": .62},
    },
    {
        "name": "Velvet Archivist",
        "tagline": "Warmth, craft, and rooms full of records.",
        "prototype": {"energy": .40, "valence": .60, "danceability": .42,
                      "acousticness": .82, "intensity": .35, "tempo": .50},
    },
    {
        "name": "Circuit Dreamer",
        "tagline": "You hear architecture in a kick drum.",
        "prototype": {"energy": .74, "valence": .58, "danceability": .84,
                      "acousticness": .08, "intensity": .62, "tempo": .63},
    },
    {
        "name": "Storm Chaser",
        "tagline": "Intensity isn't a mood — it's a home address.",
        "prototype": {"energy": .90, "valence": .40, "danceability": .45,
                      "acousticness": .08, "intensity": .90, "tempo": .74},
    },
    {
        "name": "Golden Hour Romantic",
        "tagline": "Every song is about someone, including the instrumentals.",
        "prototype": {"energy": .45, "valence": .70, "danceability": .52,
                      "acousticness": .55, "intensity": .35, "tempo": .48},
    },
    {
        "name": "Basement Scholar",
        "tagline": "Deep cuts first. Singles are for tourists.",
        "prototype": {"energy": .58, "valence": .42, "danceability": .45,
                      "acousticness": .35, "intensity": .62, "tempo": .56},
    },
    {
        "name": "Horizon Seeker",
        "tagline": "You listen the way other people travel.",
        "prototype": {"energy": .55, "valence": .55, "danceability": .55,
                      "acousticness": .40, "intensity": .50, "tempo": .55},
    },
]

# Per-feature weight in the archetype distance. Tempo is derived from
# genre priors rather than measured, so it varies far less between real
# profiles than the others; left at full weight it contributes noise, not
# signal. Acousticness and intensity separate the archetypes most cleanly.
ARCHETYPE_WEIGHTS: dict[str, float] = {
    "energy": 1.0, "valence": 1.0, "danceability": 0.9,
    "acousticness": 1.1, "intensity": 1.1, "tempo": 0.4,
}

# Softmax temperature, chosen by sweep rather than by feel. At 0.085 a
# profile sitting exactly on a prototype reads 62% and a maximally
# ambiguous profile reads 32% — roughly a 2x separation, which is enough
# for the UI to distinguish "clearly this" from "could be anything"
# without ever claiming a certainty the 6-feature space cannot support.
# 0.14 flattened the peak to 41% (nothing looks confident); 0.06 pushed it
# to 78% (overclaiming from six numbers).
ARCHETYPE_TEMPERATURE = 0.085


def archetype_distribution(features: dict[str, float]) -> list[dict[str, Any]]:
    """Softmax over negative weighted distance to each prototype.

    Returns every archetype with its probability, ordered by probability
    then name — a total order, so the result never depends on dict
    iteration order. Deterministic: same features, same distribution.
    """
    w = np.array([ARCHETYPE_WEIGHTS[f] for f in FEATURES], dtype=np.float64)
    point = np.array([features.get(f, 0.5) for f in FEATURES], dtype=np.float64)
    dists = np.array([
        float(np.sqrt((w * (point - np.array(
            [a["prototype"][f] for f in FEATURES], dtype=np.float64
        )) ** 2).sum() / w.sum()))
        for a in ARCHETYPES
    ])
    logits = -dists / ARCHETYPE_TEMPERATURE
    exp = np.exp(logits - logits.max())
    probs = exp / exp.sum()
    ranked = sorted(
        (
            {
                "name": a["name"],
                "tagline": a["tagline"],
                "probability": round(float(p), 4),
                "distance": round(float(d), 4),
            }
            for a, p, d in zip(ARCHETYPES, probs, dists)
        ),
        key=lambda r: (-r["probability"], r["name"]),
    )
    return ranked


TASTE_DIM = len(GENRES) + len(FEATURES)  # 22


def features_from_genres(genres: list[str], weights: list[float] | None = None) -> dict[str, float]:
    known = [g for g in genres if g in GENRE_PRIORS]
    if not known:
        return {f: 0.5 for f in FEATURES}
    w = np.asarray((weights or [1.0] * len(known))[: len(known)], dtype=np.float64)
    w = w / w.sum()
    out = {}
    for feat in FEATURES:
        out[feat] = round(float(sum(GENRE_PRIORS[g][feat] * wi for g, wi in zip(known, w))), 3)
    return out


def features_from_weights(weights: dict[str, float]) -> dict[str, float]:
    """Blend genre priors by real affinity weight rather than a flat set.
    A profile that is 60% ambient and 5% techno should not read the same
    as one that is 5% ambient and 60% techno."""
    known = {g: w for g, w in weights.items() if g in GENRE_PRIORS and w > 0}
    if not known:
        return {f: 0.5 for f in FEATURES}
    total = sum(known.values())
    return {
        feat: round(
            sum(GENRE_PRIORS[g][feat] * (w / total) for g, w in known.items()), 3
        )
        for feat in FEATURES
    }


def taste_vector(genres: list[str], audio_features: dict[str, float],
                 text_sentiment: float = 0.0,
                 weights: dict[str, float] | None = None) -> list[float]:
    gvec = np.zeros(len(GENRES), dtype=np.float64)
    if weights:
        for g, w in weights.items():
            if g in GENRES:
                gvec[GENRES.index(g)] = float(w)
    else:
        for g in genres:
            if g in GENRES:
                gvec[GENRES.index(g)] = 1.0
    if gvec.sum() > 0:
        gvec = gvec / np.linalg.norm(gvec)
    fvec = np.asarray([audio_features.get(f, 0.5) for f in FEATURES])
    # sentiment nudges valence so free text actually shows up in the vector
    fvec[1] = float(np.clip(fvec[1] + 0.15 * text_sentiment, 0, 1))
    vec = np.concatenate([gvec, fvec])
    return [round(float(x), 4) for x in vec]


def breadth(weights: dict[str, float] | None, genres: list[str]) -> float:
    """How widely taste is spread across the genre space.

    A raw genre count saturates instantly on an imported library — listing
    ten genres is easy, actually splitting your listening across them is
    not. When real affinity weights exist, use normalized Shannon entropy
    so 90%-ambient-plus-a-sprinkle reads as focused, not adventurous.
    """
    if weights:
        values = np.array([w for w in weights.values() if w > 0], dtype=np.float64)
        if values.size <= 1:
            return 0.0
        values = values / values.sum()
        entropy = float(-(values * np.log(values)).sum())
        return round(min(1.0, entropy / math.log(len(GENRES))), 2)
    return round(min(1.0, len(set(genres)) / 6), 2)


def personality(features: dict[str, float], genres: list[str],
                dominant_emotion: str | None = None,
                obscurity_score: float | None = None,
                weights: dict[str, float] | None = None) -> dict[str, Any]:
    """The DNA read: archetype, how strongly it fits, and what you nearly
    were. Every key the previous version returned is still here."""
    ranked = archetype_distribution(features)
    primary, runner_up = ranked[0], ranked[1]
    # Margin is a cleaner confidence than the raw probability: being 40%
    # one thing and 38% another is a coin flip, and should not render the
    # same as 40% versus 9%.
    margin = round(primary["probability"] - runner_up["probability"], 4)

    traits = {
        "adventurousness": breadth(weights, genres),
        "intensity": features["intensity"],
        "warmth": round((features["valence"] + features["acousticness"]) / 2, 2),
        "movement": features["danceability"],
        "introspection": round(1 - features["energy"] * 0.6 - features["valence"] * 0.4, 2),
    }
    if obscurity_score is not None:
        traits["discovery"] = round(obscurity_score, 2)

    return {
        "archetype": primary["name"],
        "tagline": primary["tagline"],
        "confidence": primary["probability"],
        "margin": margin,
        "runner_up": {
            "archetype": runner_up["name"],
            "tagline": runner_up["tagline"],
            "probability": runner_up["probability"],
        },
        "blend": [
            {"archetype": r["name"], "probability": r["probability"]}
            for r in ranked if r["probability"] >= 0.03
        ],
        "traits": traits,
        "dominant_emotion": dominant_emotion,
        "genre_breadth": len(set(g for g in genres if g in GENRES)),
    }


def obscurity(popularities: list[float]) -> dict[str, Any]:
    """Spotify popularity is 0-100. Invert it into a 'how far from the
    charts do you live' reading."""
    if not popularities:
        return {"score": 0.5, "label": "uncharted", "mean_popularity": None}
    mean_pop = float(np.mean(popularities))
    score = round(1 - mean_pop / 100, 3)
    if score >= 0.62:
        label = "deep field"
    elif score >= 0.45:
        label = "off the main sequence"
    elif score >= 0.28:
        label = "bright but not blinding"
    else:
        label = "main sequence"
    return {"score": score, "label": label, "mean_popularity": round(mean_pop, 1)}


def _affinity_vector(weights: dict[str, float]) -> np.ndarray:
    vec = np.zeros(len(GENRES), dtype=np.float64)
    for g, w in weights.items():
        if g in GENRES:
            vec[GENRES.index(g)] = float(w)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def taste_drift(long_term: dict[str, float],
                short_term: dict[str, float]) -> dict[str, Any]:
    """How far the recent self has moved from the all-time self."""
    a, b = _affinity_vector(long_term), _affinity_vector(short_term)
    if not a.any() or not b.any():
        return {"score": 0.0, "label": "not enough history", "emerging": [], "fading": []}
    drift = round(float(1 - a @ b), 3)
    if drift >= 0.55:
        label = "reinventing"
    elif drift >= 0.3:
        label = "drifting"
    elif drift >= 0.12:
        label = "steady with new light"
    else:
        label = "anchored"
    deltas = {
        g: round(short_term.get(g, 0.0) - long_term.get(g, 0.0), 4)
        for g in set(long_term) | set(short_term)
    }
    ranked = sorted(deltas.items(), key=lambda kv: -kv[1])
    return {
        "score": drift,
        "label": label,
        "emerging": [g for g, d in ranked[:3] if d > 0.02],
        "fading": [g for g, d in reversed(ranked[-3:]) if d < -0.02],
    }


def compatibility(vec_a: list[float], vec_b: list[float],
                  fav_a: set[str], fav_b: set[str]) -> dict[str, Any]:
    a, b = np.asarray(vec_a), np.asarray(vec_b)
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    cosine = float(a @ b / denom)
    union = fav_a | fav_b
    jaccard = len(fav_a & fav_b) / len(union) if union else 0.0
    score = round(100 * (0.7 * max(cosine, 0) + 0.3 * jaccard))
    shared = sorted(fav_a & fav_b)
    return {"score": score, "cosine": round(cosine, 3),
            "shared_favorites": shared[:10]}
