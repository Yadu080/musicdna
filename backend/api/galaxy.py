from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.deps import get_current_user
from database.db import get_db
from database.models import Artist, ArtistRelation, Genre, User
from ml.determinism import provenance
from ml.metrics import long_tail
from ml.recommend import (
    DEFAULT_LAMBDA,
    DEFAULT_TAIL_WEIGHT,
    Candidate,
    explain_list,
    recommend,
)
from ml.taste import GENRE_HUES, GENRES, features_from_weights, taste_vector
from ml.vector_store.store import get_store
from services.catalogue import artist_id

router = APIRouter(tags=["galaxy"])


@router.get("/galaxy")
def galaxy(db: Session = Depends(get_db)):
    """The full scene graph. Public — it powers the landing-page demo."""
    artists = db.query(Artist).all()
    genres = db.query(Genre).all()
    edges = db.query(ArtistRelation).all()
    return {
        "artists": [
            {
                "id": a.id,
                "name": a.name,
                "genres": a.genres,
                "popularity": a.popularity,
                "color": a.color,
                "position": a.position,
            }
            for a in artists
        ],
        "genres": [
            {
                "id": g.id,
                "name": g.name,
                "position": g.position,
                "hue": GENRE_HUES.get(g.name, 80),
            }
            for g in genres
        ],
        "edges": [[e.from_id, e.to_id, e.weight] for e in edges],
    }


@router.get("/galaxy/artist/{artist_id}")
def artist_detail(artist_id: str, db: Session = Depends(get_db)):
    artist = db.get(Artist, artist_id)
    if artist is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Artist not found")
    store = get_store("artists", dim=22)
    vec = store.get(artist_id)
    neighbors = store.search(vec, k=6, exclude=artist_id) if vec else []
    neighbor_rows = {
        a.id: a
        for a in db.query(Artist).filter(Artist.id.in_([n["id"] for n in neighbors])).all()
    }
    return {
        "artist": {
            "id": artist.id,
            "name": artist.name,
            "genres": artist.genres,
            "popularity": artist.popularity,
            "color": artist.color,
            "position": artist.position,
        },
        "neighbors": [
            {
                "id": n["id"],
                "name": neighbor_rows[n["id"]].name,
                "similarity": n["score"],
                "position": neighbor_rows[n["id"]].position,
            }
            for n in neighbors
            if n["id"] in neighbor_rows
        ],
    }


def _user_genre_weights(profile) -> dict[str, float]:
    """The user's genre distribution p, for calibration.

    Prefers the real affinity weights an import computed; falls back to a
    uniform split over declared favourites. Uniform is a weak prior but an
    honest one — it says "we know which genres, not in what proportion"
    rather than inventing a proportion.
    """
    insights = profile.insights or {}
    affinities = insights.get("genre_affinities") or []
    weights = {
        row["genre"]: float(row["weight"])
        for row in affinities
        if isinstance(row, dict) and row.get("genre") in set(GENRES)
        and float(row.get("weight") or 0) > 0
    }
    if weights:
        total = sum(weights.values())
        return {g: w / total for g, w in weights.items()}
    favourites = [g for g in (profile.favorite_genres or []) if g in set(GENRES)]
    if not favourites:
        return {}
    return {g: 1.0 / len(favourites) for g in favourites}


def _candidates(db: Session) -> list[Candidate]:
    rows = db.execute(select(Artist)).scalars().all()
    out = [
        Candidate(
            id=a.id,
            name=a.name,
            vector=tuple(store_vector(a)),
            genres=tuple(a.genres or ()),
            popularity=float(a.popularity or 0.0),
            extra=(("color", a.color), ("position", a.position)),
        )
        for a in rows
        if a.genres
    ]
    return sorted(out, key=lambda c: c.id)


def store_vector(artist: Artist) -> list[float]:
    """Taste vector for a catalogue artist, recomputed from its genres.

    Deliberately not read from the vector store: that file is a derived
    index that can be stale or absent (it lives on an ephemeral disk in
    production), and a recommendation silently built from a stale vector
    is far worse than one that costs a few microseconds of arithmetic.
    """
    weights = {g: 1.0 for g in (artist.genres or ())}
    return taste_vector([], features_from_weights(weights), weights=weights)


@router.get("/recommendations")
def recommendations(
    k: int = Query(12, ge=1, le=50),
    calibration: float = Query(
        DEFAULT_LAMBDA, ge=0.0, le=1.0,
        description="λ — how hard to match your genre mix. 0 = pure similarity.",
    ),
    discovery: float = Query(
        DEFAULT_TAIL_WEIGHT, ge=0.0, le=1.0,
        description="τ — how hard to push toward the long tail.",
    ),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Calibrated, explained recommendations.

    λ and τ are query parameters rather than constants so the UI can show
    the accuracy/diversity trade-off moving in real time — which is the
    whole argument the engine is making, and is far more convincing seen
    than described.
    """
    profile = user.music_profile
    if profile is None or not profile.taste_vector:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Build your music profile first"
        )

    pool = _candidates(db)
    if not pool:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The catalogue is empty — seed the database or run an import.",
        )

    weights = _user_genre_weights(profile)
    known = {artist_id(name) for name in (profile.favorite_artists or [])}

    # No interaction log exists, so the head/tail split uses catalogue
    # popularity as a stand-in. Stated here and in the response rather than
    # left implicit: it is a weaker basis than observed plays, and the
    # offline benchmark uses real interaction counts instead.
    tail = long_tail(
        [c.id for c in pool], {c.id: c.popularity for c in pool}
    )

    recs = recommend(
        profile.taste_vector,
        weights,
        pool,
        k=k,
        lambda_calibration=calibration,
        tail_weight=discovery,
        exclude=known,
        long_tail_set=tail,
    )

    return {
        "recommendations": [r.as_dict() for r in recs],
        "diagnostics": {
            **explain_list(recs, weights),
            "lambda": calibration,
            "tau": discovery,
            "candidate_pool": len(pool),
            "long_tail_basis": "catalogue popularity (no interaction log)",
        },
        "provenance": provenance(
            {"user": user.id, "k": k, "lambda": calibration, "tau": discovery},
            engine="calibrated-rerank",
        ),
    }
