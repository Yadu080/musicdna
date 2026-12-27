"""Offline evaluation metrics: accuracy, and the beyond-accuracy metrics
the music-recommendation literature keeps omitting.

A 2026 systematic review of audio-aware music recommendation found that
none of the surveyed systems reported catalogue coverage, APLT, ACLT or a
Gini index — so papers in this area demonstrate cold-start accuracy while
saying nothing about whether anyone outside the short head ever gets
recommended. Every one of those four is implemented here, alongside
Steck-style calibration, and the benchmark reports them next to the
accuracy numbers rather than in an appendix.

Conventions used throughout:

* A *recommendation list* `L_u` is an ordered list of item ids.
* *Relevant* items are a held-out set per user; graded relevance is not
  modelled, so DCG uses binary gains.
* The *short head* is the top 20% of the catalogue by observed interaction
  count, following Abdollahpouri et al. (2019); everything else is the
  *long tail* Γ. The split is computed from the training interactions
  only, never from the held-out set — otherwise the metric leaks.

Where the literature disagrees, the choice is stated in the function's own
docstring rather than hidden. Every metric is pure, deterministic, and
takes plain Python/NumPy, so it can be lifted out of this project and
reused to check someone else's numbers.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence

import numpy as np

from ml.determinism import quantize

# Smoothing for calibration. Steck (2018) blends the recommendation
# distribution toward the user's own so a genre the user likes but the list
# omits contributes a large-but-finite penalty instead of an infinite one.
CALIBRATION_ALPHA = 0.01

# Fraction of the catalogue, ranked by interactions, treated as short head.
SHORT_HEAD_FRACTION = 0.20


# ─────────────────────────── accuracy ───────────────────────────

def precision_at_k(recommended: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of the top-k that was actually held out for this user."""
    if k <= 0:
        return 0.0
    top = recommended[:k]
    if not top:
        return 0.0
    return quantize(sum(1 for i in top if i in relevant) / k)


def recall_at_k(recommended: Sequence[str], relevant: set[str], k: int) -> float:
    """Share of the held-out set that the top-k managed to surface."""
    if not relevant:
        return 0.0
    return quantize(sum(1 for i in recommended[:k] if i in relevant) / len(relevant))


def hit_rate_at_k(recommended: Sequence[str], relevant: set[str], k: int) -> float:
    """1.0 if the top-k contains anything relevant at all."""
    return 1.0 if any(i in relevant for i in recommended[:k]) else 0.0


def ndcg_at_k(recommended: Sequence[str], relevant: set[str], k: int) -> float:
    """Normalized discounted cumulative gain with binary gains.

    IDCG is computed against `min(|relevant|, k)` — the best list that
    could exist at this cutoff — so a user with two held-out items is not
    penalised for the eight slots that cannot possibly be filled.
    """
    if not relevant or k <= 0:
        return 0.0
    dcg = sum(
        1.0 / math.log2(rank + 2)
        for rank, item in enumerate(recommended[:k])
        if item in relevant
    )
    ideal = sum(1.0 / math.log2(rank + 2) for rank in range(min(len(relevant), k)))
    return quantize(dcg / ideal) if ideal > 0 else 0.0


def reciprocal_rank(recommended: Sequence[str], relevant: set[str]) -> float:
    """1/rank of the first relevant item; 0 if none appears."""
    for rank, item in enumerate(recommended, start=1):
        if item in relevant:
            return quantize(1.0 / rank)
    return 0.0


# ──────────────────── popularity / exposure ────────────────────

def short_head(interactions: Mapping[str, int | float],
               fraction: float = SHORT_HEAD_FRACTION) -> set[str]:
    """The top `fraction` of items by interaction count.

    Ties are broken by id so the boundary between head and tail is stable —
    otherwise two items with the same play count could swap sides between
    runs and silently move every long-tail metric.
    """
    if not interactions:
        return set()
    ordered = sorted(interactions.items(), key=lambda kv: (-float(kv[1]), kv[0]))
    cut = max(1, int(round(len(ordered) * fraction)))
    return {item for item, _ in ordered[:cut]}


