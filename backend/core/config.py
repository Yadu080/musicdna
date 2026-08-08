from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_prefix="MUSICDNA_", extra="ignore"
    )

    app_name: str = "MusicDNA API"
    debug: bool = True

    database_url: str = f"sqlite:///{BASE_DIR / 'musicdna.db'}"

    # ≥32 bytes: shorter HMAC keys are below the RFC 7518 recommendation
    jwt_secret: str = "musicdna-dev-secret-change-me-before-you-deploy-anything"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    # Shared secret NextAuth uses for the server-to-server /auth/oauth call.
    internal_api_key: str = "dev-internal-key-change-me"

    # Comma-separated in the environment, e.g.
    #   MUSICDNA_CORS_ORIGINS=https://your-app.vercel.app
    # Without the deployed frontend's origin here, every browser call is
    # blocked — this is the single most common deployment failure.
    # NoDecode: pydantic-settings would otherwise try to JSON-parse this
    # before the validator runs, so a plain comma-separated value errors.
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalise_db_url(cls, v: str) -> str:
        """Managed hosts hand out `postgres://` or `postgresql://`, which
        SQLAlchemy maps to psycopg2 — a driver this project doesn't ship.
        Point them at psycopg 3 so a pasted connection string just works."""
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # "off" forces classical rails everywhere (the dev default).
    ml: str = "off"
    data_dir: Path = BASE_DIR / "data"

    # Spotify — needed here for server-side token refresh. The authorize
    # redirect and code exchange happen in the Next.js app.
    spotify_client_id: str = ""
    spotify_client_secret: str = ""

    # Optional but strongly recommended. Spotify no longer gives genres or
    # popularity to development-mode apps, so genres come from open music
    # databases instead. Without this key the keyless MusicBrainz fallback
    # is used, which is rate limited to ~1 request/second.
    lastfm_api_key: str = ""

    # "off" skips all outbound genre lookups (used by the test suite, and
    # available to anyone who wants imports to stay purely local).
    genre_lookup: str = "on"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    return s
