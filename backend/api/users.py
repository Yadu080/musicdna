from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.schemas import ProfilePatch, UserOut
from core.deps import get_current_user
from database.db import get_db
from database.models import Follow, User, UserMusicProfile
from ml.taste import compatibility
from ml.vector_store.store import get_store

router = APIRouter(prefix="/users", tags=["users"])


def _music_profile_out(profile: UserMusicProfile | None) -> dict | None:
    if profile is None:
        return None
    return {
        "favorite_artists": profile.favorite_artists,
        "favorite_genres": profile.favorite_genres,
        "free_text": profile.free_text,
        "audio_features": profile.audio_features,
        "personality": profile.personality,
        "timeline": profile.timeline,
        "source": profile.source,
        "insights": profile.insights or None,
        "updated_at": profile.updated_at.isoformat(),
    }


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    followers = db.query(Follow).filter(Follow.followee_id == user.id).count()
    following = db.query(Follow).filter(Follow.follower_id == user.id).count()
    return {
        "user": UserOut.model_validate(user),
        "music_profile": _music_profile_out(user.music_profile),
        "followers": followers,
        "following": following,
    }


@router.patch("/me", response_model=UserOut)
def update_me(
    body: ProfilePatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    return UserOut.model_validate(user)


@router.get("/me/matches")
def matches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Similar-user matching over the taste-vector store."""
    profile = user.music_profile
    if profile is None or not profile.taste_vector:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Build your music profile first"
        )
    store = get_store("users", dim=len(profile.taste_vector))
    hits = store.search(profile.taste_vector, k=10, exclude=user.id)
    out = []
    for hit in hits:
        other = db.get(User, hit["id"])
        if other is None or not other.is_public:
            continue
        out.append(
            {
                "user": UserOut.model_validate(other),
                "similarity": hit["score"],
                "archetype": (other.music_profile.personality or {}).get("archetype")
                if other.music_profile
                else None,
            }
        )
    return {"matches": out}


@router.get("/{username}")
def public_profile(
    username: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    other = db.query(User).filter(User.username == username.lower()).first()
    if other is None or (not other.is_public and other.id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    is_following = (
        db.get(Follow, {"follower_id": user.id, "followee_id": other.id}) is not None
    )
    return {
        "user": UserOut.model_validate(other),
        "music_profile": _music_profile_out(other.music_profile),
        "is_following": is_following,
    }


@router.post("/me/follow/{user_id}", status_code=204)
def follow(
    user_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot follow yourself")
    if db.get(User, user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if db.get(Follow, {"follower_id": user.id, "followee_id": user_id}) is None:
        db.add(Follow(follower_id=user.id, followee_id=user_id))
        db.commit()


@router.delete("/me/follow/{user_id}", status_code=204)
def unfollow(
    user_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Follow, {"follower_id": user.id, "followee_id": user_id})
    if row is not None:
        db.delete(row)
        db.commit()


@router.get("/{a}/compat/{b}")
def compat(
    a: str,
    b: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = []
    for username in (a, b):
        u = db.query(User).filter(User.username == username.lower()).first()
        if u is None or u.music_profile is None or not u.music_profile.taste_vector:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, f"No music profile for '{username}'"
            )
        users.append(u)
    pa, pb = users[0].music_profile, users[1].music_profile
    result = compatibility(
        pa.taste_vector,
        pb.taste_vector,
        set(pa.favorite_artists) | set(pa.favorite_genres),
        set(pb.favorite_artists) | set(pb.favorite_genres),
    )
    return {
        "a": users[0].username,
        "b": users[1].username,
        **result,
    }
