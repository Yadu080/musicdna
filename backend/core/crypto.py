"""Symmetric encryption for third-party OAuth tokens at rest.

A Spotify refresh token is a long-lived key to someone's listening
history; it does not belong in the database as plaintext. The Fernet key
is derived from the app's JWT secret, so rotating that secret invalidates
stored connections (users simply reconnect).
"""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from core.config import get_settings


@lru_cache
def _fernet() -> Fernet:
    digest = hashlib.sha256(get_settings().jwt_secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str | None:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return None
