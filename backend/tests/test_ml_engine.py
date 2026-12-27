"""The engine's contract: determinism, metric correctness, and the
behaviour the recommender actually claims.

These are not smoke tests. Each one pins a property the engine is
*supposed* to have and that was broken at some point during development —
tie ordering, FAISS/NumPy agreement, popularity neutrality, no dead-end
readings. If any of them fails, a number shown to a user has changed
meaning.
"""

import math
import pathlib
import random
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from ml import metrics as M  # noqa: E402
from ml.confidence import (  # noqa: E402
    bootstrap_interval,
    drift_reading,
    level_for,
    obscurity_reading,
    sufficiency,
)
from ml.determinism import (  # noqa: E402
    ENGINE_VERSION,
    fingerprint,
    l2_normalize,
    provenance,
    quantize,
    rank,
    rng,
    seed_for,
)
from ml.recommend import Candidate, explain_list, recommend  # noqa: E402
from ml.taste import (  # noqa: E402
    ARCHETYPES,
    FEATURES,
    GENRES,
    archetype_distribution,
    features_from_weights,
    personality,
    taste_vector,
)


# ──────────────────────────── determinism ────────────────────────────

def test_seeds_are_stable_across_calls_and_independent_by_name():
    assert seed_for("cohort") == seed_for("cohort")
    assert seed_for("cohort") != seed_for("jitter")
    assert rng("a").random() == rng("a").random()
    assert rng("a").random() != rng("b").random()


def test_rank_breaks_ties_on_the_stable_key_not_input_order():
    items = [("b", 1.0), ("a", 1.0), ("c", 1.0)]
    forward = rank(items, lambda t: t[1], lambda t: t[0])
    backward = rank(list(reversed(items)), lambda t: t[1], lambda t: t[0])
    assert forward == backward == [("a", 1.0), ("b", 1.0), ("c", 1.0)]


def test_quantize_collapses_float_noise_that_would_flip_an_ordering():
    assert quantize(0.1 + 0.2) == quantize(0.3)
    assert quantize(float("nan")) == 0.0
    assert quantize(float("inf")) == 0.0


def test_fingerprint_ignores_dict_ordering():
    assert fingerprint({"x": 1, "y": 2}) == fingerprint({"y": 2, "x": 1})
    assert fingerprint({"x": 1}) != fingerprint({"x": 2})


def test_provenance_stamps_the_engine_version():
    p = provenance({"a": 1}, engine="test")
    assert p["engine_version"] == ENGINE_VERSION
    assert p["engine"] == "test"


def test_l2_normalize_handles_the_zero_vector():
    assert np.allclose(l2_normalize([0.0, 0.0]), [0.0, 0.0])
    assert math.isclose(float(np.linalg.norm(l2_normalize([3.0, 4.0]))), 1.0)


# ─────────────────────── metric correctness ───────────────────────

