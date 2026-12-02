"""Image uploads for supplier products and logos."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from models import User
from schemas import UploadOut
from security import get_current_user

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

UPLOAD_DIR = Path(os.environ.get("HOMELYNK_UPLOAD_DIR") or Path(__file__).resolve().parent.parent / "uploads")
MAX_BYTES = 5 * 1024 * 1024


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


@router.post("", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
async def upload_image(file: UploadFile = File(...), user: User = Depends(get_current_user)) -> UploadOut:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Images must be 5 MB or smaller.")
    if not data:
        raise HTTPException(422, "That file is empty.")
    extension = sniff_image(data)
    if extension is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a PNG, JPG, WebP or GIF image.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(16)}{extension}"
    (UPLOAD_DIR / name).write_bytes(data)
    return UploadOut(url=f"/uploads/{name}")
