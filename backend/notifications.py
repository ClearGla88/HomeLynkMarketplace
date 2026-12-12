"""Email and SMS notifications through an outbox.

Callers queue messages inside the same database transaction as the change that
caused them (``notify_user`` / ``queue_email``). After the request commits,
``dispatch`` sends them in the background and records the result, so a provider
outage never loses a message: failed rows stay in the outbox and an admin can retry.

Providers are chosen by settings:
  email: console (log only) | smtp
  sms:   console (log only) | twilio
"""

from __future__ import annotations

import logging
import re
import smtplib
import ssl
from collections.abc import Iterable
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr

import httpx
from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Notification, User
from security import create_unsubscribe_token
from settings import settings

log = logging.getLogger("homelynk.notifications")

SMS_MAX = 480  # keep texts to a few segments


# ------------------------------------------------------------------------ providers


# The token in a reset, invite or unsubscribe link, up to the next space, quote or "&".
_LINK_TOKEN = re.compile(r"(token=)[^\s&\"'<>]+")


class ConsoleEmail:
    def send(self, to: str, subject: str, body: str, unsubscribe_url: str | None = None) -> None:
        if settings.console_hides_links:
            # Anyone who can read the log could use these links; see HOMELYNK_CONSOLE_HIDE_LINKS.
            body = _LINK_TOKEN.sub(r"\1[hidden]", body)
        log.info("EMAIL to=%s subject=%r\n%s", to, subject, body)


def _one_line(text: str) -> str:
    """A header value without line breaks. Subjects quote what people typed (a lead's name, a
    project's title), and EmailMessage refuses a header that str.splitlines() would split."""
    return " ".join(part.strip() for part in text.splitlines() if part.strip())


class SmtpEmail:
    def send(self, to: str, subject: str, body: str, unsubscribe_url: str | None = None) -> None:
        message = EmailMessage()
        name, address = parseaddr(settings.email_from)
        message["From"] = formataddr((name, address))
        message["To"] = to
        if settings.team_email:
            message["Reply-To"] = settings.team_email
        message["Subject"] = _one_line(subject)
        message["Message-ID"] = make_msgid(domain=address.split("@")[-1] or None)
        if unsubscribe_url:
            # RFC 8058 one-click unsubscribe, honoured by Gmail, Outlook and Apple Mail.
            message["List-Unsubscribe"] = f"<{unsubscribe_url}>"
            message["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
        message.set_content(body)

        security = settings.smtp_security
        context = ssl.create_default_context()
        if security == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=20)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
        with server:
            if security == "starttls":
                server.starttls(context=context)
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)


class ConsoleSms:
    def send(self, to: str, body: str) -> None:
        log.info("SMS to=%s\n%s", to, body)


class TwilioSms:
    """Twilio Programmable Messaging REST API (Accounts/{sid}/Messages.json)."""

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.transport = transport

    def send(self, to: str, body: str) -> None:
        sid = settings.twilio_account_sid
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        with httpx.Client(timeout=20, transport=self.transport) as client:
            response = client.post(
                url,
                auth=(sid, settings.twilio_auth_token),
                data={"To": to, "From": settings.twilio_from, "Body": body},
            )
        if response.status_code >= 400:
            try:
                detail = response.json().get("message", response.text)
            except ValueError:
                detail = response.text
            raise RuntimeError(f"Twilio error {response.status_code}: {detail}"[:480])


_sms_transport: httpx.BaseTransport | None = None  # tests swap in a mock transport


def email_provider():
    return SmtpEmail() if settings.email_backend == "smtp" else ConsoleEmail()


def sms_provider():
    return TwilioSms(_sms_transport) if settings.sms_backend == "twilio" else ConsoleSms()


# --------------------------------------------------------------------------- helpers


def first_name(user: User) -> str:
    return (user.name or "there").split()[0]


def link(path: str) -> str:
    return f"{settings.public_url}{path}"


def unsubscribe_url(user: User) -> str:
    return link(f"/api/notifications/unsubscribe?token={create_unsubscribe_token(user)}")


def _footer(reason: str, unsubscribe: str | None) -> str:
    lines = ["", "--", "HomeLynk · Barrie, Ontario"]
    if settings.mailing_address:
        lines.append(settings.mailing_address)
    lines.append(reason)
    if unsubscribe:
        lines.append(f"Turn off these emails: {unsubscribe}")
    return "\n".join(lines)


def _normalize_phone(phone: str) -> str | None:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if phone.strip().startswith("+") and 8 <= len(digits) <= 15:
        return f"+{digits}"
    if len(digits) == 10:  # Canadian / US number without country code
        return f"+1{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    return None


