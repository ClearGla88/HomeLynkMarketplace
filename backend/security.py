"""Passwords, sessions and request authentication.

Browsers authenticate with an httpOnly session cookie. Every state-changing request
made with that cookie must echo the CSRF token (double-submit: the
``homelynk_csrf`` cookie and the ``X-CSRF-Token`` header must match). Scripts and
other API clients use a bearer token from ``POST /api/auth/token`` instead; bearer
requests are exempt from CSRF because browsers never attach them automatically.

Tokens carry the user's ``session_version``. Bumping it (password reset, admin
deactivation) signs every existing session out.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from settings import settings

ALGORITHM = "HS256"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


# ----------------------------------------------------------------------- passwords


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def hash_password(password: str) -> str:
    iterations = settings.pbkdf2_iterations
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        rounds = int(iterations)
    except (ValueError, TypeError):
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return hmac.compare_digest(candidate, expected)


_DUMMY_HASH: str | None = None


def burn_password_check(password: str) -> None:
    """Spend the same time as a real check, so unknown emails can't be told apart by timing."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _DUMMY_HASH)


def password_fingerprint(user: User) -> str:
    """Changes whenever the password changes; used to make reset links single-use."""
    return hashlib.sha256(user.password_hash.encode("utf-8")).hexdigest()[:16]


# -------------------------------------------------------------------------- tokens


def _encode(payload: dict, ttl: timedelta | None) -> str:
    now = datetime.now(timezone.utc)
    claims = {"iat": now, **payload}
    if ttl is not None:
        claims["exp"] = now + ttl
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str, purpose: str) -> dict:
    """Raise jwt.PyJWTError if the token is invalid, expired or minted for another purpose."""
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    if payload.get("purpose", "session") != purpose:
        raise jwt.InvalidTokenError("wrong token purpose")
    return payload


def create_access_token(user: User) -> str:
    return _encode(
        {"sub": str(user.id), "role": user.role, "ver": user.session_version, "purpose": "session"},
        timedelta(hours=settings.token_ttl_hours),
    )


def create_reset_token(user: User, *, ttl: timedelta = timedelta(hours=1)) -> str:
    return _encode(
        {"sub": str(user.id), "purpose": "reset", "pwh": password_fingerprint(user)},
        ttl,
    )


def create_unsubscribe_token(user: User) -> str:
    # No expiry: CASL requires unsubscribe links to keep working.
    return _encode({"sub": str(user.id), "purpose": "unsubscribe"}, None)


def create_lead_unsubscribe_token(lead_id: int) -> str:
    return _encode({"sub": str(lead_id), "purpose": "lead-unsubscribe"}, None)


# --------------------------------------------------------------------------- cookies


def _cookie_kwargs() -> dict:
    return {"secure": settings.cookie_secure, "samesite": settings.cookie_samesite, "path": "/"}


def issue_csrf_cookie(response: Response) -> str:
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        settings.csrf_cookie, token, max_age=settings.token_ttl_hours * 3600, httponly=False, **_cookie_kwargs()
    )
    return token


def start_session(response: Response, user: User) -> str:
    """Set the session and CSRF cookies. Returns the CSRF token for the client to echo."""
    response.set_cookie(
        settings.session_cookie,
        create_access_token(user),
        max_age=settings.token_ttl_hours * 3600,
        httponly=True,
        **_cookie_kwargs(),
    )
    return issue_csrf_cookie(response)


def end_session(response: Response) -> None:
    response.delete_cookie(settings.session_cookie, **_cookie_kwargs())
    response.delete_cookie(settings.csrf_cookie, **_cookie_kwargs())


# ------------------------------------------------------------------ request auth


_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Please log in to continue.",
    headers={"WWW-Authenticate": "Bearer"},
)

_CSRF_FAILED = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail="Your session needs a refresh. Reload the page and try again.",
)


def _token_from_request(request: Request) -> tuple[str | None, str]:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip(), "bearer"
    cookie = request.cookies.get(settings.session_cookie)
    if cookie:
        return cookie, "cookie"
    return None, ""


def check_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    header = request.headers.get("x-csrf-token", "")
    cookie = request.cookies.get(settings.csrf_cookie, "")
    if not header or not cookie or not hmac.compare_digest(header, cookie):
        raise _CSRF_FAILED


def user_from_token(db: Session, token: str) -> User | None:
    try:
        payload = decode_token(token, "session")
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active or payload.get("ver", 0) != user.session_version:
        return None
    return user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token, source = _token_from_request(request)
    if not token:
        raise _UNAUTHORIZED
    user = user_from_token(db, token)
    if user is None:
        raise _UNAUTHORIZED
    if source == "cookie":
        check_csrf(request)
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token, source = _token_from_request(request)
    if not token:
        return None
    user = user_from_token(db, token)
    if user is not None and source == "cookie":
        check_csrf(request)
    return user


def require_role(*roles: str) -> Callable[..., User]:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account type can't do that.")
        return user

    return dependency