def long_tail(catalogue: Sequence[str],
              interactions: Mapping[str, int | float]) -> set[str]:
    """Γ — everything in the catalogue that is not short head.

    Items with no interactions at all are long tail by definition, which is
    the point: they are exactly the ones a popularity-biased recommender
    will never surface.
    """
    return set(catalogue) - short_head(interactions)


def aplt(rec_lists: Sequence[Sequence[str]], tail: set[str]) -> float:
    """Average Percentage of Long Tail items (Abdollahpouri et al., 2019).

        APLT = (1/|U|) · Σ_u |L_u ∩ Γ| / |L_u|

    "How much of a typical list is long tail." Reported alongside ACLT
    because the two answer different questions and are routinely conflated.
    """
    shares = [
        sum(1 for i in lst if i in tail) / len(lst)
        for lst in rec_lists
        if lst
    ]
    return quantize(float(np.mean(shares))) if shares else 0.0


def aclt(rec_lists: Sequence[Sequence[str]], tail: set[str]) -> float:
    """Average Coverage of Long Tail items — *catalogue-side* exposure.

        ACLT = |(⋃_u L_u) ∩ Γ| / |Γ|

    The literature carries two readings of ACLT. The per-user sum,
    `(1/|U|) Σ_u Σ_{i∈L_u} 1(i ∈ Γ)`, is simply `k · APLT` for fixed-length
    lists and so adds nothing. This implementation uses the other reading —
    the share of the long tail that is exposed to *anyone* — because it is
    the one that distinguishes "every user gets the same 20 indie bands"
    from "the tail is genuinely being explored". The choice is stated here
    so a reader can convert if they need the other convention.
    """
    if not tail:
        return 0.0
    exposed = {i for lst in rec_lists for i in lst} & tail
    return quantize(len(exposed) / len(tail))


def catalogue_coverage(rec_lists: Sequence[Sequence[str]],
                       catalogue: Sequence[str]) -> float:
    """Share of the whole catalogue that appears in at least one list."""
    if not catalogue:
        return 0.0
    exposed = {i for lst in rec_lists for i in lst} & set(catalogue)
    return quantize(len(exposed) / len(set(catalogue)))


def gini(rec_lists: Sequence[Sequence[str]], catalogue: Sequence[str]) -> float:
    """Gini index of exposure across the catalogue. 0 = every item shown
    equally often, 1 = one item takes every slot.

    Items that are never recommended are included as zeros — leaving them
    out would flatter a recommender that ignores most of the catalogue,
    which is precisely the behaviour this metric exists to catch.
    """
    items = sorted(set(catalogue))
    if not items:
        return 0.0
    counts = Counter(i for lst in rec_lists for i in lst if i in set(items))
    x = np.sort(np.array([counts.get(i, 0) for i in items], dtype=np.float64))
    total = x.sum()
    if total == 0:
        return 0.0
    n = x.size
    index = np.arange(1, n + 1)
    return quantize(float((2.0 * (index * x).sum()) / (n * total) - (n + 1) / n))


def average_recommendation_popularity(
    rec_lists: Sequence[Sequence[str]],
    popularity: Mapping[str, float],
) -> float:
    """ARP — mean popularity of what gets recommended. Lower is less
    popularity-biased. Scale is whatever `popularity` uses (0..1 here)."""
    per_user = [
        float(np.mean([popularity.get(i, 0.0) for i in lst]))
        for lst in rec_lists
        if lst
    ]
    return quantize(float(np.mean(per_user))) if per_user else 0.0


