"""Offline evaluation: a holdout protocol, four baselines, and a metrics
table that reports exposure alongside accuracy.

Protocol
--------
Per listener, the observed artists are split into a *train* set (used to
build the taste vector and genre distribution) and a held-out *test* set
(the ground truth). Recommenders see the train set and the full catalogue
minus the train set; a test item is therefore a genuine prediction, not a
recall of something already shown.

The short head / long tail split is computed from **training interactions
only**. Computing it from the full data would leak the test set into the
metric, which is a subtle and common way to make long-tail numbers look
better than they are.

Two data sources
----------------
* ``synthetic`` — a seeded simulated cohort. Used for the shipped
  benchmark because it is fully reproducible by anyone who clones the
  repo, with no accounts, no API keys and no private listening data. It is
  a *simulation*: listeners are drawn from a Dirichlet over genre
  affinities and sample artists with probability ∝ affinity × popularity^β,
  where β > 0 deliberately reproduces the popularity bias present in real
  listening logs. Conclusions about absolute accuracy do not transfer to
  real users; conclusions about the *relative* behaviour of the strategies,
  and about the accuracy/exposure trade-off, do.
* ``db`` — the real imported profiles in the local database. Small (a
  handful of listeners) but real. Reported separately, never pooled with
  the synthetic numbers.

This separation is the whole point: it is honest about which numbers are
simulated, which are measured, and what each one can support.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ml import metrics as M
from ml.determinism import ENGINE_VERSION, ROOT_SEED, rank, rng
from ml.recommend import Candidate, recommend
from ml.taste import GENRES, features_from_weights, taste_vector

# Simulation parameters. β is the popularity exponent: 0 would mean
# listeners pick uniformly within a genre, which no real log looks like.
POPULARITY_EXPONENT = 1.6
HOLDOUT_FRACTION = 0.30
MIN_TRAIN_ITEMS = 3

# Below this, exposure metrics measure the cohort, not the recommender.
MIN_COHORT_FOR_EXPOSURE = 10


@dataclass
class Listener:
    id: str
    train: list[str]
    test: set[str]
    genre_weights: dict[str, float]
    vector: list[float]


@dataclass
class Dataset:
    catalogue: list[Candidate]
    listeners: list[Listener]
    interactions: dict[str, float]
    source: str
    notes: str = ""
    long_tail: set[str] = field(default_factory=set)

    def by_id(self) -> dict[str, Candidate]:
        return {c.id: c for c in self.catalogue}


# ───────────────────────── dataset builders ─────────────────────────

def _weights_from_items(items: Sequence[str],
                        item_genres: Mapping[str, Sequence[str]]) -> dict[str, float]:
    """A listener's genre distribution, from their items alone.

    Each item splits one unit of weight across its tags, matching how
    `metrics.genre_distribution` builds the list side — the two have to use
    the same convention or calibration compares incompatible quantities.
    """
    acc: dict[str, float] = {}
    for item in items:
        tags = [g for g in item_genres.get(item, ()) if g in set(GENRES)]
        if not tags:
            continue
        for g in tags:
            acc[g] = acc.get(g, 0.0) + 1.0 / len(tags)
    total = sum(acc.values())
    return {g: v / total for g, v in acc.items()} if total else {}


def _make_listener(lid: str, train: list[str], test: set[str],
                   item_genres: Mapping[str, Sequence[str]]) -> Listener:
    weights = _weights_from_items(train, item_genres)
    features = features_from_weights(weights)
    return Listener(
        id=lid,
        train=train,
        test=test,
        genre_weights=weights,
        vector=taste_vector([], features, weights=weights),
    )


def synthetic_cohort(catalogue: Sequence[Candidate], n_listeners: int = 300,
                     items_per_listener: int = 24,
                     holdout: str = "random") -> Dataset:
    """A seeded simulated cohort. Identical on every machine, every run.

    `holdout` selects the protocol:

    * ``random`` — hold out a uniform 30% of each listener's items. The
      conventional protocol, and a deliberately easy one here: taste
      vectors are built from genres and the simulation samples *by* genre,
      so a held-out item usually sits in a genre the train set already
      covers. Absolute accuracy on this protocol is inflated by that
      circularity and should not be compared against published numbers.
      What it *is* good for is comparing strategies on identical data.

    * ``minority`` — hold out the items from each listener's **lowest-
      affinity** genres. This breaks the circularity in the direction that
      matters: the train set is dominated by the listener's main genre,
      and the test set is the part of their taste that a pure-similarity
      ranker structurally cannot reach. It is the protocol that actually
      tests whether calibration earns its accuracy cost, rather than just
      trading accuracy for diversity.
    """
    gen = rng(f"synthetic-cohort:{holdout}")
    item_genres = {c.id: c.genres for c in catalogue}
    pops = np.array([max(c.popularity, 0.01) for c in catalogue]) ** POPULARITY_EXPONENT
    ids = [c.id for c in catalogue]
    genre_members: dict[str, list[int]] = {g: [] for g in GENRES}
    for idx, c in enumerate(catalogue):
        for g in c.genres:
            if g in genre_members:
                genre_members[g].append(idx)
    live_genres = [g for g, members in genre_members.items() if members]

    listeners: list[Listener] = []
    interactions: dict[str, float] = {cid: 0.0 for cid in ids}

    for n in range(n_listeners):
        # 1–3 genres, concentrated: a listener is mostly one thing.
        k_g = int(gen.integers(1, 4))
        picked = list(gen.choice(live_genres, size=min(k_g, len(live_genres)), replace=False))
        affinity = gen.dirichlet(np.full(len(picked), 0.8))

        weight = np.zeros(len(ids))
        for g, a in zip(picked, affinity):
            for idx in genre_members[g]:
                weight[idx] += a
        weight = weight * pops
        if weight.sum() <= 0:
            continue
        weight = weight / weight.sum()

        take = min(items_per_listener, int((weight > 0).sum()))
        if take < MIN_TRAIN_ITEMS + 1:
            continue
        chosen_idx = gen.choice(len(ids), size=take, replace=False, p=weight)
        chosen = [ids[i] for i in chosen_idx]

        n_test = max(1, int(round(len(chosen) * HOLDOUT_FRACTION)))
        if len(chosen) - n_test < MIN_TRAIN_ITEMS:
            continue

        if holdout == "minority":
            # Hold out the items whose best-matching genre carries the
            # least affinity for this listener. Ties break on id so the
            # split is reproducible.
            aff = dict(zip(picked, affinity))
            def _item_affinity(cid: str) -> float:
                vals = [aff.get(g, 0.0) for g in item_genres.get(cid, ())]
                return max(vals) if vals else 0.0
            ordered = sorted(chosen, key=lambda cid: (_item_affinity(cid), cid))
            test = set(ordered[:n_test])
            train = [cid for cid in chosen if cid not in test]
            # A minority holdout is only meaningful if the train set still
            # has a majority genre to be dominated by.
            if len({g for cid in train for g in item_genres.get(cid, ())}) < 2:
                continue
        else:
            # `chosen` is already in draw order, so a prefix is a uniform
            # random sample — no second shuffle needed.
            test = set(chosen[:n_test])
            train = chosen[n_test:]

        for cid in train:
            interactions[cid] += 1.0
        listeners.append(_make_listener(f"sim-{n:04d}", train, test, item_genres))

    tail = M.long_tail(ids, interactions)
    return Dataset(
        catalogue=list(catalogue),
        listeners=listeners,
        interactions=interactions,
        source=f"synthetic/{holdout}",
        notes=(
            f"{len(listeners)} simulated listeners, Dirichlet(0.8) genre affinity, "
            f"popularity exponent β={POPULARITY_EXPONENT}, "
            f"{int(HOLDOUT_FRACTION * 100)}% {holdout} holdout, seed={ROOT_SEED}"
        ),
        long_tail=tail,
    )


def db_cohort(catalogue: Sequence[Candidate],
              profiles: Sequence[tuple[str, Sequence[str]]]) -> Dataset:
    """A cohort from real stored profiles: (listener_id, artist names).

    Names are matched case-insensitively against the catalogue. Listeners
    with too few matches to split are dropped, and the count of dropped
    listeners is reported rather than quietly swallowed.
    """
    item_genres = {c.id: c.genres for c in catalogue}
    by_name = {c.name.lower(): c.id for c in catalogue}
    ids = [c.id for c in catalogue]
    interactions: dict[str, float] = {cid: 0.0 for cid in ids}
    listeners: list[Listener] = []
    dropped = 0

    for lid, names in profiles:
        matched = rank(
            {by_name[n.lower()] for n in names if n.lower() in by_name},
            lambda cid: 0.0, lambda cid: cid,
        )
        n_test = max(1, int(round(len(matched) * HOLDOUT_FRACTION)))
        if len(matched) - n_test < MIN_TRAIN_ITEMS:
            dropped += 1
            continue
        test = set(matched[:n_test])
        train = [cid for cid in matched if cid not in test]
        for cid in train:
            interactions[cid] += 1.0
        listeners.append(_make_listener(lid, train, test, item_genres))

    return Dataset(
        catalogue=list(catalogue),
        listeners=listeners,
        interactions=interactions,
        source="db",
        notes=(
            (
                "**Indicative only — not a result.** With fewer than "
                f"{MIN_COHORT_FOR_EXPOSURE} listeners the exposure metrics are "
                "dominated by cohort size rather than by strategy: a single "
                "listener receiving k items out of a catalogue of hundreds "
                "produces near-maximal Gini and near-minimal coverage no "
                "matter what the recommender does, which is why every row "
                "below reports the same value for them. Accuracy on this "
                "many listeners is equally unstable. Reported because real "
                "data is worth seeing; draw conclusions from the synthetic "
                "cohorts.\n\n"
                if len(listeners) < MIN_COHORT_FOR_EXPOSURE else ""
            )
            + f"{len(listeners)} real listeners matched to the catalogue"
            + (f", {dropped} dropped (too few matches to split)" if dropped else "")
        ),
        long_tail=M.long_tail(ids, interactions),
    )


# ───────────────────────────── strategies ─────────────────────────────

Strategy = Callable[[Listener, Dataset, int], list[str]]


def strategy_random(listener: Listener, data: Dataset, k: int) -> list[str]:
    """Seeded per listener, so "random" is still reproducible."""
    pool = [c.id for c in data.catalogue if c.id not in listener.train]
    gen = rng(f"random-baseline:{listener.id}")
    idx = gen.permutation(len(pool))[:k]
    return [pool[i] for i in idx]


def strategy_most_popular(listener: Listener, data: Dataset, k: int) -> list[str]:
    """Non-personalised: rank by *observed training interactions*.

    Ranking by the catalogue's own `popularity` field would be a content
    baseline wearing a collaborative baseline's name, and it would score
    misleadingly well on APLT — the long-tail split is defined by
    interactions, so a strategy that ignores interactions can wander into
    the tail by accident. Using the same signal that defines the split is
    what makes this the honest worst case for exposure. Catalogue
    popularity breaks ties, then id.
    """
    pool = [c for c in data.catalogue if c.id not in listener.train]
    return [
        c.id
        for c in rank(
            pool,
            lambda c: data.interactions.get(c.id, 0.0) + c.popularity * 1e-6,
            lambda c: c.id,
        )[:k]
    ]


def strategy_genre_knn(listener: Listener, data: Dataset, k: int) -> list[str]:
    """Content-based nearest neighbour on genre-set Jaccard. No vectors,
    no calibration — the obvious thing a competent student would write."""
    liked = {g for g, w in listener.genre_weights.items() if w > 0}
    pool = [c for c in data.catalogue if c.id not in listener.train]

    def score(c: Candidate) -> float:
        tags = set(c.genres)
        union = tags | liked
        return len(tags & liked) / len(union) if union else 0.0

    return [c.id for c in rank(pool, score, lambda c: c.id)[:k]]


def _ours(lam: float, tau: float) -> Strategy:
    def run(listener: Listener, data: Dataset, k: int) -> list[str]:
        recs = recommend(
            listener.vector,
            listener.genre_weights,
            data.catalogue,
            k=k,
            lambda_calibration=lam,
            tail_weight=tau,
            exclude=set(listener.train),
            long_tail_set=data.long_tail,
        )
        return [r.id for r in recs]

    return run


def default_strategies() -> dict[str, Strategy]:
    """Baselines plus an ablation over λ and τ. λ=0, τ=0 *is* plain cosine
    ranking, so the ablation includes its own null hypothesis."""
    return {
        "Random": strategy_random,
        "MostPopular": strategy_most_popular,
        "GenreKNN": strategy_genre_knn,
        "Cosine (λ=0)": _ours(0.0, 0.0),
        "Calibrated (λ=0.35)": _ours(0.35, 0.0),
        "Calibrated+Tail (λ=0.35, τ=0.1)": _ours(0.35, 0.10),
        "Calibrated+Tail (λ=0.6, τ=0.2)": _ours(0.60, 0.20),
    }


# ───────────────────────────── the harness ─────────────────────────────

def evaluate_strategy(name: str, strategy: Strategy, data: Dataset,
                      k: int = 10) -> dict[str, Any]:
    """Run one strategy over every listener and reduce to a metric row."""
    by_id = data.by_id()
    item_genres = {c.id: c.genres for c in data.catalogue}
    popularity = {c.id: c.popularity for c in data.catalogue}
    catalogue_ids = [c.id for c in data.catalogue]

    lists: list[list[str]] = []
    acc: dict[str, list[float]] = {
        "precision": [], "recall": [], "ndcg": [], "mrr": [], "hit": [],
        "miscal_kl": [], "miscal_js": [], "ild": [],
    }

    for listener in data.listeners:
        recs = strategy(listener, data, k)
        lists.append(recs)
        acc["precision"].append(M.precision_at_k(recs, listener.test, k))
        acc["recall"].append(M.recall_at_k(recs, listener.test, k))
        acc["ndcg"].append(M.ndcg_at_k(recs, listener.test, k))
        acc["mrr"].append(M.reciprocal_rank(recs, listener.test))
        acc["hit"].append(M.hit_rate_at_k(recs, listener.test, k))
        q = M.genre_distribution(recs, item_genres, GENRES)
        acc["miscal_kl"].append(M.miscalibration_kl(listener.genre_weights, q, GENRES))
        acc["miscal_js"].append(M.miscalibration_js(listener.genre_weights, q, GENRES))
        acc["ild"].append(M.intra_list_diversity(
            [by_id[i].vector for i in recs if i in by_id]
        ))

    mean = {key: round(float(np.mean(v)), 4) if v else 0.0 for key, v in acc.items()}
    return {
        "strategy": name,
        "k": k,
        # accuracy
        "precision@k": mean["precision"],
        "recall@k": mean["recall"],
        "ndcg@k": mean["ndcg"],
        "mrr": mean["mrr"],
        "hit_rate@k": mean["hit"],
        # calibration
        "miscalibration_kl": mean["miscal_kl"],
        "miscalibration_js": mean["miscal_js"],
        "calibration": round(1.0 - mean["miscal_js"], 4),
        # exposure — the four the 2026 review found nobody reports
        "catalogue_coverage": M.catalogue_coverage(lists, catalogue_ids),
        "aplt": M.aplt(lists, data.long_tail),
        "aclt": M.aclt(lists, data.long_tail),
        "gini": M.gini(lists, catalogue_ids),
        # supporting
        "arp": M.average_recommendation_popularity(lists, popularity),
        "novelty": M.novelty(lists, data.interactions),
        "intra_list_diversity": mean["ild"],
    }


def run_benchmark(data: Dataset, strategies: Mapping[str, Strategy] | None = None,
                  k: int = 10) -> dict[str, Any]:
    strategies = strategies or default_strategies()
    rows = [evaluate_strategy(name, fn, data, k) for name, fn in strategies.items()]
    return {
        "engine_version": ENGINE_VERSION,
        "seed": ROOT_SEED,
        "k": k,
        "source": data.source,
        "notes": data.notes,
        "catalogue_size": len(data.catalogue),
        "listeners": len(data.listeners),
        "long_tail_size": len(data.long_tail),
        "short_head_fraction": M.SHORT_HEAD_FRACTION,
        "results": rows,
    }


# ─────────────────────────── report rendering ───────────────────────────

ACCURACY_COLS = [
    ("precision@k", "P@k", "↑"), ("recall@k", "R@k", "↑"),
    ("ndcg@k", "nDCG@k", "↑"), ("mrr", "MRR", "↑"),
]
EXPOSURE_COLS = [
    ("catalogue_coverage", "Coverage", "↑"), ("aplt", "APLT", "↑"),
    ("aclt", "ACLT", "↑"), ("gini", "Gini", "↓"),
    ("arp", "ARP", "↓"), ("novelty", "Novelty", "↑"),
]
QUALITY_COLS = [
    ("calibration", "Calib.", "↑"), ("miscalibration_kl", "C_KL", "↓"),
    ("intra_list_diversity", "ILD", "↑"),
]


def _table(rows: Sequence[Mapping[str, Any]],
           cols: Sequence[tuple[str, str, str]]) -> str:
    head = "| Strategy | " + " | ".join(f"{lbl} {arrow}" for _, lbl, arrow in cols) + " |"
    rule = "|---|" + "|".join(["---:"] * len(cols)) + "|"
    body = [
        "| " + r["strategy"] + " | "
        + " | ".join(f"{r[key]:.4f}" for key, _, _ in cols) + " |"
        for r in rows
    ]
    return "\n".join([head, rule, *body])


def render_markdown(report: Mapping[str, Any]) -> str:
    rows = report["results"]
    return f"""### `{report['source']}` · k={report['k']} · engine {report['engine_version']} · seed `{report['seed']}`

{report['notes']}

Catalogue {report['catalogue_size']} items · {report['listeners']} listeners · \
long tail {report['long_tail_size']} items \
(short head = top {int(report['short_head_fraction'] * 100)}% by training interactions)

**Accuracy**

{_table(rows, ACCURACY_COLS)}

**Exposure** — the four metrics the 2026 audio-aware review found no surveyed system reports

{_table(rows, EXPOSURE_COLS)}

**List quality**

{_table(rows, QUALITY_COLS)}
"""


def render_json(report: Mapping[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True)
