"""HomeLynk API.

Run from this folder:
    pip install -r requirements.txt
    uvicorn main:app --reload
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import models  # noqa: F401  (registers tables on Base.metadata)
from database import Base, SessionLocal, engine
from routers import auth, bids, leads, products, projects, tools, uploads
from routers.uploads import UPLOAD_DIR
from seed import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("homelynk")

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("HOMELYNK_CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if os.environ.get("HOMELYNK_SEED", "1") != "0":
        with SessionLocal() as db:
            if seed_if_empty(db):
                log.info("Seeded sample data. Demo password: homelynk-demo")
    yield


app = FastAPI(
    title="HomeLynk API",
    version="1.0.0",
    description="Renovation marketplace for Barrie and Simcoe County: matching, sub-trade bids, supplier placements.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


for module in (auth, projects, bids, products, tools, leads, uploads):
    app.include_router(module.router)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}
