"""manage.py invite-admin and generate-secret, and the startup admin bootstrap (ops/admin_setup.py)."""

import re
import time
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

import database
import manage
import notifications
from conftest import token_for
from database import SessionLocal
from models import Notification, User
from ops import admin_setup
from security import create_reset_token
from settings import settings

LINK = re.compile(r"/reset-password\?token=(\S+)")


def _email(tag: str) -> str:
    return f"{tag}-{uuid.uuid4().hex[:8]}@example.com"


def _user(email: str) -> User | None:
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.email == email))


def _mail(email: str, event: str = admin_setup.INVITE_EVENT) -> list[Notification]:
    with SessionLocal() as db:
        query = select(Notification).where(Notification.to_address == email, Notification.event == event)
        return list(db.scalars(query.order_by(Notification.id)))


def _counts() -> tuple[int, int]:
    with SessionLocal() as db:
        return db.scalar(select(func.count(User.id))), db.scalar(select(func.count(Notification.id)))


def _signup(client, email: str, password: str = "correct horse 42") -> None:
    response = client.post(
        "/api/auth/signup", json={"email": email, "password": password, "name": "Pat Existing", "role": "homeowner"}
    )
    assert response.status_code == 201, response.text
    client.cookies.clear()


@pytest.fixture
def browser(client):
    """Its own cookie jar, so the session a reset starts doesn't leak into other tests."""
    return TestClient(client.app)


@pytest.fixture
def no_active_admin(client):
    """Turn off every active admin for one test, then put things back as they were."""
    with SessionLocal() as db:
        admins = db.scalars(select(User).where(User.role == "admin", User.is_active.is_(True))).all()
        original = {user.id for user in admins}
        for user in admins:
            user.is_active = False
        db.commit()
    yield
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.role == "admin")):
            user.is_active = user.id in original  # admins the test created end up turned off
        db.commit()


# --------------------------------------------------------------------- invite-admin


def test_invite_admin_emails_a_single_use_72_hour_link(client, browser, capsys):
    email = _email("invite")
    assert manage.main(["invite-admin", email.upper(), "Ivy Admin"]) == 0
    out = capsys.readouterr().out
    assert f"Created admin {email} (Ivy Admin)" in out
    assert "console email backend wrote the email to the log" in out
    assert "Next steps" in out and "launch checks" in out
    assert "/reset-password?token=" not in out  # only printed with --print-link

    user = _user(email)
    assert (user.role, user.company, user.name, user.is_active) == ("admin", "HomeLink", "Ivy Admin", True)
    for guess in ("homelynk-demo", "Ivy Admin", email, "password123"):
        assert client.post("/api/auth/token", json={"email": email, "password": guess}).status_code == 401

    [mail] = _mail(email)
    assert (mail.subject, mail.status, mail.user_id) == ("Set your HomeLink admin password", "sent", user.id)
    assert "Turn off these emails" not in mail.body  # required: no unsubscribe link
    token = LINK.search(mail.body).group(1)
    claims = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert claims["purpose"] == "reset" and claims["sub"] == str(user.id)
    assert claims["exp"] - claims["iat"] == 72 * 3600
    assert abs(claims["exp"] - time.time() - 72 * 3600) < 120

    first = browser.post("/api/auth/password/reset", json={"token": token, "password": "a long admin password"})
    assert first.status_code == 200 and first.json()["user"]["role"] == "admin"
    again = browser.post("/api/auth/password/reset", json={"token": token, "password": "another admin password"})
    assert again.status_code == 400  # single use
    token_for(client, email, "a long admin password")


def test_print_link_shows_the_link_with_a_warning(client, capsys):
    email = _email("printed")
    assert manage.main(["invite-admin", email, "Pat Printed", "--print-link"]) == 0
    out = capsys.readouterr().out
    [mail] = _mail(email)
    link = re.search(r"\S+/reset-password\?token=\S+", mail.body).group(0)
    assert link.startswith(settings.public_url) and link in out
    assert "Anyone with this link can set this admin's password until it's used or 72 hours pass" in out


