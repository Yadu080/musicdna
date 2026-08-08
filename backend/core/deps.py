from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import decode_token
from database.db import get_db
from database.models import User, UserSession


def get_current_user(
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    payload = decode_token(authorization.removeprefix("Bearer "), "access")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.get(User, payload["sub"])
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User no longer exists")
    if sid := payload.get("sid"):
        session = db.get(UserSession, sid)
        if session is None or session.revoked_at is not None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session revoked")
        session.last_seen_at = datetime.now(timezone.utc)
        db.commit()
    return user


def require_internal_key(x_internal_key: str = Header(default="")) -> None:
    if x_internal_key != get_settings().internal_api_key:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid internal key")
