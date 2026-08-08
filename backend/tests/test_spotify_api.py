"""Route-level tests for the Spotify connection.

The OAuth redirect itself lives in the Next.js app and can't be exercised
here, but everything downstream of it can: token storage and encryption,
refresh-on-expiry, the import writing a real profile, and the failure
modes a user can actually hit.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fixtures import spotify as fx

from core.crypto import decrypt
from database.db import SessionLocal
from database.models import ProviderConnection, User
from services.spotify_client import SpotifyAuthError


@pytest.fixture
def linked(client, auth_headers):
    """A user with a stored Spotify connection."""
    r = client.post(
        "/api/v1/spotify/link",
        headers=auth_headers,
        json={
            "external_id": "nova_listener",
            "display_name": "Nova",
            "access_token": "access-abc",
            "refresh_token": "refresh-xyz",
            "expires_in": 3600,
            "scopes": "user-top-read playlist-read-private",
        },
    )
    assert r.status_code == 204
    yield
    client.delete("/api/v1/spotify", headers=auth_headers)


def _user_id(email: str = "t@t.dev") -> str:
    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).first().id


def test_status_when_not_connected(client, auth_headers):
    assert client.get("/api/v1/spotify/status", headers=auth_headers).json() == {
        "connected": False
    }


def test_link_requires_auth(client):
    r = client.post("/api/v1/spotify/link", json={
        "external_id": "x", "access_token": "a", "refresh_token": "b"
    })
    assert r.status_code == 401


def test_link_then_status(client, auth_headers, linked):
    body = client.get("/api/v1/spotify/status", headers=auth_headers).json()
    assert body["connected"] is True
    assert body["display_name"] == "Nova"
    assert body["last_import_at"] is None


def test_tokens_are_encrypted_at_rest(client, auth_headers, linked):
    with SessionLocal() as db:
        conn = db.get(ProviderConnection, {"user_id": _user_id(), "provider": "spotify"})
        assert conn.refresh_token != "refresh-xyz"
        assert "refresh-xyz" not in conn.refresh_token
        assert decrypt(conn.refresh_token) == "refresh-xyz"
        assert decrypt(conn.access_token) == "access-abc"


def test_import_without_connection_is_409(client, auth_headers):
    r = client.post("/api/v1/spotify/import", headers=auth_headers)
    assert r.status_code == 409


def test_import_builds_profile(client, auth_headers, linked, monkeypatch):
    async def fake_fetch_all(self, depth="deep"):
        return fx.payload()

    async def fake_images(urls):
        return []

    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_all", fake_fetch_all
    )
    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_images", staticmethod(fake_images)
    )

    r = client.post("/api/v1/spotify/import", headers=auth_headers)
    assert r.status_code == 200
    summary = r.json()
    assert summary["personality"]["archetype"]
    assert summary["counts"]["artists"] > 0
    assert summary["genre_affinities"]

    # the profile the rest of the app reads must be updated
    me = client.get("/api/v1/users/me", headers=auth_headers).json()
    profile = me["music_profile"]
    assert profile["favorite_artists"]
    assert profile["timeline"][0]["era"] == "The foundation"

    # and the connection records the import
    status = client.get("/api/v1/spotify/status", headers=auth_headers).json()
    assert status["last_import_at"] is not None


def test_import_refreshes_an_expired_token(client, auth_headers, linked, monkeypatch):
    with SessionLocal() as db:
        conn = db.get(ProviderConnection, {"user_id": _user_id(), "provider": "spotify"})
        conn.expires_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()

    called = {"refresh": False}

    async def fake_refresh(refresh_token):
        assert refresh_token == "refresh-xyz"
        called["refresh"] = True
        return {
            "access_token": "fresh-access",
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
        }

    async def fake_fetch_all(self, depth="deep"):
        assert self.access_token == "fresh-access"
        return fx.payload()

    async def fake_images(urls):
        return []

    monkeypatch.setattr("api.spotify.exchange_refresh_token", fake_refresh)
    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_all", fake_fetch_all
    )
    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_images", staticmethod(fake_images)
    )

    r = client.post("/api/v1/spotify/import", headers=auth_headers)
    assert r.status_code == 200
    assert called["refresh"] is True


def test_revoked_access_returns_401(client, auth_headers, linked, monkeypatch):
    async def fake_fetch_all(self, depth="deep"):
        raise SpotifyAuthError("Spotify rejected the access token")

    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_all", fake_fetch_all
    )
    r = client.post("/api/v1/spotify/import", headers=auth_headers)
    assert r.status_code == 401


def test_account_with_no_history_is_422(client, auth_headers, linked, monkeypatch):
    async def fake_fetch_all(self, depth="deep"):
        return fx.payload(long_term=[], medium_term=[], short_term=[])

    monkeypatch.setattr(
        "services.spotify_client.SpotifyClient.fetch_all", fake_fetch_all
    )
    r = client.post("/api/v1/spotify/import", headers=auth_headers)
    assert r.status_code == 422
    assert "listening history" in r.json()["error"]["detail"]


def test_disconnect_removes_connection(client, auth_headers, linked):
    assert client.delete("/api/v1/spotify", headers=auth_headers).status_code == 204
    assert (
        client.get("/api/v1/spotify/status", headers=auth_headers).json()["connected"]
        is False
    )


def test_demo_import_runs_the_real_pipeline(client, auth_headers):
    """The sample preview must use the same engine — and must not write
    sample data into the user's real profile."""
    before = client.get("/api/v1/users/me", headers=auth_headers).json()

    r = client.post("/api/v1/spotify/import/demo", headers=auth_headers)
    assert r.status_code == 200
    summary = r.json()
    assert summary["demo"] is True
    assert summary["personality"]["archetype"]
    assert summary["genre_affinities"]

    after = client.get("/api/v1/users/me", headers=auth_headers).json()
    assert after["music_profile"] == before["music_profile"]


def test_demo_import_requires_auth(client):
    assert client.post("/api/v1/spotify/import/demo").status_code == 401