def test_invite_admin_promotes_a_public_account_and_turns_off_its_password(client, capsys):
    # Sign-up doesn't prove anyone owns an address, so whoever registered it first must not
    # keep a working password on an account that is now an admin.
    email = _email("promote")
    _signup(client, email)
    old_session = token_for(client, email, "correct horse 42")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        user.is_active = False  # a turned-off account comes back on, but its old sessions don't
        db.commit()
        version, password_hash = user.session_version, user.password_hash

    assert manage.main(["invite-admin", email, "Some Other Name"]) == 0
    out = capsys.readouterr().out
    assert f"Made {email} an admin (was homeowner)" in out and "turned off their old password" in out

    user = _user(email)
    assert (user.role, user.is_active, user.name) == ("admin", True, "Pat Existing")
    assert user.session_version == version + 1
    assert user.password_hash != password_hash
    assert client.get("/api/auth/me", headers=old_session).status_code == 401  # signed out
    login = client.post("/api/auth/token", json={"email": email, "password": "correct horse 42"})
    assert login.status_code == 401  # the old password no longer works
    [mail] = _mail(email)
    assert "old password no longer works" in mail.body
    token = LINK.search(mail.body).group(1)
    reset = client.post("/api/auth/password/reset", json={"token": token, "password": "a brand new admin password"})
    assert reset.status_code == 200 and reset.json()["user"]["role"] == "admin"
    token_for(client, email, "a brand new admin password")


def test_invite_admin_keeps_the_password_of_a_staff_account(client, capsys):
    email = _email("staff")
    assert manage.main(["invite-admin", email, "Pat Staff"]) == 0
    [first] = _mail(email)
    token = LINK.search(first.body).group(1)
    assert client.post("/api/auth/password/reset", json={"token": token, "password": "staff password 1234"}).status_code == 200
    capsys.readouterr()

    assert manage.main(["invite-admin", email, "Pat Staff"]) == 0  # a second invite, e.g. a lost link
    assert "already an admin" in capsys.readouterr().out
    token_for(client, email, "staff password 1234")  # still works
    assert "current password keeps working" in _mail(email)[-1].body


def test_invite_admin_rejects_an_invalid_email(client, capsys):
    counts = _counts()
    assert manage.main(["invite-admin", "not-an-email", "Nobody"]) != 0
    assert "isn't valid" in capsys.readouterr().err
    assert _counts() == counts


def test_reset_links_still_default_to_one_hour(client):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "sam@homelynk.example"))
        claims = jwt.decode(create_reset_token(user), settings.secret_key, algorithms=["HS256"])
    assert claims["exp"] - claims["iat"] == 3600


# ------------------------------------------------------------------ generate-secret


def test_generate_secret_prints_a_64_character_url_safe_value(monkeypatch, capsys):
    def no_database():
        raise AssertionError("generate-secret must not touch the database")

    monkeypatch.setattr(database, "SessionLocal", no_database)
    assert manage.main(["generate-secret"]) == 0
    first = capsys.readouterr()
    assert re.fullmatch(r"[A-Za-z0-9_-]{64}", first.out.strip())
    assert "HOMELYNK_SECRET_KEY" in first.err and "signs everyone out" in first.err
    assert manage.main(["generate-secret"]) == 0
    assert capsys.readouterr().out.strip() != first.out.strip()


def test_manage_help_lists_the_commands(capsys):
    with pytest.raises(SystemExit) as exit_info:
        manage.main(["--help"])
    assert exit_info.value.code == 0
    out = capsys.readouterr().out
    assert "invite-admin" in out and "generate-secret" in out


# ------------------------------------------------------------------------ bootstrap


def test_bootstrap_does_nothing_without_the_env_var(client, monkeypatch):
    counts = _counts()
    monkeypatch.delenv(admin_setup.BOOTSTRAP_EMAIL_ENV, raising=False)
    assert admin_setup.bootstrap_admin_from_env() is None
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, "   ")
    assert admin_setup.bootstrap_admin_from_env() is None
    assert _counts() == counts


@pytest.fixture
def smtp_outbox(monkeypatch):
    """Pretend SMTP is set up; collect what would have been sent."""
    sent = []
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(
        notifications.SmtpEmail, "send", lambda self, to, subject, body, unsubscribe_url=None: sent.append((to, body))
    )
    return sent


