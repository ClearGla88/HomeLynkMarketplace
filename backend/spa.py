"""Serve the built React app (frontend/dist) from the API's own origin.

In production one service answers both the pages and /api, so the session cookie
(SameSite=Lax) is always same-site. In development Vite serves the pages and this
module isn't used: it only runs when HOMELYNK_FRONTEND_DIST is set.

The app is served as a fallback for requests no API route matched, so every API
path, method check (405) and JSON 404 behaves exactly as it does without it.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

log = logging.getLogger("homelynk")

IMMUTABLE = "public, max-age=31536000, immutable"  # Vite puts a content hash in every asset name
SHORT = "public, max-age=3600"  # favicon, robots.txt, photos: stable names, contents may change
NO_CACHE = "no-cache"  # index.html: revalidate every time, so a deploy shows up on the next visit

# Paths the frontend never answers. Unknown paths under them keep the API's JSON 404.
_RESERVED_PATHS = {"/api", "/uploads", "/assets", "/docs", "/redoc", "/openapi.json"}
_RESERVED_PREFIXES = ("/api/", "/uploads/", "/assets/", "/docs/", "/redoc/")


class CachedStaticFiles(StaticFiles):
    """StaticFiles that adds one Cache-Control header to every file it serves."""

    def __init__(self, *, directory: Path, cache_control: str) -> None:
        super().__init__(directory=directory)
        self.cache_control = cache_control

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = self.cache_control
        return response


def is_page_path(path: str) -> bool:
    """True when `path` belongs to the frontend, i.e. not to the API, uploads or API docs."""
    return path not in _RESERVED_PATHS and not path.startswith(_RESERVED_PREFIXES)


def file_in_dist(dist: Path, path: str) -> Path | None:
    """The file that URL `path` names inside `dist`, or None. Never a path outside `dist`.

    `dist` must already be resolved.
    """
    relative = path.lstrip("/")
    if not relative or "\x00" in relative:
        return None
    try:
        candidate = (dist / relative).resolve()
        if candidate.is_relative_to(dist) and candidate.is_file():
            return candidate
    except (OSError, ValueError, RuntimeError):  # name too long, symlink loop...
        pass
    return None


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    """Serve the built app in `dist` from `app`. Call after every router and mount is added.

    /assets/* are hashed bundles, cached for a year. Any other GET or HEAD that no route
    matched gets the file it names in `dist` (favicon.svg, photos/...) or else index.html,
    so React Router can handle /login, /app/contractor/plan and the rest. Returns False,
    and changes nothing, when `dist` has no index.html.
    """
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        log.warning("HOMELYNK_FRONTEND_DIST=%s has no index.html, so only the API is served.", dist)
        return False

    if (dist / "assets").is_dir():
        app.mount("/assets", CachedStaticFiles(directory=dist / "assets", cache_control=IMMUTABLE), name="assets")
    files = StaticFiles(directory=dist)  # used for its ETag and 304 handling

    async def serve_page(request: Request, exc: HTTPException) -> Response:
        path = request.scope["path"]
        if request.method not in ("GET", "HEAD") or not is_page_path(path):
            return await http_exception_handler(request, exc)
        found = file_in_dist(dist, path)
        if found is None or found == index:
            target, cache_control = index, NO_CACHE
        else:
            target, cache_control = found, SHORT
        response = files.file_response(target, target.stat(), request.scope)
        response.headers["Cache-Control"] = cache_control
        return response

    # Starlette raises a 404 HTTPException when no route matches; this handler sees those
    # (and 404s raised by endpoints, which all live under the reserved paths above).
    app.add_exception_handler(404, serve_page)
    log.info("Serving the frontend from %s.", dist)
    return True