# ----------------------------------------------------------------------------- queue


def queue_email(
    db: Session,
    *,
    to: str,
    subject: str,
    body: str,
    event: str,
    user: User | None = None,
    reason: str = "You're getting this because you contacted HomeLynk.",
    unsubscribe: str | None = None,
) -> Notification:
    notification = Notification(
        user_id=user.id if user else None,
        channel="email",
        to_address=to,
        event=event,
        subject=subject[:200],
        body=f"{body.rstrip()}\n{_footer(reason, unsubscribe)}",
        status="queued",
        attempts=0,
    )
    db.add(notification)
    return notification


def notify_user(
    db: Session,
    user: User,
    *,
    event: str,
    subject: str,
    body: str,
    path: str | None = None,
    sms: str | None = None,
    required: bool = False,
) -> list[Notification]:
    """Queue an email (unless the user turned email off) and an SMS (only if they opted in).

    `required` sends the email even when notifications are off: use it only for
    messages the user asked for, like a password reset.
    """
    queued: list[Notification] = []
    if not user.is_active:
        return queued
    if user.notify_email or required:
        text = f"Hi {first_name(user)},\n\n{body.strip()}\n"
        if path:
            text += f"\n{link(path)}\n"
        queued.append(
            queue_email(
                db,
                to=user.email,
                subject=subject,
                body=text,
                event=event,
                user=user,
                reason="You're getting this because you have a HomeLynk account.",
                unsubscribe=None if required else unsubscribe_url(user),
            )
        )
    if sms and user.notify_sms and user.phone:
        number = _normalize_phone(user.phone)
        if number:
            text = f"HomeLynk: {sms.strip()}"
            if path:
                text += f" {link(path)}"
            text += " Reply STOP to opt out."
            notification = Notification(
                user_id=user.id,
                channel="sms",
                to_address=number,
                event=event,
                subject="",
                body=text[:SMS_MAX],
                status="queued",
                attempts=0,
            )
            db.add(notification)
            queued.append(notification)
    return queued


def notify_team(db: Session, *, event: str, subject: str, body: str) -> list[Notification]:
    if not settings.team_email:
        return []
    return [
        queue_email(
            db,
            to=settings.team_email,
            subject=subject,
            body=body,
            event=event,
            reason="Internal notification for the HomeLynk team.",
        )
    ]


# --------------------------------------------------------------------------- sending


def send_one(db: Session, notification: Notification) -> None:
    notification.attempts += 1
    try:
        if notification.channel == "email":
            # Only the footer queue_email adds can name the unsubscribe link. The text above it can
            # quote what people typed, such as a lead's details, one "key: value" a line.
            _, separator, footer = notification.body.rpartition("\n--\n")
            unsubscribe = None
            for line in footer.splitlines() if separator else []:
                if line.startswith("Turn off these emails: "):
                    unsubscribe = line.removeprefix("Turn off these emails: ").strip()
            email_provider().send(notification.to_address, notification.subject, notification.body, unsubscribe)
        else:
            sms_provider().send(notification.to_address, notification.body)
        notification.status = "sent"
        notification.sent_at = datetime.now(timezone.utc)
        notification.error = None
    except Exception as exc:  # noqa: BLE001 - any provider failure is recorded, never raised
        notification.status = "failed"
        notification.error = f"{type(exc).__name__}: {exc}"[:500]
        log.warning("Notification %s failed: %s", notification.id, notification.error)
    db.commit()


def dispatch(ids: Iterable[int]) -> None:
    """Send queued notifications. Runs after the response, in its own session."""
    ids = [i for i in ids if i is not None]
    if not ids:
        return
    with SessionLocal() as db:
        rows = db.scalars(select(Notification).where(Notification.id.in_(ids), Notification.status == "queued")).all()
        for notification in rows:
            send_one(db, notification)


def dispatch_queued(limit: int = 200) -> int:
    """Send anything still queued, for example after a restart. Returns how many were attempted."""
    with SessionLocal() as db:
        rows = db.scalars(
            select(Notification).where(Notification.status == "queued").order_by(Notification.id).limit(limit)
        ).all()
        for notification in rows:
            send_one(db, notification)
        return len(rows)


def schedule(background: BackgroundTasks, notifications: Iterable[Notification]) -> None:
    """Call after db.commit(): ids exist by then."""
    ids = [n.id for n in notifications if n.id is not None]
    if ids:
        background.add_task(dispatch, ids)
