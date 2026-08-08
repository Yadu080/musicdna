import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from api.schemas import (
    AuthOut,
    ForgotPasswordIn,
    LoginIn,
    OAuthIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    TokensOut,
    UserOut,
)
from core.deps import get_current_user, require_internal_key
from core.security import (
    create_token,
    decode_token,
    hash_password,
    random_token,
    sha256,
    verify_password,
)
from database.db import get_db
from database.models import OAuthAccount, PasswordReset, User, UserSession

logger = logging.getLogger("musicdna.auth")
router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_tokens(db: Session, user: User, request: Request) -> TokensOut:
    session = UserSession(
        user_id=user.id,
        refresh_hash="pending",
        user_agent=(request.headers.get("user-agent") or "")[:512],
        ip=request.client.host if request.client else None,
    )
    db.add(session)
    db.flush()
    refresh = create_token(user.id, "refresh", session.id)
    session.refresh_hash = sha256(refresh)
    db.commit()
    return TokensOut(
        access_token=create_token(user.id, "access", session.id),
        refresh_token=refresh,
    )


def _unique_username(db: Session, base: str) -> str:
    candidate = "".join(c for c in base.lower() if c.isalnum() or c in "._") or "listener"
    candidate = candidate[:24]
    name, n = candidate, 1
    while db.query(User).filter(User.username == name).first() is not None:
        n += 1
        name = f"{candidate}{n}"
    return name


@router.post("/register", response_model=AuthOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    if db.query(User).filter(User.username == body.username.lower()).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Username taken")
    user = User(
        email=body.email.lower(),
        username=body.username.lower(),
        password_hash=hash_password(body.password),
        display_name=body.username,
    )
    db.add(user)
    db.commit()
    return AuthOut(user=UserOut.model_validate(user), tokens=_issue_tokens(db, user, request))


@router.post("/login", response_model=AuthOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if user is None or user.password_hash is None or not verify_password(
        body.password, user.password_hash
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return AuthOut(user=UserOut.model_validate(user), tokens=_issue_tokens(db, user, request))


@router.post(
    "/oauth", response_model=AuthOut, dependencies=[Depends(require_internal_key)]
)
def oauth(body: OAuthIn, request: Request, db: Session = Depends(get_db)):
    """Called server-to-server by NextAuth after the provider verified the
    user. Finds or creates the account and returns backend tokens."""
    account = (
        db.query(OAuthAccount)
        .filter(
            OAuthAccount.provider == body.provider,
            OAuthAccount.provider_uid == body.provider_uid,
        )
        .first()
    )
    if account:
        user = db.get(User, account.user_id)
    else:
        user = db.query(User).filter(User.email == body.email.lower()).first()
        if user is None:
            user = User(
                email=body.email.lower(),
                username=_unique_username(db, body.name or body.email.split("@")[0]),
                display_name=body.name,
            )
            db.add(user)
            db.flush()
        db.add(
            OAuthAccount(
                user_id=user.id, provider=body.provider, provider_uid=body.provider_uid
            )
        )
        db.commit()
    return AuthOut(user=UserOut.model_validate(user), tokens=_issue_tokens(db, user, request))


@router.post("/refresh", response_model=TokensOut)
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    payload = decode_token(body.refresh_token, "refresh")
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    session = db.get(UserSession, payload.get("sid") or "")
    if (
        session is None
        or session.revoked_at is not None
        or session.refresh_hash != sha256(body.refresh_token)
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session revoked")
    # The refresh token is deliberately NOT rotated.
    #
    # Rotation is good practice when the client can reliably persist the
    # new token. Ours cannot: NextAuth reads its JWT inside route handlers
    # that return redirects, and those responses don't write an updated
    # session cookie — so a rotated token is issued, the old one is
    # invalidated server-side, and the browser is left holding a key that
    # no longer works. Concurrent requests made it worse: several would
    # refresh at once, the first would rotate, and the rest would 401.
    #
    # Security still holds without rotation: the token is bound to a
    # session row that can be revoked, expires on its own, and is stored
    # encrypted inside the NextAuth cookie.
    session.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return TokensOut(
        access_token=create_token(session.user_id, "access", session.id),
        refresh_token=body.refresh_token,
    )


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    payload = decode_token(token, "access") or {}
    if sid := payload.get("sid"):
        session = db.get(UserSession, sid)
        if session and session.user_id == user.id:
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotPasswordIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if user is not None:
        token = random_token()
        db.add(
            PasswordReset(
                user_id=user.id,
                token_hash=sha256(token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        db.commit()
        # Dev mail transport: the reset link goes to the server log.
        logger.warning(
            "PASSWORD RESET for %s: http://localhost:3000/reset-password?token=%s",
            user.email,
            token,
        )
    return {"detail": "If that address exists, a reset link has been sent."}


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    pr = (
        db.query(PasswordReset)
        .filter(PasswordReset.token_hash == sha256(body.token))
        .first()
    )
    if pr is None or pr.used_at is not None or pr.expires_at.replace(
        tzinfo=timezone.utc
    ) < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired reset link")
    user = db.get(User, pr.user_id)
    user.password_hash = hash_password(body.new_password)
    pr.used_at = now
    # revoke every session — password change logs out all devices
    for s in user.sessions:
        if s.revoked_at is None:
            s.revoked_at = now
    db.commit()


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    current_sid = (decode_token(token, "access") or {}).get("sid")
    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.last_seen_at.desc())
        .all()
    )
    return [
        SessionOut.model_validate(s).model_copy(update={"current": s.id == current_sid})
        for s in sessions
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.get(UserSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()
