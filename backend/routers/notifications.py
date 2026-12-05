"""Email unsubscribe links (CASL / RFC 8058 one-click)."""

from __future__ import annotations

from html import escape

import jwt
from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

import audit
from database import get_db
from models import User
from security import decode_token
from settings import settings

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _page(title: str, body: str, with_button: bool = False) -> HTMLResponse:
    # A form without an action posts back to this same URL, token included.
    button = '<form method="post"><button type="submit">Unsubscribe</button></form>' if with_button else ""
    html = f"""<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · HomeLynk</title>
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f4f3;color:#141414;
font:16px/1.6 "Public Sans",system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:480px;margin:24px;padding:32px;background:#fff;border-top:4px solid #e8521a;border-radius:8px}}
h1{{margin:0 0 12px;font-size:1.5rem}} p{{margin:0 0 16px;color:#5a5a58}}
button{{padding:12px 20px;border:0;border-radius:4px;background:#e8521a;color:#fff;font-weight:700;cursor:pointer}}
button:hover{{background:#b8400f}}
a{{color:#b8400f;font-weight:600}}
</style></head>
<body><main><h1>{escape(title)}</h1><p>{body}</p>{button}<p><a href="{escape(settings.public_url)}">Back to HomeLynk</a></p></main></body></html>"""
    return HTMLResponse(html)


def _user_for(token: str, db: Session) -> User | None:
    try:
        payload = decode_token(token, "unsubscribe")
        return db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


@router.get("/unsubscribe", response_class=HTMLResponse)
def confirm_unsubscribe(token: str, db: Session = Depends(get_db)) -> HTMLResponse:
    # A GET only shows the button: link scanners in mail systems follow links, and
    # they shouldn't be able to unsubscribe anyone by doing so.
    user = _user_for(token, db)
    if user is None:
        return _page("That link didn't work", "The unsubscribe link is invalid. Change your email settings after logging in.")
    if not user.notify_email:
        return _page("You're already unsubscribed", "HomeLynk won't send you notification emails.")
    return _page(
        "Stop HomeLynk emails?",
        f"We'll stop sending notification emails to {escape(user.email)}. "
        "You'll still get a password reset email if you ask for one.",
        with_button=True,
    )


@router.post("/unsubscribe", response_class=HTMLResponse)
def unsubscribe(token: str, db: Session = Depends(get_db)) -> HTMLResponse:
    user = _user_for(token, db)
    if user is None:
        return _page("That link didn't work", "The unsubscribe link is invalid. Change your email settings after logging in.")
    if user.notify_email:
        user.notify_email = False
        audit.record(db, user, "notifications.unsubscribed", "user", user.id, channel="email")
        db.commit()
    return _page(
        "You're unsubscribed",
        "HomeLynk won't send you notification emails. You can turn them back on any time in your account settings.",
    )
