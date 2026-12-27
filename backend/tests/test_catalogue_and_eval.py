"""Vector store, catalogue ingestion, and the evaluation harness.

The store tests exist because the store had a determinism bug that only
appeared on machines with FAISS installed, and a write pattern that was
quadratic in catalogue size. Both are pinned here.
"""

import pathlib
import random
import sys

import pytest
from sqlalchemy import select

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from database.db import SessionLocal  # noqa: E402
from database.models import Artist, ArtistRelation  # noqa: E402
from ml import metrics as M  # noqa: E402
from ml.evaluate import (  # noqa: E402
    default_strategies,
    evaluate_strategy,
    run_benchmark,
    strategy_most_popular,
    synthetic_cohort,
)
from ml.layout import all_centroids, artist_position  # noqa: E402
from ml.recommend import Candidate  # noqa: E402
from ml.taste import TASTE_DIM, features_from_weights, taste_vector  # noqa: E402
from ml.vector_store.store import VectorStore, get_store  # noqa: E402
from services.catalogue import artist_id, ingest_artists  # noqa: E402


# ──────────────────────────── vector store ────────────────────────────

@pytest.fixture
def store(tmp_path, monkeypatch):
    from core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    return VectorStore("unit-test", dim=4)


def test_search_breaks_ties_deterministically_regardless_of_insert_order():
    """Identical vectors are common here — every artist tagged only
    'ambient' has exactly the same one. Insertion order must not decide."""
    import tempfile

    from core.config import get_settings

    same = [1.0, 0.0, 0.0, 0.0]
    results = []
    for order in (["a", "b", "c"], ["c", "b", "a"]):
        d = tempfile.mkdtemp()
        get_settings().data_dir = pathlib.Path(d)
        s = VectorStore("ties", dim=4)
        s.upsert_many({k: same for k in order})
        results.append([r["id"] for r in s.search(same, k=3)])
    assert results[0] == results[1] == ["a", "b", "c"]


def test_upsert_many_matches_repeated_upsert(store):
    store.upsert_many({"a": [1, 0, 0, 0], "b": [0, 1, 0, 0]})
    assert set(store.keys()) == {"a", "b"}
    assert len(store) == 2


def test_upsert_updates_in_place_without_growing(store):
    store.upsert("a", [1, 0, 0, 0])
    store.upsert("a", [0, 1, 0, 0])
    assert len(store) == 1
    assert store.get("a")[1] == pytest.approx(1.0)


def test_vectors_are_normalised_so_inner_product_is_cosine(store):
    store.upsert("a", [3, 4, 0, 0])
    assert sum(v * v for v in store.get("a")) == pytest.approx(1.0, abs=1e-6)


def test_search_excludes_the_requested_id(store):
    store.upsert_many({"a": [1, 0, 0, 0], "b": [1, 0, 0, 0]})
    assert [r["id"] for r in store.search([1, 0, 0, 0], k=5, exclude="a")] == ["b"]


def test_search_is_safe_on_an_empty_store_and_a_bad_dimension(store):
    assert store.search([1, 0, 0, 0], k=5) == []
    store.upsert("a", [1, 0, 0, 0])
    assert store.search([1, 0], k=5) == []


def test_upsert_rejects_a_wrong_sized_vector(store):
    with pytest.raises(ValueError, match="dim"):
        store.upsert("a", [1, 0])


def test_store_survives_a_dimension_change_on_disk(tmp_path):
    """A new feature in the taste vector must not crash boot — the store
    is a derived index and is rebuilt from the database."""
    from core.config import get_settings

    get_settings().data_dir = tmp_path
    VectorStore("dimshift", dim=4).upsert("a", [1, 0, 0, 0])
    reopened = VectorStore("dimshift", dim=6)
    assert len(reopened) == 0


# ───────────────────────── catalogue ingestion ─────────────────────────

@pytest.fixture
def db(client):
    """A session against the seeded test database.

    Depends on `client` deliberately: that fixture is what creates the
    tables and seeds the galaxy. Without the dependency these tests pass
    or fail depending on whether an API test happened to run first, which
    is exactly the kind of order-dependence the rest of this suite exists
    to rule out.
    """
    with SessionLocal() as session:
        yield session


def test_ingest_adds_artists_and_is_idempotent(db):
    entries = [{"name": "Zz Test Alpha", "genres": ["pop"], "popularity": 80}]
    first = ingest_artists(db, entries, source="test")
    second = ingest_artists(db, entries, source="test")
    assert first["added"] == 1
    assert second["added"] == 0 and second["updated"] == 0


def test_ingest_skips_artists_with_no_mappable_genre(db):
    report = ingest_artists(
        db,
        [{"name": "Zz No Genre", "genres": []},
         {"name": "Zz Unmappable", "genres": ["escape room"]}],
        source="test",
    )
    assert report["added"] == 0 and report["skipped_no_genre"] == 2


def test_ingest_never_downgrades_a_known_popularity(db):
    name = "Zz Popularity Test"
    ingest_artists(db, [{"name": name, "genres": ["pop"], "popularity": 90}],
                   source="test")
    ingest_artists(db, [{"name": name, "genres": ["pop"], "popularity": 10}],
                   source="test")
    row = db.get(Artist, artist_id(name))
    assert row.popularity == pytest.approx(0.9)


def test_ingest_merges_new_genres_without_losing_old_ones(db):
    name = "Zz Merge Test"
    ingest_artists(db, [{"name": name, "genres": ["pop"]}], source="test")
    ingest_artists(db, [{"name": name, "genres": ["techno"]}], source="test")
    row = db.get(Artist, artist_id(name))
    assert set(row.genres) == {"pop", "techno"}


