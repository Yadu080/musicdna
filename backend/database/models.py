import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    avatar_seed: Mapped[str] = mapped_column(String(64), default=_uuid)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    oauth_accounts: Mapped[list["OAuthAccount"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    music_profile: Mapped["UserMusicProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class OAuthAccount(Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "provider_uid"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String(32))
    provider_uid: Mapped[str] = mapped_column(String(255))

    user: Mapped[User] = relationship(back_populates="oauth_accounts")


class UserSession(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    refresh_hash: Mapped[str] = mapped_column(String(64), index=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    genres: Mapped[list] = mapped_column(JSON, default=list)
    popularity: Mapped[float] = mapped_column(Float, default=0.5)
    color: Mapped[str] = mapped_column(String(64), default="oklch(0.85 0.05 80)")
    position: Mapped[list] = mapped_column(JSON, default=list)
    embedding_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Genre(Base):
    __tablename__ = "genres"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    parent_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    position: Mapped[list] = mapped_column(JSON, default=list)


class ArtistRelation(Base):
    __tablename__ = "artist_relations"

    from_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    to_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    weight: Mapped[float] = mapped_column(Float, default=0.0)


class UserMusicProfile(Base):
    __tablename__ = "user_music_profiles"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"), primary_key=True
    )
    favorite_artists: Mapped[list] = mapped_column(JSON, default=list)
    favorite_genres: Mapped[list] = mapped_column(JSON, default=list)
    free_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_features: Mapped[dict] = mapped_column(JSON, default=dict)
    personality: Mapped[dict] = mapped_column(JSON, default=dict)
    taste_vector: Mapped[list] = mapped_column(JSON, default=list)
    timeline: Mapped[list] = mapped_column(JSON, default=list)
    # "manual" (taste survey) or "spotify" (imported listening history)
    source: Mapped[str] = mapped_column(String(16), default="manual")
    # Spotify-derived extras: affinities, obscurity, drift, palette, eras
    insights: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="music_profile")


class ArtistGenreCache(Base):
    """Genres resolved from outside the streaming provider.

    Spotify stopped returning `genres` and `popularity` on artist objects
    to development-mode apps, so genre signal has to come from elsewhere
    (MusicBrainz, optionally Last.fm). Those lookups are slow and rate
    limited, so every answer is cached here permanently and keyed by
    lowercase artist name — the only identifier the providers agree on.
    """

    __tablename__ = "artist_genre_cache"

    name_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(160))
    genres: Mapped[list] = mapped_column(JSON, default=list)
    # Listener count where the source provides one — the replacement for
    # Spotify's popularity score. None means "unknown", never zero.
    listeners: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(24), default="unknown")
    resolved_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ProviderConnection(Base):
    """A data connection, distinct from identity. Signing in with a
    provider and granting MusicDNA read access to your listening history
    are different acts with different consequences.

    One row per (user, provider), so Spotify and YouTube coexist.
    """

    __tablename__ = "provider_connections"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(16), primary_key=True)
    external_id: Mapped[str] = mapped_column(String(64))
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # Fernet-encrypted at rest — see core/crypto.py
    access_token: Mapped[str] = mapped_column(Text)
    refresh_token: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    scopes: Mapped[str] = mapped_column(String(512), default="")
    connected_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    last_import_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship()


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    input_meta: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Follow(Base):
    __tablename__ = "follows"

    follower_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    followee_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
