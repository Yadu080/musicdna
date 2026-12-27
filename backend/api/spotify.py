import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from api.connections import (
    LinkIn,
    get_connection,
    persist_profile,
    status_payload,
    store_connection,
    usable_token,
)
from core.deps import get_current_user
from database.db import get_db
from database.models import User
from services.genre_resolver import resolve as resolve_genres
from services.history_import import (
    HistoryParseError,
    as_artist_records,
    parse_export,
    summarize,
)
from services.sample_library import payload as sample_payload
from services.spotify_client import (
    SpotifyAuthError,
    SpotifyClient,
    exchange_refresh_token,
    stale_scopes,
)
from services.catalogue import ingest_artists
from services.spotify_import import artwork_urls, build_summary

logger = logging.getLogger("musicdna.spotify")
router = APIRouter(prefix="/spotify", tags=["spotify"])
PROVIDER = "spotify"


@router.get("/status")
def status_(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = get_connection(db, user, PROVIDER)
    payload = status_payload(conn)
    if conn is not None:
        payload["missing_scopes"] = sorted(stale_scopes(conn.scopes))
    return payload


@router.post("/link", status_code=204)
def link(
    body: LinkIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Store a Spotify data connection for the signed-in user. Called by
    the Next.js OAuth callback after it exchanges the authorization code."""
    store_connection(db, user, PROVIDER, body)


@router.delete("", status_code=204)
def disconnect(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    conn = get_connection(db, user, PROVIDER)
    if conn is not None:
        db.delete(conn)
        db.commit()


@router.post("/import/demo")
def import_demo(user: User = Depends(get_current_user)):
    """Run the real import pipeline over a synthetic library.

    For anyone without Spotify credentials configured. It computes exactly
    what a real import computes — same mapper, same weighting, same
    archetype logic — but over sample data, and it deliberately does NOT
    write to the user's profile. The response is flagged so the UI can say
    so plainly."""
    summary = build_summary(sample_payload())
    # The sample library has no real artwork behind it, so drop the
    # placeholder URLs rather than render broken images or imply a palette
    # was extracted from art that doesn't exist.
    for artist in summary["top_artists"]:
        artist["image"] = None
    summary["demo"] = True
    # Sample artists are fictionalised stand-ins. Ingesting them would put
    # artists nobody listens to into the shared catalogue and into every
    # other user's recommendations, so the key is dropped, not consumed.
    summary.pop("catalogue_entries", None)
    return summary


@router.post("/import")
async def import_library(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Read the user's Spotify listening history and rebuild their DNA."""
    conn = get_connection(db, user, PROVIDER)
    if conn is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "No Spotify connection — connect Spotify first"
        )

    try:
        token = await usable_token(
            conn, db, exchange_refresh_token, SpotifyAuthError
        )
        client = SpotifyClient(token, conn.scopes)
        raw = await client.fetch_all(depth="deep")
        images = await SpotifyClient.fetch_images(artwork_urls(raw))
    except SpotifyAuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    except Exception as exc:  # network, rate limit, malformed payload
        logger.exception("spotify import failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Spotify request failed: {exc}"
        ) from exc

    if not any(raw["artists"].values()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Spotify returned no top artists for this account — there isn't "
            "enough listening history yet to build a profile.",
        )

    # Spotify stopped sending `genres` and `popularity` to development-mode
    # apps, so resolve them from open music databases, most-played first.
    # Results are cached, making repeat imports far cheaper.
    priority_names: list[str] = []
    for tr in ("medium_term", "short_term", "long_term"):
        priority_names += [
            a.get("name", "") for a in raw["artists"].get(tr, []) if a.get("name")
        ]
    priority_names += [
        a.get("name", "") for a in raw.get("followed_artists", []) if a.get("name")
    ]
    try:
        resolved = await resolve_genres(db, priority_names)
    except Exception:
        logger.exception("genre resolution failed; continuing without it")
        resolved = {}

    existing = user.music_profile
    summary = build_summary(
        raw,
        images,
        free_text=existing.free_text if existing else None,
        resolved_genres=resolved,
    )
    summary["genre_source"] = "resolver" if resolved else "none"

    # Fold this account's artists into the shared catalogue before the
    # profile is written. Without this the recommender draws only from the
    # 118 seeded artists, so an account built on pop and Bollywood gets
    # recommended ambient drone — and the galaxy shows a constellation of
    # strangers. Ingestion is best-effort: a failure here must not cost the
    # user their import, which is the expensive part.
    try:
        summary["catalogue"] = ingest_artists(
            db, summary.get("catalogue_entries") or [], source=PROVIDER
        )
    except Exception:
        logger.exception("catalogue ingestion failed; profile import continues")
        summary["catalogue"] = {"added": 0, "updated": 0, "error": True}
    summary.pop("catalogue_entries", None)

    persist_profile(db, user, summary, source=PROVIDER)

    conn.last_import_at = datetime.now(timezone.utc)
    db.commit()

    # A connection made before a scope existed still works, it just reads
    # less. Tell the UI so it can offer a reconnect instead of quietly
    # returning a thinner profile.
    summary["missing_scopes"] = sorted(stale_scopes(conn.scopes))
    summary["provider"] = PROVIDER
    return summary


@router.post("/import/history")
async def import_history(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Import Spotify's GDPR data export — the only complete listening history.

    The Web API caps recently-played at 50 rows and blocks playlist
    contents entirely, so years of history can only come from the export
    Spotify emails you (Account → Privacy → Download your data).
    """
    data = await file.read()
    if len(data) > 80 * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "Export files are capped at 80 MB"
        )
    try:
        rows = parse_export(data, file.filename or "")
        history = summarize(rows)
    except HistoryParseError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    artists = as_artist_records(history)
    resolved = await resolve_genres(db, [a["name"] for a in artists])

    # Reuse the whole import pipeline by presenting history as ranked
    # "top artists" — the ranking is by listening time, which is stronger
    # evidence than anything the API offers.
    payload = {
        "me": {"display_name": user.display_name or user.username},
        "artists": {
            "long_term": artists,
            "medium_term": artists[:100],
            "short_term": artists[:50],
        },
        "tracks": {"long_term": [], "medium_term": [], "short_term": []},
    }
    existing = user.music_profile
    summary = build_summary(
        payload,
        free_text=existing.free_text if existing else None,
        resolved_genres=resolved,
    )
    summary["history"] = history
    try:
        summary["catalogue"] = ingest_artists(
            db, summary.get("catalogue_entries") or [], source="spotify-history"
        )
    except Exception:
        logger.exception("catalogue ingestion failed; history import continues")
        summary["catalogue"] = {"added": 0, "updated": 0, "error": True}
    summary.pop("catalogue_entries", None)
    summary["sources"] = {
        "streaming_history_plays": history["stats"]["plays_counted"],
        "distinct_artists": history["stats"]["distinct_artists"],
        "distinct_tracks": history["stats"]["distinct_tracks"],
        "total_hours": history["stats"]["total_hours"],
        "years_covered": history["stats"]["years_covered"],
    }
    persist_profile(db, user, summary, source="spotify-history")
    summary["provider"] = "spotify-history"
    return summary
