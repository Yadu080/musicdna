"""Shared test setup.

pytest imports conftest before any test module, so this is the one place
that can redirect the database and vector store away from the developer's
real dev data before `main` is imported.
"""

import os
import pathlib
import sys
import tempfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))

_TMP = tempfile.mkdtemp(prefix="musicdna-test-")
os.environ["MUSICDNA_DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["MUSICDNA_ML"] = "off"
# Tests must never reach MusicBrainz or Last.fm.
os.environ["MUSICDNA_GENRE_LOOKUP"] = "off"
os.environ["MUSICDNA_JWT_SECRET"] = "test-secret-for-fernet-and-jwt-at-least-32-bytes"
os.environ["MUSICDNA_SPOTIFY_CLIENT_ID"] = "test-client-id"
os.environ["MUSICDNA_SPOTIFY_CLIENT_SECRET"] = "test-client-secret"

from core.config import get_settings  # noqa: E402

get_settings.cache_clear()
get_settings().data_dir = pathlib.Path(_TMP)

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth_headers(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "t@t.dev", "username": "tester", "password": "password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}
