"""Image uploads for supplier products and logos."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from models import User
from ratelimit import limit_by_user
from schemas import UploadOut
from security import get_current_user
from storage import get_storage

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

MAX_BYTES = 5 * 1024 * 1024
CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}


def sniff_image(data: bytes) -> str | None:
    """Return a file extension from the file's magic bytes, or None if it isn't an allowed image."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


@router.post(
    "",
    response_model=UploadOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_user("upload", 30, 3600)],
)
async def upload_image(file: UploadFile = File(...), user: User = Depends(get_current_user)) -> UploadOut:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Images must be 5 MB or smaller.")
    if not data:
        raise HTTPException(422, "That file is empty.")
    extension = sniff_image(data)
    if extension is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a PNG, JPG, WebP or GIF image.")
    name = f"{secrets.token_hex(16)}{extension}"
    url = await run_in_threadpool(get_storage().save, name, data, CONTENT_TYPES[extension])
    return UploadOut(url=url)