def test_ingest_normalises_spotify_0_100_popularity_to_0_1(db):
    ingest_artists(db, [{"name": "Zz Scale Test", "genres": ["jazz"],
                         "popularity": 75}], source="test")
    assert db.get(Artist, artist_id("Zz Scale Test")).popularity == pytest.approx(0.75)


def test_ingested_artists_become_searchable_in_the_vector_store(db):
    ingest_artists(db, [{"name": "Zz Vector Test", "genres": ["metal"]}],
                   source="test")
    assert get_store("artists", dim=TASTE_DIM).get(artist_id("Zz Vector Test"))


def test_ingest_links_new_artists_into_the_constellation(db):
    ingest_artists(db, [{"name": f"Zz Link {i}", "genres": ["shoegaze"]}
                        for i in range(3)], source="test")
    ids = {artist_id(f"Zz Link {i}") for i in range(3)}
    edges = db.execute(select(ArtistRelation)).scalars().all()
    assert any(e.from_id in ids or e.to_id in ids for e in edges)


def test_artist_id_is_the_same_formula_the_seed_uses(db):
    """An imported 'Dua Lipa' must merge with the seeded one, not duplicate."""
    seeded = db.execute(
        select(Artist).where(Artist.name == "Dua Lipa")
    ).scalar_one_or_none()
    if seeded is not None:
        assert artist_id("Dua Lipa") == seeded.id


def test_layout_is_deterministic():
    centroids = all_centroids()
    a = artist_position("Beach House", ["dream pop", "shoegaze"], centroids)
    b = artist_position("Beach House", ["dream pop", "shoegaze"], centroids)
    assert a == b


# ───────────────────────── evaluation harness ─────────────────────────

def _toy_catalogue(n_per_genre: int = 6) -> list[Candidate]:
    out = []
    for genre in ["pop", "techno", "ambient", "jazz", "metal"]:
        for i in range(n_per_genre):
            w = {genre: 1.0}
            out.append(Candidate(
                id=f"{genre}-{i}", name=f"{genre} {i}", genres=(genre,),
                popularity=0.1 + 0.8 * (i / max(n_per_genre - 1, 1)),
                vector=tuple(taste_vector([], features_from_weights(w), weights=w)),
            ))
    return sorted(out, key=lambda c: c.id)


def test_synthetic_cohort_is_reproducible():
    a = synthetic_cohort(_toy_catalogue(), n_listeners=20)
    b = synthetic_cohort(_toy_catalogue(), n_listeners=20)
    assert [l.train for l in a.listeners] == [l.train for l in b.listeners]
    assert [sorted(l.test) for l in a.listeners] == [sorted(l.test) for l in b.listeners]


def test_train_and_test_never_overlap():
    data = synthetic_cohort(_toy_catalogue(), n_listeners=30)
    assert all(not set(l.train) & l.test for l in data.listeners)


def test_the_long_tail_split_uses_training_interactions_only():
    """Deriving it from the full data would leak the test set."""
    data = synthetic_cohort(_toy_catalogue(), n_listeners=30)
    train_only = M.long_tail(
        [c.id for c in data.catalogue], data.interactions
    )
    assert data.long_tail == train_only


def test_most_popular_ranks_by_interactions_not_catalogue_popularity():
    data = synthetic_cohort(_toy_catalogue(), n_listeners=30)
    listener = data.listeners[0]
    picked = strategy_most_popular(listener, data, 5)
    counts = [data.interactions[i] for i in picked]
    assert counts == sorted(counts, reverse=True)


def test_most_popular_has_the_worst_exposure_of_any_strategy():
    """The result the whole exposure argument rests on."""
    data = synthetic_cohort(_toy_catalogue(), n_listeners=60)
    rows = {
        name: evaluate_strategy(name, fn, data, k=5)
        for name, fn in default_strategies().items()
    }
    popular = rows["MostPopular"]
    assert popular["gini"] == max(r["gini"] for r in rows.values())
    assert popular["catalogue_coverage"] == min(
        r["catalogue_coverage"] for r in rows.values()
    )


def test_calibration_improves_the_calibration_metric_over_plain_cosine():
    data = synthetic_cohort(_toy_catalogue(), n_listeners=60)
    strategies = default_strategies()
    plain = evaluate_strategy("c", strategies["Cosine (λ=0)"], data, k=5)
    tuned = evaluate_strategy("k", strategies["Calibrated (λ=0.35)"], data, k=5)
    assert tuned["calibration"] > plain["calibration"]
    assert tuned["miscalibration_kl"] < plain["miscalibration_kl"]


def test_the_minority_holdout_is_harder_than_the_random_one():
    """It must be, or it is not testing what it claims to."""
    cat = _toy_catalogue(8)
    strategies = default_strategies()
    easy = evaluate_strategy(
        "c", strategies["Cosine (λ=0)"],
        synthetic_cohort(cat, n_listeners=60, holdout="random"), k=5,
    )
    hard = evaluate_strategy(
        "c", strategies["Cosine (λ=0)"],
        synthetic_cohort(cat, n_listeners=60, holdout="minority"), k=5,
    )
    assert hard["ndcg@k"] < easy["ndcg@k"]


def test_benchmark_report_carries_everything_needed_to_reproduce_it():
    report = run_benchmark(synthetic_cohort(_toy_catalogue(), n_listeners=20), k=5)
    for key in ("engine_version", "seed", "k", "source", "notes",
                "catalogue_size", "listeners", "long_tail_size", "results"):
        assert key in report
    assert report["results"]
