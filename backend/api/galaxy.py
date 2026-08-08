from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.deps import get_current_user
from database.db import get_db
from database.models import Artist, ArtistRelation, Genre, User
from ml.taste import GENRE_HUES
from ml.vector_store.store import get_store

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


@router.get("/recommendations")
def recommendations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    profile = user.music_profile
    if profile is None or not profile.taste_vector:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Build your music profile first"
        )
    store = get_store("artists", dim=22)
    hits = store.search(profile.taste_vector, k=24)
    rows = {a.id: a for a in db.query(Artist).filter(Artist.id.in_([h["id"] for h in hits])).all()}
    known = {name.lower() for name in profile.favorite_artists}
    recs = []
    for hit in hits:
        artist = rows.get(hit["id"])
        if artist is None or artist.name.lower() in known:
            continue
        # blend: taste similarity, small popularity prior, genre overlap bonus
        overlap = len(set(artist.genres) & set(profile.favorite_genres))
        score = 0.75 * hit["score"] + 0.15 * artist.popularity + 0.10 * min(overlap / 2, 1)
        recs.append(
            {
                "id": artist.id,
                "name": artist.name,
                "genres": artist.genres,
                "color": artist.color,
                "position": artist.position,
                "score": round(score, 4),
                "because": f"close to your taste vector"
                + (f" · shares {overlap} genre{'s' if overlap != 1 else ''}" if overlap else ""),
            }
        )
    recs.sort(key=lambda r: -r["score"])
    return {"recommendations": recs[:12]}
