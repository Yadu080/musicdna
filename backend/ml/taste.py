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

ARCHETYPES: list[dict[str, Any]] = [
    {
        "name": "Nocturnal Cartographer",
        "tagline": "You map feelings other people can't name yet.",
        "when": lambda f: f["energy"] < .5 and f["acousticness"] < .55 and f["valence"] < .55,
    },
    {
        "name": "Solar Anthemist",
        "tagline": "Your queue is a stadium waiting to happen.",
        "when": lambda f: f["energy"] > .62 and f["valence"] > .6,
    },
    {
        "name": "Velvet Archivist",
        "tagline": "Warmth, craft, and rooms full of records.",
        "when": lambda f: f["acousticness"] > .6,
    },
    {
        "name": "Circuit Dreamer",
        "tagline": "You hear architecture in a kick drum.",
        "when": lambda f: f["danceability"] > .68 and f["acousticness"] < .3,
    },
    {
        "name": "Storm Chaser",
        "tagline": "Intensity isn't a mood — it's a home address.",
        "when": lambda f: f["intensity"] > .72,
    },
    {
        "name": "Golden Hour Romantic",
        "tagline": "Every song is about someone, including the instrumentals.",
        "when": lambda f: f["valence"] > .55 and f["energy"] < .6,
    },
    {
        "name": "Basement Scholar",
        "tagline": "Deep cuts first. Singles are for tourists.",
        "when": lambda f: f["intensity"] > .5 and f["valence"] < .52,
    },
    {
        "name": "Horizon Seeker",
        "tagline": "You listen the way other people travel.",
        "when": lambda f: True,  # fallback — always matches
    },
]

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
    matched = next(a for a in ARCHETYPES if a["when"](features))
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
        "archetype": matched["name"],
        "tagline": matched["tagline"],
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
