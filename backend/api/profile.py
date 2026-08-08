from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.schemas import MusicProfileIn
from core.deps import get_current_user
from database.db import get_db
from database.models import User, UserMusicProfile
from ml.nlp.emotion import analyze_text
from ml.taste import features_from_genres, personality, taste_vector
from ml.vector_store.store import get_store

router = APIRouter(prefix="/profile", tags=["profile"])


@router.put("/music")
def update_music_profile(
    body: MusicProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    genres = [g.lower() for g in body.favorite_genres]
    features = features_from_genres(genres)

    sentiment = 0.0
    dominant_emotion = None
    if body.free_text:
        text_result = analyze_text(body.free_text)
        sentiment = text_result["sentiment"]
        dominant_emotion = text_result["dominant_emotion"]

    vector = taste_vector(genres, features, sentiment)
    dna = personality(features, genres, dominant_emotion)

    profile = user.music_profile or UserMusicProfile(user_id=user.id)
    profile.favorite_artists = body.favorite_artists
    profile.favorite_genres = genres
    profile.free_text = body.free_text
    profile.audio_features = features
    profile.personality = dna
    profile.taste_vector = vector
    profile.timeline = body.timeline
    db.merge(profile)
    db.commit()

    get_store("users", dim=len(vector)).upsert(user.id, vector)

    return {
        "audio_features": features,
        "personality": dna,
        "taste_vector_dim": len(vector),
    }


@router.get("/music/personality")
def get_personality(user: User = Depends(get_current_user)):
    profile = user.music_profile
    if profile is None or not profile.personality:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "No music profile yet — add favorite artists and genres first",
        )
    return {
        "personality": profile.personality,
        "audio_features": profile.audio_features,
        "favorite_artists": profile.favorite_artists,
        "favorite_genres": profile.favorite_genres,
        "timeline": profile.timeline,
    }
