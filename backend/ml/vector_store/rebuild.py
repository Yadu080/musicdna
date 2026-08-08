"""Rebuild the vector stores from the database.

Free hosting tiers (Render, Fly, most container platforms) give you an
ephemeral filesystem: the .npy index files vanish on every restart. That
would silently break similar-user matching and recommendations.

The database is the source of truth — artist vectors are derivable from
the seeded genre data, and every user's taste vector is already stored on
their profile — so the index can always be reconstructed. This runs at
boot and is a no-op when the store is already warm.
"""

import logging

from sqlalchemy.orm import Session

from database.models import Artist, UserMusicProfile
from ml.taste import TASTE_DIM, features_from_genres, taste_vector
from ml.vector_store.store import get_store

logger = logging.getLogger(__name__)


def rebuild(db: Session) -> dict[str, int]:
    artists = db.query(Artist).all()
    artist_store = get_store("artists", dim=TASTE_DIM)
    rebuilt_artists = 0
    for artist in artists:
        if artist_store.get(artist.id) is None:
            features = features_from_genres(list(artist.genres or []))
            artist_store.upsert(artist.id, taste_vector(list(artist.genres or []), features))
            rebuilt_artists += 1

    profiles = (
        db.query(UserMusicProfile)
        .filter(UserMusicProfile.taste_vector.isnot(None))
        .all()
    )
    rebuilt_users = 0
    for profile in profiles:
        vector = list(profile.taste_vector or [])
        if not vector:
            continue
        user_store = get_store("users", dim=len(vector))
        if user_store.get(profile.user_id) is None:
            user_store.upsert(profile.user_id, vector)
            rebuilt_users += 1

    if rebuilt_artists or rebuilt_users:
        logger.info(
            "vector store rebuilt from database: %d artists, %d users",
            rebuilt_artists,
            rebuilt_users,
        )
    return {"artists": rebuilt_artists, "users": rebuilt_users}
