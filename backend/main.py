"""HomeLynk API.

Run from this folder:
    pip install -r requirements.txt
    uvicorn main:app --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import models  # noqa: F401  (registers tables on Base.metadata)
from database import SessionLocal, migrate
from notifications import dispatch_queued
from routers import admin, auth, billing, bids, leads, notifications, products, projects, tools, uploads
from security import SAFE_METHODS
from seed import seed_if_empty
from settings import settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("homelynk")


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


ALLOWED_ORIGINS = set(settings.cors_origins) | {_origin(settings.public_url)}
# Server-to-server callers send no Origin header; listed paths skip the check entirely.
ORIGIN_CHECK_EXEMPT = {"/api/billing/stripe/webhook"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    for warning in settings.warnings():
        log.warning(warning)
    if settings.auto_migrate:
        migrate()
    if settings.seed:
        with SessionLocal() as db:
            if seed_if_empty(db):
                log.info("Seeded sample data. Demo password: homelynk-demo")
    sent = dispatch_queued()  # anything left in the outbox by a restart
    if sent:
        log.info("Sent %s queued notifications left over from the last run.", sent)
    yield


app = FastAPI(
    title="HomeLynk API",
    version="2.0.0",
    description="Renovation marketplace for Barrie and Simcoe County: matching, sub-trade bids, supplier placements.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def block_cross_site_writes(request: Request, call_next):
    """Refuse state-changing API calls that a browser made from another site."""
    if (
        request.method not in SAFE_METHODS
        and request.url.path.startswith("/api/")
        and request.url.path not in ORIGIN_CHECK_EXEMPT
    ):
        origin = request.headers.get("origin")
        if origin is not None and origin not in ALLOWED_ORIGINS:
            return JSONResponse({"detail": "Cross-site request blocked."}, status_code=403)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


for module in (auth, projects, bids, products, tools, leads, uploads, billing, admin, notifications):
    app.include_router(module.router)

settings.upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}