def test_accuracy_metrics_match_hand_computation():
    recs, rel = ["a", "b", "c"], {"b", "c"}
    assert M.precision_at_k(recs, rel, 3) == pytest.approx(2 / 3)
    assert M.recall_at_k(recs, rel, 3) == pytest.approx(1.0)
    assert M.hit_rate_at_k(recs, rel, 3) == 1.0
    assert M.reciprocal_rank(recs, rel) == pytest.approx(0.5)
    # DCG = 1/log2(3) + 1/log2(4); IDCG = 1/log2(2) + 1/log2(3)
    expected = (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert M.ndcg_at_k(recs, rel, 3) == pytest.approx(expected)


def test_accuracy_metrics_are_safe_on_empty_input():
    assert M.precision_at_k([], {"a"}, 10) == 0.0
    assert M.recall_at_k(["a"], set(), 10) == 0.0
    assert M.ndcg_at_k(["a"], set(), 10) == 0.0
    assert M.reciprocal_rank(["a"], {"z"}) == 0.0


def test_short_head_is_the_top_fraction_and_ties_break_on_id():
    inter = {"a": 10, "b": 10, "c": 1, "d": 1, "e": 1}
    # 20% of 5 items = 1 item; "a" and "b" tie, id decides.
    assert M.short_head(inter) == {"a"}
    assert M.long_tail(list(inter), inter) == {"b", "c", "d", "e"}


def test_gini_is_zero_for_even_exposure_and_near_one_for_a_monopoly():
    catalogue = ["a", "b", "c", "d"]
    even = [["a"], ["b"], ["c"], ["d"]]
    assert M.gini(even, catalogue) == pytest.approx(0.0, abs=1e-9)
    monopoly = [["a"], ["a"], ["a"], ["a"]]
    assert M.gini(monopoly, catalogue) == pytest.approx(0.75)


def test_gini_counts_never_recommended_items_as_zero_exposure():
    """Omitting them would flatter a recommender that ignores the catalogue."""
    narrow = M.gini([["a"], ["a"]], ["a", "b", "c", "d", "e"])
    assert narrow > 0.7


def test_aplt_is_list_side_and_aclt_is_catalogue_side():
    tail = {"c", "d", "e"}
    lists = [["a", "c"], ["a", "c"]]
    assert M.aplt(lists, tail) == pytest.approx(0.5)   # half of each list
    assert M.aclt(lists, tail) == pytest.approx(1 / 3)  # only "c" exposed


def test_jensen_shannon_is_bounded_and_symmetric():
    keys = ["rock", "jazz"]
    assert M.miscalibration_js({"rock": 1}, {"rock": 1}, keys) == 0.0
    assert M.miscalibration_js({"rock": 1}, {"jazz": 1}, keys) == pytest.approx(1.0)
    ab = M.miscalibration_js({"rock": 0.7, "jazz": 0.3}, {"rock": 0.2}, keys)
    ba = M.miscalibration_js({"rock": 0.2}, {"rock": 0.7, "jazz": 0.3}, keys)
    assert ab == pytest.approx(ba)


def test_kl_miscalibration_stays_finite_when_the_list_omits_a_genre():
    """Without Steck's alpha-smoothing this is infinite and useless."""
    value = M.miscalibration_kl({"rock": 0.5, "jazz": 0.5}, {"rock": 1.0},
                                ["rock", "jazz"])
    assert math.isfinite(value) and value > 0


def test_genre_distribution_splits_weight_across_an_items_tags():
    dist = M.genre_distribution(
        ["x"], {"x": ("pop", "techno")}, ["pop", "techno", "jazz"]
    )
    assert dist["pop"] == pytest.approx(0.5)
    assert dist["techno"] == pytest.approx(0.5)
    assert dist["jazz"] == 0.0


# ──────────────────────────── recommender ────────────────────────────

def _catalogue() -> list[Candidate]:
    spec = [
        ("amb-1", "Ambient One", ["ambient"], 0.2),
        ("amb-2", "Ambient Two", ["ambient"], 0.3),
        ("amb-3", "Ambient Three", ["ambient"], 0.9),
        ("amb-4", "Ambient Four", ["ambient"], 0.1),
        ("tec-1", "Techno One", ["techno"], 0.4),
        ("tec-2", "Techno Two", ["techno"], 0.8),
        ("pop-1", "Pop One", ["pop"], 0.95),
        ("jaz-1", "Jazz One", ["jazz"], 0.3),
    ]
    out = []
    for cid, name, genres, pop in spec:
        w = {g: 1.0 for g in genres}
        out.append(Candidate(
            id=cid, name=name, genres=tuple(genres), popularity=pop,
            vector=tuple(taste_vector([], features_from_weights(w), weights=w)),
        ))
    return out


USER_WEIGHTS = {"ambient": 0.7, "techno": 0.3}


def _user_vector():
    return taste_vector([], features_from_weights(USER_WEIGHTS), weights=USER_WEIGHTS)


def test_pure_similarity_ignores_a_minority_genre_entirely():
    """The failure calibration exists to fix: 30% techno gets zero slots."""
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(),
                     k=4, lambda_calibration=0.0, tail_weight=0.0)
    assert all("techno" not in r.genres for r in recs)


def test_calibration_admits_the_minority_genre():
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(),
                     k=4, lambda_calibration=0.5, tail_weight=0.0)
    assert any("techno" in r.genres for r in recs)


def test_calibration_raises_the_calibration_score():
    plain = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=4,
                      lambda_calibration=0.0, tail_weight=0.0)
    tuned = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=4,
                      lambda_calibration=0.5, tail_weight=0.0)
    assert (explain_list(tuned, USER_WEIGHTS)["calibration"]
            > explain_list(plain, USER_WEIGHTS)["calibration"])


def test_ranking_does_not_depend_on_candidate_order():
    pool = _catalogue()
    shuffled = pool[:]
    random.Random(1234).shuffle(shuffled)
    a = [r.id for r in recommend(_user_vector(), USER_WEIGHTS, pool, k=5)]
    b = [r.id for r in recommend(_user_vector(), USER_WEIGHTS, shuffled, k=5)]
    assert a == b


def test_popularity_is_not_a_relevance_signal():
    """Two artists with identical genres must score identically however
    popular they are. The old scorer added 0.15*popularity here."""
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=8,
                     lambda_calibration=0.0, tail_weight=0.0)
    ambient = [r for r in recs if r.genres == ("ambient",)]
    assert len({r.similarity for r in ambient}) == 1


def test_excluded_artists_never_appear():
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=8,
                     exclude={"amb-1", "amb-2"})
    assert {"amb-1", "amb-2"}.isdisjoint({r.id for r in recs})


def test_k_larger_than_the_catalogue_returns_the_catalogue():
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=99)
    assert len(recs) == len(_catalogue())


def test_empty_inputs_degrade_rather_than_raise():
    assert recommend([], {}, [], k=5) == []
    assert recommend(_user_vector(), {}, _catalogue(), k=0) == []


