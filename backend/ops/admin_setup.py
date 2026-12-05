"""The first admin, without a password ever passing through a person or a terminal.

    python manage.py invite-admin EMAIL NAME [--print-link]
        Create an admin account (or promote the account that has this email) and email
        it a link to choose a password. The link works once and expires in 72 hours.
    python manage.py generate-secret
        Print a new random value for HOMELYNK_SECRET_KEY.

Contract other code relies on:

    bootstrap_admin_from_env() -> str | None
        Called once at app startup (main.py lifespan), after migrations and seeding.
        Never raises, and does nothing unless HOMELYNK_BOOTSTRAP_ADMIN_EMAIL is set.
        When it is set and there is no active admin, it creates one (named by
        HOMELYNK_BOOTSTRAP_ADMIN_NAME) and emails the set-password link. Returns a
        short log message when it did something, else None.

The startup path only ever creates a new account. Sign-up doesn't prove anyone owns
an email address, so promoting an existing account on its own could hand admin
rights to whoever registered that address first; that is left to invite-admin, which
a person runs on purpose.
"""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import sys
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # app modules are imported inside functions (see ops/__init__.py)
    from sqlalchemy.orm import Session

    from models import Notification, User

log = logging.getLogger("homelynk.admin_setup")

INVITE_TTL = timedelta(hours=72)
INVITE_EVENT = "account.admin_invite"
INVITE_SUBJECT = "Set your HomeLink admin password"
BOOTSTRAP_EMAIL_ENV = "HOMELYNK_BOOTSTRAP_ADMIN_EMAIL"
BOOTSTRAP_NAME_ENV = "HOMELYNK_BOOTSTRAP_ADMIN_NAME"
DEFAULT_BOOTSTRAP_NAME = "HomeLink admin"
NAME_MAX = 120  # users.name column
STAFF_ROLES = ("pm", "admin")  # accounts only staff can create; see schemas.StaffRole


@dataclass
class Invite:
    user_id: int
    email: str
    previous_role: str | None  # None when the account was just created
    link: str
    notification_ids: list[int]
    password_cleared: bool = False  # a public account's old password was turned off

    @property
    def created(self) -> bool:
        return self.previous_role is None


# ------------------------------------------------------------------------- commands


def register(commands) -> None:
    invite = commands.add_parser(
        "invite-admin",
        help="create or promote an admin and email them a link to set their password",
        description=(
            "Create an admin account, or make the account with this email an admin, and email "
            "a link to choose a password. The link works once and expires in 72 hours. "
            "Nobody, including you, sees or types the password."
        ),
    )
    invite.add_argument("email", help="the admin's email address")
    invite.add_argument("name", help='their full name, e.g. "Morgan Lee" (kept as is for an existing account)')
    invite.add_argument(
        "--print-link",
        action="store_true",
        help="also print the set-password link here, for when email isn't working yet",
    )
    invite.set_defaults(handler=_invite_command)

    secret = commands.add_parser(
        "generate-secret",
        help="print a new random value for HOMELYNK_SECRET_KEY",
        description="Print a new random value for HOMELYNK_SECRET_KEY. Doesn't touch the database.",
    )
    secret.set_defaults(handler=_generate_secret_command)


def _generate_secret_command(args: argparse.Namespace) -> int:
    print(secrets.token_urlsafe(48))
    # On stderr, so `$(python manage.py generate-secret)` captures only the value.
    print("Set it as HOMELYNK_SECRET_KEY. Changing it later signs everyone out.", file=sys.stderr)
    return 0


