"""Shared plumbing for provider data connections.

Storing a connection, encrypting its tokens, refreshing them on expiry and
writing the resulting profile is the same work regardless of which service
the data came from, so it lives here once. The table is keyed by
(user, provider) so a second source can be added without touching this.
"""

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.crypto import decrypt, encrypt
from database.models import ProviderConnection, User, UserMusicProfile
from ml.vector_store.store import get_store

logger = logging.getLogger("musicdna.connections")


class LinkIn(BaseModel):
    external_id: str
    display_name: str | None = None
    access_token: str
    refresh_token: str
    expires_in: int = Field(default=3600, ge=1, le=86400)
    scopes: str = ""


def get_connection(
    db: Session, user: User, provider: str
) -> ProviderConnection | None:
    return db.get(ProviderConnection, {"user_id": user.id, "provider": provider})


def status_payload(conn: ProviderConnection | None) -> dict[str, Any]:
    if conn is None:
        return {"connected": False}
    return {
        "connected": True,
        "provider": conn.provider,
        "display_name": conn.display_name,
        "external_id": conn.external_id,
        "connected_at": conn.connected_at.isoformat(),
        "last_import_at": conn.last_import_at.isoformat()
        if conn.last_import_at
        else None,
        "scopes": conn.scopes,
    }


def store_connection(
    db: Session, user: User, provider: str, body: LinkIn
) -> None:
    conn = get_connection(db, user, provider) or ProviderConnection(
        user_id=user.id, provider=provider
    )
    conn.external_id = body.external_id
    conn.display_name = body.display_name
    conn.access_token = encrypt(body.access_token)
    conn.refresh_token = encrypt(body.refresh_token)
    conn.expires_at = datetime.now(timezone.utc) + timedelta(seconds=body.expires_in)
    conn.scopes = body.scopes[:512]
    conn.connected_at = datetime.now(timezone.utc)
    db.merge(conn)
    db.commit()


async def usable_token(
    conn: ProviderConnection,
    db: Session,
    refresh: Callable[[str], Awaitable[dict[str, Any]]],
    on_missing: type[Exception],
) -> str:
    """Return a live access token, refreshing when it has expired."""
    expires_at = conn.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at > datetime.now(timezone.utc) + timedelta(seconds=60):
        token = decrypt(conn.access_token)
        if token:
            return token

    refresh_token = decrypt(conn.refresh_token)
    if not refresh_token:
        raise on_missing("Stored credentials could not be read — reconnect")
    payload = await refresh(refresh_token)
    conn.access_token = encrypt(payload["access_token"])
    if payload.get("refresh_token"):
        conn.refresh_token = encrypt(payload["refresh_token"])
    conn.expires_at = payload["expires_at"]
    db.commit()
    return payload["access_token"]


INSIGHT_KEYS = (
    "genre_affinities",
    "genre_coverage",
    "obscurity",
    "drift",
    "eras",
    "top_artists",
    "top_tracks",
    "playlist_read",
    "palette",
    "counts",
    "sources",
    "spotify",
)


def persist_profile(
    db: Session, user: User, summary: dict[str, Any], source: str
) -> None:
    """Write an import summary into the profile the rest of the app reads."""
    profile = user.music_profile or UserMusicProfile(user_id=user.id)
    profile.favorite_artists = summary["favorite_artists"]
    profile.favorite_genres = summary["favorite_genres"]
    profile.audio_features = summary["audio_features"]
    profile.personality = summary["personality"]
    profile.taste_vector = summary["taste_vector"]
    profile.timeline = summary["timeline"]
    profile.source = source
    profile.insights = {k: summary[k] for k in INSIGHT_KEYS if k in summary}
    db.merge(profile)
    db.commit()

    get_store("users", dim=len(summary["taste_vector"])).upsert(
        user.id, summary["taste_vector"]
    )

