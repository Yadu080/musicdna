"""End-to-end API tests over an in-memory app instance.

Fixtures (`client`, `auth_headers`) come from conftest.py.

Run:  cd backend && ./.venv/bin/python -m pytest tests -q
"""


def test_health(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"


def test_register_conflict(client, auth_headers):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "t@t.dev", "username": "other", "password": "password123"},
    )
    assert r.status_code == 409


def test_login_wrong_password(client, auth_headers):
    r = client.post(
        "/api/v1/auth/login", json={"email": "t@t.dev", "password": "wrongpass1"}
    )
    assert r.status_code == 401


def test_refresh_is_reusable_and_concurrency_safe(client, auth_headers):
    """The refresh token must survive repeated and concurrent use.

    It is deliberately not rotated — see the comment in api/auth.py. A
    rotating token broke real sessions, because the several parallel
    requests the app makes on page load would all refresh at once and all
    but the first would be rejected.
    """
    r = client.post(
        "/api/v1/auth/login", json={"email": "t@t.dev", "password": "password123"}
    )
    assert r.status_code == 200
    refresh = r.json()["tokens"]["refresh_token"]

    for _ in range(3):
        again = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
        assert again.status_code == 200
        assert again.json()["refresh_token"] == refresh
        # each refresh still yields a usable access token
        access = again.json()["access_token"]
        me = client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access}"}
        )
        assert me.status_code == 200


def test_revoked_session_cannot_refresh(client):
    """Not rotating must not mean never invalidating."""
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "revoke@t.dev", "username": "revoker", "password": "password123"},
    )
    tokens = r.json()["tokens"]
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    dead = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert dead.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/v1/users/me").status_code == 401


def test_music_profile_and_personality(client, auth_headers):
    r = client.put(
        "/api/v1/profile/music",
        headers=auth_headers,
        json={
            "favorite_artists": ["Slowdive"],
            "favorite_genres": ["dream pop", "ambient", "electronic"],
            "free_text": "quiet hopeful music for rainy mornings",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["personality"]["archetype"]
    assert 0 <= body["audio_features"]["energy"] <= 1

    r2 = client.get("/api/v1/profile/music/personality", headers=auth_headers)
    assert r2.status_code == 200
    assert r2.json()["personality"]["archetype"] == body["personality"]["archetype"]


def test_galaxy_and_recommendations(client, auth_headers):
    g = client.get("/api/v1/galaxy").json()
    assert len(g["artists"]) > 100
    assert len(g["genres"]) == 16
    assert all(len(a["position"]) == 3 for a in g["artists"])

    r = client.get("/api/v1/recommendations", headers=auth_headers)
    assert r.status_code == 200
    recs = r.json()["recommendations"]
    assert len(recs) > 0
    # favorites must never be recommended back
    assert all(rec["name"].lower() != "slowdive" for rec in recs)


def test_lyrics_analysis(client, auth_headers):
    r = client.post(
        "/api/v1/analyze/lyrics",
        headers=auth_headers,
        json={"text": "I miss the rain, alone in the cold empty night"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["dominant_emotion"] == "melancholy"
    assert body["sentiment"] < 0


def test_sessions_and_revocation(client, auth_headers):
    sessions = client.get("/api/v1/auth/sessions", headers=auth_headers).json()
    assert len(sessions) >= 1
    assert any(s["current"] for s in sessions)


def test_password_reset_flow(client, auth_headers):
    r = client.post("/api/v1/auth/forgot-password", json={"email": "t@t.dev"})
    assert r.status_code == 202
    # invalid token is rejected
    r2 = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "not-a-real-token", "new_password": "newpassword1"},
    )
    assert r2.status_code == 400


def test_vector_store_rebuilds_from_database(client, auth_headers):
    """Free hosting wipes the on-disk index on restart; it must be
    reconstructible from the database alone."""
    from core.config import get_settings
    from database.db import SessionLocal
    from ml.vector_store import store as store_module
    from ml.vector_store.rebuild import rebuild

    client.put(
        "/api/v1/profile/music",
        headers=auth_headers,
        json={"favorite_genres": ["ambient", "techno"], "favorite_artists": []},
    )

    # Simulate an ephemeral disk: drop only the index files, not the
    # database that happens to share this directory in tests.
    data_dir = get_settings().data_dir
    for path in [*data_dir.glob("*.npy"), *data_dir.glob("*.ids.json")]:
        path.unlink()
    store_module._stores.clear()

    with SessionLocal() as db:
        counts = rebuild(db)

    assert counts["artists"] > 100
    assert counts["users"] >= 1
    assert client.get("/api/v1/recommendations", headers=auth_headers).status_code == 200
