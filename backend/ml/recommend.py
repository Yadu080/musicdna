"""The recommender: relevance, then calibrated re-ranking, then an
explanation for every slot.

What changed and why
--------------------
The first version scored candidates as

    0.75·cosine + 0.15·popularity + 0.10·genre_overlap

Three things are wrong with that. The weights are invented and untestable.
The popularity term *adds* popularity bias on purpose, which is the single
most criticised failure mode in the recommender literature. And a single
linear score can only ever produce "more of the same" — if someone is 70%
ambient and 30% techno, the top 12 by similarity will be 12 ambient
artists, because every ambient artist outscores every techno one.

This version separates the two concerns the literature separates:

1. **Relevance** is pure cosine similarity in the 22-dimensional taste
   space. Nothing else. Popularity is not a relevance signal.
2. **Composition** is handled by greedy calibrated re-ranking, following
   Steck, *Calibrated Recommendations* (RecSys 2018). The list is built one
   slot at a time, maximising

       f(I) = (1−λ)·mean_rel(I) − λ·C_KL(p ‖ q(I)) + τ·tail_share(I)

   where p is the user's genre distribution, q(I) the list's, C_KL is
   Steck's α-smoothed KL divergence, and τ is an optional long-tail
   exposure bonus in the spirit of Abdollahpouri et al.'s personalised
   re-ranking.

λ = 0 reproduces plain similarity ranking, so the baseline is a special
case of the model rather than a separate code path — which is what makes
the ablation in the benchmark meaningful.

Everything here is pure: no database, no I/O, no global state. That is
what lets `ml/evaluate.py` run thousands of lists through it in seconds
and lets the tests pin exact outputs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ml.determinism import ENGINE_VERSION, l2_normalize, quantize, rank
from ml.metrics import (
    calibration_score,
    genre_distribution,
    miscalibration_kl,
)
from ml.taste import GENRES

# Defaults. λ=0.35 keeps the top slots recognisably "you" while letting a
# minority genre in by roughly the share you actually listen to it; τ=0.10
# nudges toward the tail without letting obscurity outrank fit. Both are
# exposed as parameters and both are swept in the benchmark, so these are
# starting points, not magic numbers.
DEFAULT_LAMBDA = 0.35
DEFAULT_TAIL_WEIGHT = 0.10

# How far down the similarity ranking the greedy re-ranker is allowed to
# look. Larger gives calibration more room; beyond ~8k the extra candidates
# are too far from the user to ever win a slot.
CANDIDATE_MULTIPLIER = 8
MIN_CANDIDATE_POOL = 60


@dataclass(frozen=True)
class Candidate:
    """One recommendable item, flattened out of whatever store it came
    from. Frozen so a candidate pool can be cached and shared safely."""

    id: str
    vector: tuple[float, ...]
    genres: tuple[str, ...]
    popularity: float = 0.0
    name: str = ""
    extra: tuple[tuple[str, Any], ...] = field(default=())


@dataclass(frozen=True)
class Recommendation:
    id: str
    name: str
    genres: tuple[str, ...]
    popularity: float
    similarity: float
    score: float
    rank: int
    long_tail: bool
    selected_for: str
    shared_genres: tuple[str, ...]
    extra: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "genres": list(self.genres),
            "popularity": self.popularity,
            "similarity": self.similarity,
            "score": self.score,
            "rank": self.rank,
            "long_tail": self.long_tail,
            "selected_for": self.selected_for,
            "shared_genres": list(self.shared_genres),
            "because": self.because,
            **self.extra,
        }

    @property
    def because(self) -> str:
        """A one-line reason, built from the real reason the slot was won
        rather than from a template chosen at render time."""
        shared = ", ".join(self.shared_genres[:2])
        if self.selected_for == "calibration":
            return (
                f"balances your mix — {shared} is under-represented so far"
                if shared else "balances the genre mix of your list"
            )
        if self.selected_for == "discovery":
            return (
                f"long tail, and still close to you on {shared}"
                if shared else "long tail, and close to your taste vector"
            )
        return (
            f"{int(round(self.similarity * 100))}% taste match on {shared}"
            if shared else f"{int(round(self.similarity * 100))}% taste match"
        )


def _relevance(user_vector: Sequence[float],
               candidates: Sequence[Candidate]) -> dict[str, float]:
    """Cosine similarity, candidate id → score. Pure relevance only."""
    if not candidates:
        return {}
    q = l2_normalize(user_vector)
    m = np.asarray([c.vector for c in candidates], dtype=np.float64)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    sims = (m / norms) @ q
    return {c.id: quantize(float(s)) for c, s in zip(candidates, sims)}


def _normalized(scores: Mapping[str, float]) -> dict[str, float]:
    """Min-max relevance onto [0, 1] so λ means the same thing regardless
    of how tightly the candidate pool clusters around the user."""
    if not scores:
        return {}
    values = np.fromiter(scores.values(), dtype=np.float64)
    lo, hi = float(values.min()), float(values.max())
    if hi - lo < 1e-12:
        return {k: 1.0 for k in scores}
    return {k: quantize((v - lo) / (hi - lo)) for k, v in scores.items()}


def recommend(
    user_vector: Sequence[float],
    user_genre_weights: Mapping[str, float],
    candidates: Sequence[Candidate],
    *,
    k: int = 12,
    lambda_calibration: float = DEFAULT_LAMBDA,
    tail_weight: float = DEFAULT_TAIL_WEIGHT,
    exclude: set[str] | None = None,
    long_tail_set: set[str] | None = None,
    genre_space: Sequence[str] = tuple(GENRES),
) -> list[Recommendation]:
    """Build a calibrated, explained top-k.

    `lambda_calibration` = 0 gives pure similarity ranking (the baseline).
    `tail_weight` = 0 disables the long-tail bonus. Both are clamped, so a
    caller passing nonsense gets a degraded list rather than an exception.

    Determinism: the candidate pool is cut by a total order (score, then
    id), and every greedy step breaks ties on id too. The same inputs give
    the same list on every machine.
    """
    exclude = exclude or set()
    tail = long_tail_set or set()
    lam = float(np.clip(lambda_calibration, 0.0, 1.0))
    tau = float(np.clip(tail_weight, 0.0, 1.0))

    pool = [c for c in candidates if c.id not in exclude]
    if not pool or k <= 0:
        return []

    relevance = _relevance(user_vector, pool)
    norm_rel = _normalized(relevance)

    # Trim to the candidates calibration could plausibly reach. Total order
    # on (−score, id) means the cut never depends on input ordering.
    pool_size = max(MIN_CANDIDATE_POOL, k * CANDIDATE_MULTIPLIER)
    pool = rank(pool, lambda c: norm_rel[c.id], lambda c: c.id)[:pool_size]

    item_genres = {c.id: tuple(g for g in c.genres if g in set(genre_space)) for c in pool}
    by_id = {c.id: c for c in pool}
    by_pop = {c.id: float(np.clip(c.popularity, 0.0, 1.0)) for c in pool}
    keys = list(genre_space)

    chosen: list[str] = []
    reasons: dict[str, str] = {}

    for _ in range(min(k, len(pool))):
        best_id: str | None = None
        best_obj = -np.inf
        best_parts: tuple[float, float, float] = (0.0, 0.0, 0.0)

        for cand in pool:
            if cand.id in chosen:
                continue
            trial = chosen + [cand.id]

            rel_term = float(np.mean([norm_rel[i] for i in trial]))
            q = genre_distribution(trial, item_genres, keys)
            cal_term = miscalibration_kl(user_genre_weights, q, keys)
            # Continuous novelty, not long-tail set membership.
            #
            # The obvious formulation is "what fraction of the list is in
            # the long tail". It is also inert in the common case: when
            # the short head is a small slice of mainstream pop and the
            # listener's genres sit entirely outside it, *every* candidate
            # is long tail, the term is 1.0 for every possible list, and
            # it drops out of the argmax. The control looks wired up and
            # does nothing — which is worse than not having it.
            # Mean inverse popularity always varies, is interpretable as
            # "lean away from the famous", and degrades to roughly the
            # same ordering when a genuine head/tail split does exist.
            # The discrete set is still used for APLT/ACLT, which have
            # published definitions worth matching exactly.
            tail_term = 1.0 - float(np.mean([by_pop.get(i, 0.0) for i in trial]))

            objective = (1 - lam) * rel_term - lam * cal_term + tau * tail_term

            # Tie-break on id keeps the greedy step a total order.
            key = (quantize(objective), cand.id)
            best_key = (quantize(best_obj), best_id or "\uffff")
            if best_id is None or key > best_key:
                best_id, best_obj = cand.id, objective
                best_parts = (rel_term, cal_term, tail_term)

        if best_id is None:
            break

        # Attribute the slot to the term that actually won it.
        #
        # The honest way to ask "why this one?" is counterfactual: compare
        # the pick against the most relevant candidate that was passed
        # over, and decompose the gap into the calibration delta and the
        # tail delta. Whichever is larger is the real reason. Labelling by
        # "is it in the tail and is τ on?" would credit discovery for slots
        # that calibration won, which is exactly the kind of plausible-but-
        # wrong explanation that makes an explainable recommender useless.
        remaining = [c.id for c in pool if c.id not in chosen]
        top_rel = max(remaining, key=lambda i: (norm_rel[i], i))
        if best_id == top_rel:
            reasons[best_id] = "relevance"
        else:
            alt = chosen + [top_rel]
            alt_cal = miscalibration_kl(
                user_genre_weights, genre_distribution(alt, item_genres, keys), keys
            )
            alt_tail = 1.0 - float(np.mean([by_pop.get(i, 0.0) for i in alt]))
            # Gain this pick bought on each axis, in objective units.
            cal_gain = lam * (alt_cal - best_parts[1])
            tail_gain = tau * (best_parts[2] - alt_tail)
            reasons[best_id] = "discovery" if tail_gain > cal_gain else "calibration"

        chosen.append(best_id)

    user_top = {g for g, w in user_genre_weights.items() if w > 0}
    out: list[Recommendation] = []
    for position, cid in enumerate(chosen, start=1):
        cand = by_id[cid]
        out.append(
            Recommendation(
                id=cid,
                name=cand.name,
                genres=tuple(cand.genres),
                popularity=quantize(cand.popularity),
                similarity=relevance[cid],
                score=quantize(norm_rel[cid]),
                rank=position,
                long_tail=cid in tail,
                selected_for=reasons.get(cid, "relevance"),
                shared_genres=tuple(sorted(set(cand.genres) & user_top)),
                extra=dict(cand.extra),
            )
        )
    return out


def explain_list(recs: Sequence[Recommendation],
                 user_genre_weights: Mapping[str, float],
                 genre_space: Sequence[str] = tuple(GENRES)) -> dict[str, Any]:
    """List-level diagnostics — what the UI shows above the results, and
    what makes the recommendation auditable rather than a black box."""
    keys = list(genre_space)
    item_genres = {r.id: r.genres for r in recs}
    q = genre_distribution([r.id for r in recs], item_genres, keys)
    picked = [r.selected_for for r in recs]
    return {
        "calibration": calibration_score(user_genre_weights, q, keys),
        "miscalibration_kl": miscalibration_kl(user_genre_weights, q, keys),
        "long_tail_share": quantize(
            sum(1 for r in recs if r.long_tail) / len(recs)
        ) if recs else 0.0,
        "mean_similarity": quantize(
            float(np.mean([r.similarity for r in recs]))
        ) if recs else 0.0,
        # Long-tail *share* saturates on a catalogue whose head is a small
        # slice of mainstream pop: a listener whose genres all sit outside
        # that slice gets 1.00 at every setting, so the number stops
        # carrying information. Mean popularity moves continuously with
        # tau and is what the discovery control actually reads out.
        "mean_popularity": quantize(
            float(np.mean([r.popularity for r in recs]))
        ) if recs else 0.0,
        "slots": {
            "relevance": picked.count("relevance"),
            "calibration": picked.count("calibration"),
            "discovery": picked.count("discovery"),
        },
        "your_mix": {g: quantize(w) for g, w in sorted(
            user_genre_weights.items(), key=lambda kv: (-kv[1], kv[0])
        ) if w > 0},
        "list_mix": {g: quantize(v) for g, v in sorted(
            q.items(), key=lambda kv: (-kv[1], kv[0])
        ) if v > 0},
        "engine_version": ENGINE_VERSION,
    }
