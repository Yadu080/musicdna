from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from api.schemas import LyricsIn, PlaylistIn
from core.deps import get_current_user
from database.db import get_db
from database.models import Analysis, User
from ml.audio.features import analyze_audio
from ml.cv.palette import analyze_image
from ml.nlp.emotion import analyze_text
from ml.nlp.playlist import analyze_playlist_titles

router = APIRouter(prefix="/analyze", tags=["analyze"])

_MAX_UPLOAD = 15 * 1024 * 1024


def _save(db: Session, user: User, kind: str, meta: dict, result: dict) -> str:
    row = Analysis(user_id=user.id, kind=kind, input_meta=meta, result=result)
    db.add(row)
    db.commit()
    return row.id


@router.post("/lyrics")
def lyrics(
    body: LyricsIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = analyze_text(body.text)
    result.pop("embedding", None)  # not part of the API response
    analysis_id = _save(db, user, "lyrics", {"chars": len(body.text)}, result)
    return {"analysis_id": analysis_id, **result}


@router.post("/image")
async def image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    if len(data) > _MAX_UPLOAD:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Max 15 MB")
    try:
        result = analyze_image(data)
    except Exception:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Could not decode image"
        )
    analysis_id = _save(
        db, user, "image", {"filename": file.filename, "bytes": len(data)}, result
    )
    return {"analysis_id": analysis_id, **result}


@router.post("/audio")
async def audio(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    if len(data) > _MAX_UPLOAD:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Max 15 MB")
    result = analyze_audio(data, file.filename or "upload.wav")
    if result.get("engine") == "unavailable":
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, result["error"])
    analysis_id = _save(
        db, user, "audio", {"filename": file.filename, "bytes": len(data)}, result
    )
    return {"analysis_id": analysis_id, **result}


@router.post("/playlist")
def playlist(
    body: PlaylistIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aesthetic read of playlist titles: joint text analysis + naming
    pattern stats."""
    result = analyze_playlist_titles(body.titles)
    analysis_id = _save(db, user, "playlist", {"count": len(body.titles)}, result)
    return {"analysis_id": analysis_id, **result}


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Analysis)
        .filter(Analysis.user_id == user.id)
        .order_by(Analysis.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "analyses": [
            {
                "id": r.id,
                "kind": r.kind,
                "input_meta": r.input_meta,
                "result": r.result,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