def _invite_command(args: argparse.Namespace) -> int:
    from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

    from database import SessionLocal
    from settings import settings

    # manage.py doesn't configure logging; this shows the console email backend's output.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    try:
        email = normalize_email(args.email)
    except ValueError as exc:
        print(f"That email address isn't valid: {exc}", file=sys.stderr)
        return 1
    name = args.name.strip()
    if not name or len(name) > NAME_MAX:
        print(f"Give a name between 1 and {NAME_MAX} characters.", file=sys.stderr)
        return 1
    if _looks_local(settings.public_url) and settings.email_backend != "console":
        print(
            f"Warning: HOMELYNK_PUBLIC_URL is {settings.public_url}, so the emailed link points at "
            "this machine. Set it to the site's public address and run this again if that's wrong.",
            file=sys.stderr,
        )

    try:
        with SessionLocal() as db:
            invite = invite_admin(db, email, name, via="manage.py invite-admin")
            db.commit()
    except IntegrityError:
        print("Someone created an account with that email at the same moment. Run this again.", file=sys.stderr)
        return 1
    except (OperationalError, ProgrammingError) as exc:
        print(f"Couldn't use the database ({type(exc).__name__}). Run `python manage.py migrate` first?", file=sys.stderr)
        return 1

    if invite.created:
        print(f"Created admin {email} ({name}). The account has no usable password until they choose one.")
    elif invite.previous_role == "admin":
        print(f"{email} is already an admin. Signed them out everywhere; their password is unchanged.")
    elif invite.password_cleared:
        print(
            f"Made {email} an admin (was {invite.previous_role}). Signed them out everywhere and "
            "turned off their old password; they choose a new one with the emailed link."
        )
    else:
        print(
            f"Made {email} an admin (was {invite.previous_role}). Signed them out everywhere; "
            "their password is unchanged."
        )

    status, error = send_invite(invite)
    if status != "sent":
        print(f"Couldn't send the email: {error or status}.", file=sys.stderr)
        print(
            "Fix the email settings and run this command again (it sends a new link), "
            "or add --print-link to get the link here.",
            file=sys.stderr,
        )
    elif settings.email_backend == "console":
        print(
            "The console email backend wrote the email to the log instead of sending it "
            "(HOMELYNK_EMAIL_BACKEND=console)."
        )
        if settings.console_hides_links and not args.print_link:
            print("The link in it is hidden there. Run this again with --print-link to see it here.")
    else:
        print(f"Emailed a set-password link to {email}.")

    if args.print_link:
        print()
        print("Anyone with this link can set this admin's password until it's used or 72 hours pass:")
        print(invite.link)

    print()
    print("Next steps:")
    print(f"  1. Open the link in the email and choose a password. That signs you in; later, log in at {settings.public_url}/login.")
    print("  2. Run the launch checks (admin console, or `python manage.py check all`) to confirm email, texts, payments and uploads.")
    print("The link works once and expires in 72 hours. Run this command again for a new one.")
    return 0 if status == "sent" else 1


# ------------------------------------------------------------------------- startup


def bootstrap_admin_from_env() -> str | None:
    """Create the first admin from HOMELYNK_BOOTSTRAP_ADMIN_EMAIL when there's no active admin."""
    raw_email = os.environ.get(BOOTSTRAP_EMAIL_ENV, "").strip()
    if not raw_email:
        return None
    try:
        return _bootstrap(raw_email, os.environ.get(BOOTSTRAP_NAME_ENV, "").strip())
    except Exception:  # noqa: BLE001 - the app must start even if this fails
        log.exception("Couldn't create the bootstrap admin.")
        return "Couldn't create the bootstrap admin (error above). Run python manage.py invite-admin instead."


def _bootstrap(raw_email: str, raw_name: str) -> str | None:
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from database import SessionLocal
    from models import User
    from settings import settings

    try:
        email = normalize_email(raw_email)
    except ValueError:
        return f"{BOOTSTRAP_EMAIL_ENV} isn't a valid email address, so no admin was created."
    name = (raw_name or DEFAULT_BOOTSTRAP_NAME)[:NAME_MAX]

    with SessionLocal() as db:
        if _active_admin_exists(db):
            return None  # the normal case on every restart after the first
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            return (
                f"Didn't create an admin: {mask_email(email)} already has an account. "
                "Make it an admin with python manage.py invite-admin."
            )
        # The console backend only writes email to the server log, where anyone who can read it
        # could use the link. Create the account (so nobody else can sign up with this address)
        # and leave the link to invite-admin --print-link in a shell.
        console = settings.email_backend == "console"
        try:
            invite = invite_admin(db, email, name, via="startup bootstrap", send_email=not console)
            db.commit()
        except IntegrityError:
            db.rollback()  # another worker inserted the same email first
            log.info("Bootstrap admin already created by another process.")
            return "Another process created the bootstrap admin at the same time; nothing more to do."

    if console:
        return (
            f"Created admin {mask_email(email)} without a set-password link, because email is set to console "
            "and the link would only go to this log. Open a shell on the server and run: python manage.py "
            "invite-admin <their email> \"<their name>\" --print-link. Or set up SMTP, then use Forgot password."
        )
    try:
        status, _ = send_invite(invite)
    except Exception:  # noqa: BLE001 - the account exists; say so rather than fail startup
        log.exception("Couldn't send the bootstrap admin's set-password email.")
        status = "failed"
    if status != "sent":
        return (
            f"Created admin {mask_email(email)}, but the set-password email wasn't sent. "
            "Fix the email settings, then use Forgot password on the login page."
        )
    if _looks_local(settings.public_url) and settings.email_backend != "console":
        log.warning("HOMELYNK_PUBLIC_URL is %s, so the set-password link points at localhost.", settings.public_url)
    return f"Created admin {mask_email(email)} and emailed a set-password link."


