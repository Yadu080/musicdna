"""MusicDNA API.

Run: uvicorn main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import analyze, auth, galaxy, profile, spotify, users
from core.config import get_settings
from database import migrate, models  # noqa: F401 — register tables
from database.db import Base, SessionLocal, engine
from database.seed import seed
from ml.vector_store.rebuild import rebuild as rebuild_vectors

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    migrate.run(engine)
    with SessionLocal() as db:
        seed(db)
        # Free-tier disks are ephemeral; the index is derivable from the DB.
        rebuild_vectors(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"status": exc.status_code, "detail": exc.detail}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "status": 422,
                "detail": "Validation failed",
                "fields": exc.errors(),
            }
        },
    )


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(users.router, prefix=API_PREFIX)
app.include_router(profile.router, prefix=API_PREFIX)
app.include_router(analyze.router, prefix=API_PREFIX)
app.include_router(galaxy.router, prefix=API_PREFIX)
app.include_router(spotify.router, prefix=API_PREFIX)


@app.get("/", include_in_schema=False)
def root():
    """Landing on the API root usually means someone opened the wrong
    port. Say so, rather than returning a bare 404."""
    return {
        "service": settings.app_name,
        "note": "This is the MusicDNA API, not the app. Open the web app at http://localhost:3000",
        "api_root": "/api/v1",
        "health": "/api/v1/health",
        "docs": "/docs" if settings.debug else None,
    }


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "ml": settings.ml}
