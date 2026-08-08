from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_\.]+$")
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class OAuthIn(BaseModel):
    provider: str = Field(pattern=r"^(google|github|spotify)$")
    provider_uid: str
    email: EmailStr
    name: str | None = None
    avatar: str | None = None


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    display_name: str | None
    avatar_seed: str
    bio: str | None
    is_public: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthOut(BaseModel):
    user: UserOut
    tokens: TokensOut


class SessionOut(BaseModel):
    id: str
    user_agent: str | None
    ip: str | None
    created_at: datetime
    last_seen_at: datetime
    current: bool = False

    model_config = {"from_attributes": True}


class ProfilePatch(BaseModel):
    display_name: str | None = None
    bio: str | None = Field(default=None, max_length=500)
    is_public: bool | None = None
    avatar_seed: str | None = None


class MusicProfileIn(BaseModel):
    favorite_artists: list[str] = Field(default_factory=list, max_length=25)
    favorite_genres: list[str] = Field(default_factory=list, max_length=10)
    free_text: str | None = Field(default=None, max_length=2000)
    timeline: list[dict] = Field(default_factory=list, max_length=12)

    @field_validator("favorite_artists", "favorite_genres")
    @classmethod
    def strip_items(cls, v: list[str]) -> list[str]:
        return [s.strip() for s in v if s.strip()][:25]


class LyricsIn(BaseModel):
    text: str = Field(min_length=10, max_length=20000)


class PlaylistIn(BaseModel):
    titles: list[str] = Field(min_length=1, max_length=200)