# ------------------------------------------------------------------------- shared


def invite_admin(db: Session, email: str, name: str, *, via: str, send_email: bool = True) -> Invite:
    """Create the admin (or promote the account with this email) and queue the invite email.

    `email` must already be normalized. Doesn't commit: commit, then call send_invite().
    With send_email=False no link is made at all; the invite has an empty link and no emails.
    """
    from sqlalchemy import select

    import audit
    from models import User

    user = db.scalar(select(User).where(User.email == email))
    previous_role = None
    password_cleared = False
    if user is None:
        user = _new_admin(email, name)
        db.add(user)
        db.flush()  # the link needs the id
    else:
        previous_role = user.role
        user.role = "admin"
        user.is_active = True
        user.session_version += 1  # signs out every existing session
        if previous_role not in STAFF_ROLES:
            # Sign-up doesn't prove anyone owns an email address, so a public account with this
            # address may belong to someone else. Its password must not carry admin rights: the
            # owner of the inbox sets a new one through the emailed link.
            user.password_hash = _unusable_password_hash()
            password_cleared = True
    queued, url = [], ""
    if send_email:
        queued, url = _queue_invite(db, user, promoted=previous_role is not None, password_cleared=password_cleared)
    audit.record(
        db, None, "staff.invited", "user", user.id,
        role="admin", email=email, via=via, previous_role=previous_role, password_cleared=password_cleared,
        emailed=send_email,
    )
    db.flush()
    return Invite(
        user_id=user.id,
        email=email,
        previous_role=previous_role,
        link=url,
        notification_ids=[n.id for n in queued],
        password_cleared=password_cleared,
    )


def send_invite(invite: Invite) -> tuple[str, str | None]:
    """Send the queued email now. Returns its status ("sent", "failed"...) and any error."""
    from database import SessionLocal
    from models import Notification
    from notifications import dispatch

    if not invite.notification_ids:
        return "not queued", "the account can't receive email"
    dispatch(invite.notification_ids)
    with SessionLocal() as db:
        notification = db.get(Notification, invite.notification_ids[0])
        return notification.status, notification.error


def normalize_email(raw: str) -> str:
    """Validate like the API's EmailStr fields, then lowercase like sign-up. Raises ValueError."""
    from email_validator import EmailNotValidError, validate_email

    try:
        return validate_email(raw.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from None


def mask_email(email: str) -> str:
    """j***@example.com: enough to recognise in a log, not enough to harvest."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _active_admin_exists(db: Session) -> bool:
    from sqlalchemy import select

    from models import User

    return db.scalar(select(User.id).where(User.role == "admin", User.is_active.is_(True)).limit(1)) is not None


def _unusable_password_hash() -> str:
    from security import hash_password

    return hash_password(secrets.token_urlsafe(32))


def _new_admin(email: str, name: str) -> User:
    from models import User

    return User(
        email=email,
        name=name,
        role="admin",
        company="HomeLink",
        # A random password nobody ever sees. The admin chooses their own through the link.
        password_hash=_unusable_password_hash(),
        specialties=[],
        service_area=[],
        badges=[],
        plan="pay_per_bid",
        credit_balance=0,
        is_active=True,
    )


def _queue_invite(
    db: Session, user: User, *, promoted: bool, password_cleared: bool = False
) -> tuple[list[Notification], str]:
    from notifications import link, notify_user
    from security import create_reset_token

    path = f"/reset-password?token={create_reset_token(user, ttl=INVITE_TTL)}"
    if password_cleared:
        body = (
            "Your HomeLink account now has admin access. To keep it safe, you've been signed out "
            "everywhere and your old password no longer works. Use the link below to choose a new "
            "password; it works once, within 72 hours. If you weren't expecting this, contact HomeLink."
        )
    elif promoted:
        body = (
            "Your HomeLink account now has admin access, and you've been signed out everywhere. "
            "Use the link below to choose a new password; it works once, within 72 hours. "
            "If you don't use it, your current password keeps working."
        )
    else:
        body = (
            "You've been made an admin of HomeLink. Use the link below to choose your password; "
            "it works once, within 72 hours. If you weren't expecting this, you can ignore this email."
        )
    queued = notify_user(
        db, user, event=INVITE_EVENT, subject=INVITE_SUBJECT, body=body, path=path, required=True
    )
    return queued, link(path)


def _looks_local(url: str) -> bool:
    from urllib.parse import urlsplit

    return (urlsplit(url).hostname or "") in ("localhost", "127.0.0.1", "::1")