@pytest.mark.parametrize("name, expected", [(None, "HomeLink admin"), ("Boot Strapper", "Boot Strapper")])
def test_bootstrap_creates_the_first_admin_once(no_active_admin, smtp_outbox, monkeypatch, name, expected):
    email = _email("boot")
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, f"  {email.upper()} ")
    if name is None:
        monkeypatch.delenv(admin_setup.BOOTSTRAP_NAME_ENV, raising=False)
    else:
        monkeypatch.setenv(admin_setup.BOOTSTRAP_NAME_ENV, name)

    message = admin_setup.bootstrap_admin_from_env()
    assert message == f"Created admin {email[0]}***@example.com and emailed a set-password link."
    user = _user(email)
    assert (user.role, user.name, user.company, user.is_active) == ("admin", expected, "HomeLink", True)
    [mail] = _mail(email)
    assert mail.status == "sent" and LINK.search(mail.body)
    assert [to for to, _ in smtp_outbox] == [email]

    counts = _counts()
    assert admin_setup.bootstrap_admin_from_env() is None  # runs on every restart
    assert _counts() == counts


def test_bootstrap_with_console_email_makes_no_link(client, no_active_admin, monkeypatch, capsys):
    # Console email only writes to the server log, where anyone who can read it could use a
    # set-password link. The account is still created, so nobody else can sign up with the address.
    assert settings.email_backend == "console"
    email = _email("console")
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, email)
    message = admin_setup.bootstrap_admin_from_env()
    assert "without a set-password link" in message and "--print-link" in message and "Forgot password" in message
    assert email not in message  # masked in the log
    user = _user(email)
    assert (user.role, user.is_active) == ("admin", True)
    assert _mail(email) == []
    for guess in ("homelynk-demo", "HomeLink admin", email):
        assert client.post("/api/auth/token", json={"email": email, "password": guess}).status_code == 401

    # The shell command then gives the link.
    assert manage.main(["invite-admin", email, "Boot Strapper", "--print-link"]) == 0
    assert "/reset-password?token=" in capsys.readouterr().out


def test_invite_admin_points_to_print_link_when_the_log_hides_it(client, monkeypatch, capsys):
    monkeypatch.setattr(settings, "console_hides_links", True)
    email = _email("hidden")
    assert manage.main(["invite-admin", email, "Pat Hidden"]) == 0
    out = capsys.readouterr().out
    assert "Run this again with --print-link" in out and "/reset-password?token=" not in out


def test_bootstrap_leaves_an_existing_account_alone(client, no_active_admin, monkeypatch):
    email = _email("taken")
    _signup(client, email)
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, email)
    counts = _counts()
    message = admin_setup.bootstrap_admin_from_env()
    assert "already has an account" in message and "invite-admin" in message
    assert _user(email).role == "homeowner"
    assert _counts() == counts


def test_bootstrap_survives_two_workers_racing(no_active_admin, smtp_outbox, monkeypatch):
    email = _email("race")
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, email)
    real_new_admin = admin_setup._new_admin

    def other_worker_wins(email: str, name: str) -> User:
        with SessionLocal() as other:  # inserts the same email between our check and our insert
            other.add(real_new_admin(email, "Other worker"))
            other.commit()
        return real_new_admin(email, name)

    monkeypatch.setattr(admin_setup, "_new_admin", other_worker_wins)
    message = admin_setup.bootstrap_admin_from_env()
    assert message == "Another process created the bootstrap admin at the same time; nothing more to do."
    assert _user(email).name == "Other worker"
    assert _mail(email) == []  # the loser sends nothing


def test_bootstrap_never_raises(client, monkeypatch):
    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, "not-an-email")
    assert "isn't a valid email address" in admin_setup.bootstrap_admin_from_env()

    def database_down():
        raise RuntimeError("database is down")

    monkeypatch.setenv(admin_setup.BOOTSTRAP_EMAIL_ENV, _email("down"))
    monkeypatch.setattr(database, "SessionLocal", database_down)
    assert admin_setup.bootstrap_admin_from_env().startswith("Couldn't create the bootstrap admin")