def novelty(rec_lists: Sequence[Sequence[str]],
            interactions: Mapping[str, int | float]) -> float:
    """Mean self-information, −log2 p(i), of recommended items.

    p(i) is the item's share of all observed interactions. Higher means the
    list is made of things few people have heard. Unseen items are given
    the smallest observed share rather than zero, so novelty stays finite.
    """
    total = float(sum(float(v) for v in interactions.values()))
    if total <= 0:
        return 0.0
    observed = [float(v) for v in interactions.values() if float(v) > 0]
    floor = (min(observed) if observed else 1.0) / total
    scores: list[float] = []
    for lst in rec_lists:
        if not lst:
            continue
        scores.append(float(np.mean([
            -math.log2(max(float(interactions.get(i, 0.0)) / total, floor))
            for i in lst
        ])))
    return quantize(float(np.mean(scores))) if scores else 0.0


def intra_list_diversity(vectors: Sequence[Sequence[float]]) -> float:
    """Mean pairwise cosine *distance* inside one list. 0 = all identical.

    Vectors are normalized here rather than assumed normalized, so this can
    be handed raw taste vectors without a silent wrong answer.
    """
    if len(vectors) < 2:
        return 0.0
    m = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    m = m / norms
    sims = m @ m.T
    n = m.shape[0]
    upper = sims[np.triu_indices(n, k=1)]
    return quantize(float(1.0 - upper.mean()))


# ───────────────────────── calibration ─────────────────────────

def _distribution(weights: Mapping[str, float], keys: Sequence[str]) -> np.ndarray:
    v = np.array([max(float(weights.get(k, 0.0)), 0.0) for k in keys], dtype=np.float64)
    total = v.sum()
    return v / total if total > 0 else np.full(v.size, 1.0 / v.size)


def genre_distribution(items: Sequence[str],
                       item_genres: Mapping[str, Sequence[str]],
                       keys: Sequence[str]) -> dict[str, float]:
    """q(g) — the genre mix of a recommendation list.

    An item tagged with three genres contributes 1/3 to each, so a list of
    heavily-tagged items does not outvote a list of narrowly-tagged ones.
    """
    acc: dict[str, float] = {k: 0.0 for k in keys}
    for item in items:
        tags = [g for g in item_genres.get(item, ()) if g in acc]
        if not tags:
            continue
        share = 1.0 / len(tags)
        for g in tags:
            acc[g] += share
    total = sum(acc.values())
    if total > 0:
        acc = {g: v / total for g, v in acc.items()}
    return acc


def miscalibration_kl(user: Mapping[str, float], rec: Mapping[str, float],
                      keys: Sequence[str], alpha: float = CALIBRATION_ALPHA) -> float:
    """Steck's C(p, q): KL(p ‖ q̃) with q̃ = (1−α)q + αp.

    Lower is better — 0 means the list's genre mix matches the user's own.
    The α-blend is Steck's: without it, any genre the user listens to but
    the list omits sends KL to infinity, which makes the metric useless for
    ranking candidate lists.
    """
    p = _distribution(user, keys)
    q = _distribution(rec, keys)
    q_tilde = (1 - alpha) * q + alpha * p
    mask = p > 0
    return quantize(float(np.sum(p[mask] * np.log(p[mask] / q_tilde[mask]))))


def miscalibration_js(user: Mapping[str, float], rec: Mapping[str, float],
                      keys: Sequence[str]) -> float:
    """Jensen-Shannon divergence — symmetric and bounded to [0, 1] in bits.

    Reported next to KL because KL is unbounded and therefore hard to read
    as a headline number; JS is the one shown in the UI.
    """
    p = _distribution(user, keys)
    q = _distribution(rec, keys)
    m = 0.5 * (p + q)

    def _kl(a: np.ndarray, b: np.ndarray) -> float:
        mask = a > 0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))

    return quantize(max(0.0, 0.5 * _kl(p, m) + 0.5 * _kl(q, m)))


def calibration_score(user: Mapping[str, float], rec: Mapping[str, float],
                      keys: Sequence[str]) -> float:
    """1 − JS divergence: a 0..1 "how well does this match you" reading.

    This is the only calibration number shown to users. It is derived from
    JS rather than KL purely because it has to fit on a progress bar.
    """
    return quantize(1.0 - miscalibration_js(user, rec, keys))