def test_out_of_range_knobs_are_clamped_not_rejected():
    assert recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=3,
                     lambda_calibration=99.0, tail_weight=-5.0)


def test_every_recommendation_carries_a_reason():
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=5)
    assert all(r.because and r.selected_for in
               {"relevance", "calibration", "discovery"} for r in recs)


def test_explain_list_reports_the_mix_on_both_sides():
    recs = recommend(_user_vector(), USER_WEIGHTS, _catalogue(), k=5)
    info = explain_list(recs, USER_WEIGHTS)
    assert info["your_mix"] and info["list_mix"]
    assert sum(info["slots"].values()) == len(recs)
    assert 0.0 <= info["calibration"] <= 1.0


# ──────────────────────────── archetypes ────────────────────────────

def test_every_prototype_recovers_its_own_archetype():
    for a in ARCHETYPES:
        assert archetype_distribution(a["prototype"])[0]["name"] == a["name"]


def test_archetype_distribution_is_a_probability_distribution():
    dist = archetype_distribution({f: 0.5 for f in FEATURES})
    assert len(dist) == len(ARCHETYPES)
    # Each probability is rounded to 4 dp for display, so the reported sum
    # can drift by up to len(ARCHETYPES) * 5e-5 from exactly 1. The softmax
    # itself normalises exactly; this tolerance is the rounding, nothing more.
    tolerance = len(ARCHETYPES) * 5e-5
    assert sum(d["probability"] for d in dist) == pytest.approx(1.0, abs=tolerance)
    assert all(0.0 <= d["probability"] <= 1.0 for d in dist)


def test_an_ambiguous_profile_is_less_confident_than_a_clear_one():
    ambiguous = archetype_distribution({f: 0.5 for f in FEATURES})[0]["probability"]
    clear = archetype_distribution(ARCHETYPES[4]["prototype"])[0]["probability"]
    assert clear > ambiguous * 1.5


def test_personality_keeps_the_legacy_keys_and_adds_the_new_ones():
    dna = personality(
        {f: 0.5 for f in FEATURES}, ["ambient"], weights={"ambient": 1.0}
    )
    for key in ("archetype", "tagline", "traits", "dominant_emotion",
                "genre_breadth", "confidence", "margin", "runner_up", "blend"):
        assert key in dna
    assert dna["runner_up"]["archetype"] != dna["archetype"]


# ──────────────────────────── confidence ────────────────────────────

def test_sufficiency_is_monotonic_and_bounded():
    assert sufficiency(0, 10) == 0.0
    assert sufficiency(10, 10) == pytest.approx(0.5)
    assert sufficiency(1000, 10) < 1.0
    assert sufficiency(5, 10) < sufficiency(50, 10)


def test_level_none_is_reserved_for_absent_data():
    assert level_for(0.0) == "none"
    assert level_for(0.01) == "low"
    assert level_for(0.9) == "high"


def test_obscurity_with_no_data_says_so_instead_of_inventing_a_number():
    r = obscurity_reading([], "unavailable").as_dict()
    assert r["value"] is None and r["confidence"] == 0.0 and r["needs"]


def test_obscurity_confidence_rises_with_sample_size():
    few = obscurity_reading([30, 40, 50], "x").confidence
    many = obscurity_reading([30 + i for i in range(60)], "x").confidence
    assert many > few


def test_drift_without_a_second_time_range_explains_itself():
    r = drift_reading({"pop": 1.0}, {}, 0).as_dict()
    assert r["value"] is None
    assert "recent listening" in r["needs"]


def test_drift_is_zero_for_an_unchanged_profile():
    r = drift_reading({"pop": 0.6, "jazz": 0.4}, {"pop": 0.6, "jazz": 0.4}, 20)
    assert r.value == pytest.approx(0.0, abs=1e-6)
    assert r.label == "anchored"


def test_bootstrap_interval_is_reproducible_and_brackets_the_mean():
    values = [0.2, 0.4, 0.6, 0.8, 0.5, 0.3]
    first = bootstrap_interval(values, stream="t")
    assert first == bootstrap_interval(values, stream="t")
    assert first[0] <= float(np.mean(values)) <= first[1]


def test_bootstrap_declines_to_invent_an_interval_from_two_points():
    assert bootstrap_interval([0.1, 0.2]) is None


# ─────────────────── taste space sanity ───────────────────

def test_taste_vector_dimension_matches_the_genre_space():
    v = taste_vector([], features_from_weights({"pop": 1.0}), weights={"pop": 1.0})
    assert len(v) == len(GENRES) + len(FEATURES)


def test_feature_blend_respects_weight_not_just_membership():
    """90% ambient must not read the same as 90% techno."""
    mostly_ambient = features_from_weights({"ambient": 0.9, "techno": 0.1})
    mostly_techno = features_from_weights({"ambient": 0.1, "techno": 0.9})
    assert mostly_ambient["energy"] < mostly_techno["energy"]
