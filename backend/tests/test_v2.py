"""Accounts, security, notifications, billing, storage and admin."""

import json
import re
import uuid
from datetime import date, timedelta
from urllib.parse import parse_qs

import boto3
import httpx
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws
from sqlalchemy import select

import billing
import notifications
from conftest import auth_headers, token_for
from database import SessionLocal
from models import CreditEntry, Lead, Notification, Payment, User
from ratelimit import limiter
from settings import settings
from storage import LocalStorage, S3Storage, set_storage
from stripe_client import SignatureError, encode_form, sign_payload, verify_webhook

PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def _signup(client, role, password="correct horse 42", **extra):
    email = f"{role}-{uuid.uuid4().hex[:8]}@homelynk.example"
    response = client.post(
        "/api/auth/signup", json={"email": email, "password": password, "name": f"Test {role}", "role": role, **extra}
    )
    assert response.status_code == 201, response.text
    client.cookies.clear()
    return token_for(client, email, password), response.json()["user"], email


def _notifications(event=None, to=None):
    with SessionLocal() as db:
        query = select(Notification).order_by(Notification.id)
        if event:
            query = query.where(Notification.event == event)
        if to:
            query = query.where(Notification.to_address == to)
        return list(db.scalars(query).all())


@pytest.fixture
def fresh(client):
    """A separate browser: its own cookie jar against the same app and database."""
    with TestClient(client.app) as browser:
        yield browser


@pytest.fixture
def rate_limits(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(settings, "rate_limits_enabled", True)
    yield
    limiter.reset()


# -------------------------------------------------------------------- cookie sessions


def test_cookie_session_requires_csrf_for_writes(client, fresh):
    response = fresh.post("/api/auth/login", json={"email": "sam@homelynk.example", "password": "homelynk-demo"})
    assert response.status_code == 200
    body = response.json()
    assert "access_token" not in body and body["user"]["role"] == "homeowner"
    session_cookie = next(c for c in response.headers.get_list("set-cookie") if c.startswith("homelynk_session="))
    assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie

    assert fresh.get("/api/auth/me").status_code == 200
    assert fresh.patch("/api/auth/me", json={"town": "Innisfil"}).status_code == 403
    ok = fresh.patch("/api/auth/me", json={"town": "Barrie"}, headers={"X-CSRF-Token": body["csrf_token"]})
    assert ok.status_code == 200
    assert fresh.patch("/api/auth/me", json={"town": "Barrie"}, headers={"X-CSRF-Token": "forged"}).status_code == 403

    assert fresh.post("/api/auth/logout").status_code == 204
    assert fresh.get("/api/auth/me").status_code == 401


def test_csrf_endpoint_issues_a_token(fresh):
    first = fresh.get("/api/auth/csrf").json()["csrf_token"]
    assert first and fresh.get("/api/auth/csrf").json()["csrf_token"] == first


def test_cross_site_writes_are_blocked(client, lead_mailer):
    lead = {"kind": "early_access", "name": "Pat", "email": "pat2@homelynk.example", "consent": True}
    blocked = client.post("/api/leads", json=lead, headers={"Origin": "https://evil.example"})
    assert blocked.status_code == 403
    assert client.post("/api/leads", json=lead, headers={"Origin": "http://localhost:5173"}).status_code == 201
    assert client.post("/api/leads", json=lead).status_code == 201  # no Origin: not a browser


def test_signup_is_limited_to_public_roles(client):
    for role in ("pm", "admin"):
        response = client.post(
            "/api/auth/signup",
            json={"email": f"{role}-{uuid.uuid4().hex[:6]}@homelynk.example", "password": "password123", "name": "X", "role": role},
        )
        assert response.status_code == 422


def test_marketing_consent_is_optional_recorded_and_revocable(client):
    no_headers, no_user, _ = _signup(client, "homeowner")
    assert no_user["marketing_opt_in"] is False
    assert no_user["marketing_consent_at"] is None

    headers, user, email = _signup(client, "homeowner", marketing_opt_in=True)
    assert user["marketing_opt_in"] is True and user["marketing_consent_at"]
    with SessionLocal() as db:
        stored = db.get(User, user["id"])
        assert stored.marketing_consent_version == "signup-2026-12"
    off = client.patch("/api/auth/me", json={"marketing_opt_in": False}, headers=headers).json()
    assert off["marketing_opt_in"] is False
    on = client.patch("/api/auth/me", json={"marketing_opt_in": True}, headers=headers).json()
    assert on["marketing_opt_in"] is True and on["marketing_consent_at"]
    welcome = _notifications(event="account.welcome", to=email)[-1]
    path = re.search(r"Turn off these emails: (\S+)", welcome.body).group(1).removeprefix(settings.public_url)
    assert client.post(path).status_code == 200
    assert client.get("/api/auth/me", headers=headers).json()["marketing_opt_in"] is False


def test_marketing_opt_in_requires_business_mailing_address(client, lead_mailer, monkeypatch):
    monkeypatch.setattr(settings, "mailing_address", "")
    assert client.get("/api/auth/marketing").json() == {"mailing_address": None}
    signup = {
        "email": f"{uuid.uuid4().hex}@homelynk.example",
        "password": "correct horse 42",
        "name": "Marketing Test",
        "role": "homeowner",
        "marketing_opt_in": True,
    }
    assert client.post("/api/auth/signup", json=signup).status_code == 503
    headers, _, email = _signup(client, "homeowner")
    assert client.patch("/api/auth/me", json={"marketing_opt_in": True}, headers=headers).status_code == 503
    lead = {"kind": "contact", "name": "Marketing Test", "email": email, "consent": True, "marketing_opt_in": True}
    assert client.post("/api/leads", json=lead).status_code == 503
    lead["marketing_opt_in"] = False
    assert client.post("/api/leads", json=lead).status_code == 201
    lead["kind"] = "early_access"
    assert client.post("/api/leads", json=lead).status_code == 503


def test_early_access_consent_has_unsubscribe_link_for_all_matching_leads_and_account(client, lead_mailer):
    headers, _, email = _signup(client, "homeowner", marketing_opt_in=True)
    payload = {"kind": "early_access", "name": "Email Test", "email": email, "consent": True}
    for kind in ("early_access", "bidding_early_access"):
        assert client.post("/api/leads", json={**payload, "kind": kind}).status_code == 201
    receipt = _notifications(event="lead.early_access.ack", to=email)[-1]
    path = re.search(r"Turn off these emails: (\S+)", receipt.body).group(1).removeprefix(settings.public_url)
    with SessionLocal() as db:
        leads = db.scalars(select(Lead).where(Lead.email == email)).all()
        assert {lead.marketing_consent_version for lead in leads} == {"early_access-2026-12", "bidding_early_access-2026-12"}
        assert all(lead.marketing_opt_in and lead.marketing_consent_at and lead.marketing_unsubscribed_at is None for lead in leads)
    assert client.get(path).status_code == 200
    assert client.get("/api/auth/me", headers=headers).json()["marketing_opt_in"] is True
    assert client.post(path).status_code == 200
    assert client.post(path).status_code == 200
    assert client.get("/api/auth/me", headers=headers).json()["marketing_opt_in"] is False
    with SessionLocal() as db:
        leads = db.scalars(select(Lead).where(Lead.email == email)).all()
        assert all(not lead.marketing_opt_in and lead.marketing_unsubscribed_at for lead in leads)
    assert client.post("/api/leads", json=payload).status_code == 201
    with SessionLocal() as db:
        leads = db.scalars(select(Lead).where(Lead.email == email).order_by(Lead.id)).all()
        assert not leads[0].marketing_opt_in and leads[0].marketing_unsubscribed_at
        assert leads[-1].marketing_opt_in and leads[-1].marketing_unsubscribed_at is None
    assert client.patch("/api/auth/me", json={"notify_email": False}, headers=headers).status_code == 200
    welcome = _notifications(event="account.welcome", to=email)[-1]
    account_path = re.search(r"Turn off these emails: (\S+)", welcome.body).group(1).removeprefix(settings.public_url)
    assert client.post(account_path).status_code == 200
    with SessionLocal() as db:
        assert all(lead.marketing_unsubscribed_at for lead in db.scalars(select(Lead).where(Lead.email == email)).all())


# ------------------------------------------------------------------- password reset


def test_password_reset_flow_signs_out_old_sessions(client, fresh):
    headers, user, email = _signup(client, "homeowner")
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    response = client.post("/api/auth/password/forgot", json={"email": email})
    assert response.status_code == 202
    unknown = client.post("/api/auth/password/forgot", json={"email": "nobody-at-all@homelynk.example"})
    assert unknown.json() == response.json()  # no account enumeration

    mail = _notifications(event="account.password_reset", to=email)[-1]
    assert mail.status == "sent"
    token = re.search(r"/reset-password\?token=(\S+)", mail.body).group(1)

    reset = fresh.post("/api/auth/password/reset", json={"token": token, "password": "a brand new password"})
    assert reset.status_code == 200 and reset.json()["user"]["email"] == email
    assert client.get("/api/auth/me", headers=headers).status_code == 401  # old token no longer valid
    assert fresh.post("/api/auth/password/reset", json={"token": token, "password": "another one 123"}).status_code == 400
    assert client.post("/api/auth/token", json={"email": email, "password": "correct horse 42"}).status_code == 401
    token_for(client, email, "a brand new password")


def test_reset_rejects_garbage_token(client):
    response = client.post("/api/auth/password/reset", json={"token": "not-a-real-token", "password": "whatever123"})
    assert response.status_code == 400


# --------------------------------------------------------------------- rate limiting


def test_login_rate_limit_per_ip(client, rate_limits):
    for _ in range(10):
        client.post("/api/auth/token", json={"email": "sam@homelynk.example", "password": "homelynk-demo"})
    blocked = client.post("/api/auth/token", json={"email": "sam@homelynk.example", "password": "homelynk-demo"})
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0


def test_failed_logins_lock_the_account_for_a_while(client, rate_limits, monkeypatch):
    # Spread attempts over "different IPs" by lifting the per-IP limit, to test the per-account limit alone.
    monkeypatch.setattr(limiter, "hit", _per_account_only(limiter.hit))
    _, _, email = _signup(client, "homeowner")
    for _ in range(10):
        assert client.post("/api/auth/token", json={"email": email, "password": "wrong password"}).status_code == 401
    locked = client.post("/api/auth/token", json={"email": email, "password": "correct horse 42"})
    assert locked.status_code == 429


def _per_account_only(original):
    def hit(bucket, key, limit, window):
        if bucket == "login":
            return True, 0
        return original(bucket, key, limit, window)

    return hit


def test_lead_form_rate_limit(client, rate_limits, lead_mailer):
    lead = {"kind": "financing", "name": "Lee", "email": "lee@homelynk.example", "consent": True}
    statuses = [client.post("/api/leads", json=lead).status_code for _ in range(11)]
    assert statuses[:10] == [201] * 10 and statuses[10] == 429


# --------------------------------------------------------------------- notifications


def test_choosing_a_contractor_emails_and_texts_them(client, sam, jordan, monkeypatch):
    sent: list[httpx.Request] = []

    def twilio(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(201, json={"sid": "SM123", "status": "queued"})

    monkeypatch.setattr(settings, "sms_backend", "twilio")
    monkeypatch.setattr(settings, "twilio_account_sid", "AC123")
    monkeypatch.setattr(settings, "twilio_auth_token", "secret")
    monkeypatch.setattr(settings, "twilio_from", "+17055550199")
    monkeypatch.setattr(notifications, "_sms_transport", httpx.MockTransport(twilio))

    me = client.patch("/api/auth/me", json={"notify_sms": True}, headers=jordan).json()
    assert me["notify_sms"] is True

    created = client.post(
        "/api/projects", json={"project_type": "bathroom", "size_sqft": 60, "town": "Barrie"}, headers=sam
    ).json()
    invites = _notifications(event="lead.invited", to="jordan@homelynk.example")
    assert invites and invites[-1].status == "sent"
    assert any(r.url.path == "/2010-04-01/Accounts/AC123/Messages.json" for r in sent)

    client.post(f"/api/projects/{created['id']}/match/interest", headers=jordan)
    assert _notifications(event="match.interested", to="sam@homelynk.example")

    summary = client.get(f"/api/projects/{created['id']}/match", headers=sam).json()
    jordan_id = next(c["id"] for c in summary["contractors"] if c["company"] == "Reid Renovations")
    client.post(f"/api/projects/{created['id']}/match/{jordan_id}/choose", headers=sam)

    chosen_email = _notifications(event="match.chosen", to="jordan@homelynk.example")[-1]
    assert "705-555-0142" in chosen_email.body and chosen_email.status == "sent"
    sms_form = parse_qs(sent[-1].content.decode())
    assert sms_form["To"] == ["+17055550106"] and "chosen" in sms_form["Body"][0]
    client.patch("/api/auth/me", json={"notify_sms": False}, headers=jordan)


def test_smtp_email_has_one_click_unsubscribe(client, monkeypatch):
    captured = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            captured.append(("starttls",))

        def login(self, user, password):
            captured.append(("login", user))

        def send_message(self, message):
            captured.append(("send", message))

    monkeypatch.setattr(notifications.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(settings, "smtp_user", "mailer")
    monkeypatch.setattr(settings, "mailing_address", "123 Example St, Barrie ON")

    _signup(client, "supplier", company="Test Supply")
    message = next(item[1] for item in captured if item[0] == "send")
    assert ("starttls",) in captured and ("login", "mailer") in captured
    assert message["Reply-To"] == settings.team_email
    assert message["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "/api/notifications/unsubscribe?token=" in message["List-Unsubscribe"]
    assert "123 Example St, Barrie ON" in message.get_content()


def test_a_line_break_in_typed_text_cannot_block_an_email(client, monkeypatch):
    # Subjects quote what people typed: a lead's name, a project's title or town. Text boxes in the
    # browser drop line breaks, but the API keeps them, and EmailMessage refuses a Subject header
    # with a CR or LF. The team never got the lead, and the visitor got a 503 on every try.
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            pass

        def login(self, user, password):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(notifications.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")

    lead = {
        "kind": "pm_consultation",
        "name": "Pat\r\nLee",
        "email": "pat.lee@homelynk.example",
        "details": {"budget": "$50k"},
        "consent": True,
    }
    assert client.post("/api/leads", json=lead).status_code == 201
    subjects = [message["Subject"] for message in sent]
    assert any(subject.endswith(" from Pat Lee") for subject in subjects), subjects
    assert not [subject for subject in subjects if "\r" in subject or "\n" in subject]


def test_what_a_visitor_types_cannot_set_an_emails_unsubscribe_link(client, monkeypatch):
    # The team's copy of a lead quotes what the visitor typed, one "key: value" line per detail.
    # A detail named "Turn off these emails" made a line that sending took for the footer's
    # unsubscribe link, so the team's mail app offered a one-click unsubscribe that would send a
    # request to an address the visitor chose.
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            pass

        def login(self, user, password):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(notifications.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")

    lead = {
        "kind": "early_access",
        "name": "Sam Rivera",
        "email": "sam.rivera@homelynk.example",
        "details": {"Turn off these emails": "https://attacker.example/one-click"},
        "consent": True,
    }
    assert client.post("/api/leads", json=lead).status_code == 201
    team = next(message for message in sent if message["To"] == settings.team_email)
    receipt = next(message for message in sent if message["To"] == lead["email"])
    assert team["List-Unsubscribe"] is None and team["List-Unsubscribe-Post"] is None
    assert "/api/notifications/unsubscribe-lead?token=" in receipt["List-Unsubscribe"]
    assert receipt["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_failed_sends_stay_in_outbox_and_can_be_retried(client, admin, monkeypatch):
    class Broken:
        def send(self, *args, **kwargs):
            raise ConnectionError("mail server down")

    monkeypatch.setattr(notifications, "email_provider", lambda: Broken())
    _, _, email = _signup(client, "homeowner")
    failed = _notifications(event="account.welcome", to=email)[-1]
    assert failed.status == "failed" and "mail server down" in failed.error

    monkeypatch.undo()
    retried = client.post(f"/api/admin/notifications/{failed.id}/retry", headers=admin)
    assert retried.status_code == 200 and retried.json()["status"] == "sent"


def test_unsubscribe_link(client):
    headers, user, email = _signup(client, "homeowner")
    welcome = _notifications(event="account.welcome", to=email)[-1]
    link = re.search(r"Turn off these emails: (\S+)", welcome.body).group(1)
    path = link.removeprefix(settings.public_url)

    page = client.get(path)
    assert page.status_code == 200 and "Unsubscribe" in page.text and '<form method="post">' in page.text
    assert client.get("/api/auth/me", headers=headers).json()["notify_email"] is True  # a GET changes nothing

    done = client.post(path)
    assert done.status_code == 200 and "unsubscribed" in done.text
    assert client.get("/api/auth/me", headers=headers).json()["notify_email"] is False
    assert client.get("/api/notifications/unsubscribe?token=bogus").status_code == 200


def test_lead_sends_receipt_and_team_alert(client, lead_mailer):
    client.post(
        "/api/leads",
        json={"kind": "supplier_inquiry", "name": "Robin Shaw", "email": "robin@homelynk.example", "consent": True},
    )
    assert _notifications(event="lead.supplier_inquiry.ack", to="robin@homelynk.example")
    team = _notifications(event="lead.supplier_inquiry.team", to="team@homelynk.example")[-1]
    assert "Robin Shaw" in team.subject


def test_lead_form_reports_missing_configuration_and_delivery_failure(client, lead_mailer, monkeypatch):
    payload = {"kind": "contact", "name": "Casey", "email": f"{uuid.uuid4().hex}@homelynk.example", "consent": True}
    monkeypatch.setattr(settings, "team_email", "")
    unavailable = client.post("/api/leads", json=payload)
    assert unavailable.status_code == 503
    with SessionLocal() as db:
        assert db.scalar(select(Lead).where(Lead.email == payload["email"])) is None

    monkeypatch.setattr(settings, "team_email", "team@homelynk.example")

    def fail_send(*args, **kwargs):
        raise ConnectionError("SMTP unavailable")

    monkeypatch.setattr(notifications.SmtpEmail, "send", fail_send)
    failed = client.post("/api/leads", json=payload)
    assert failed.status_code == 503 and "saved" in failed.json()["detail"]
    assert _notifications(event="lead.contact.team", to="team@homelynk.example")[-1].status == "failed"
    assert not _notifications(event="lead.contact.ack", to=payload["email"])


def test_homeowner_lead_fee_is_accepted_then_charged_only_after_selection(client, admin, monkeypatch):
    monkeypatch.setattr(settings, "homeowner_lead_fee", 35)
    homeowner, owner, _ = _signup(client, "homeowner")
    contractor, worker, _ = _signup(client, "contractor", company="Lead Fee Test", town="Orillia")
    assert client.patch(
        "/api/auth/me", json={"specialties": ["kitchen"], "service_area": ["Orillia"]}, headers=contractor
    ).status_code == 200
    assert client.patch(
        f"/api/admin/users/{worker['id']}",
        json={"badges": ["business", "insurance"], "insurance_expires_on": str(date.today() + timedelta(days=30))},
        headers=admin,
    ).status_code == 200
    project = client.post(
        "/api/projects", json={"project_type": "kitchen", "town": "Orillia"}, headers=homeowner
    ).json()
    invited = client.get(f"/api/projects/{project['id']}", headers=contractor).json()
    assert invited["homeowner_lead_fee"] == 35 and invited["homeowner_contact"] is None
    assert client.post(f"/api/projects/{project['id']}/match/interest", headers=contractor).status_code == 409
    interested = client.post(
        f"/api/projects/{project['id']}/match/interest", json={"expected_fee": 35}, headers=contractor
    )
    assert interested.status_code == 200
    assert client.get("/api/auth/me", headers=contractor).json()["credit_balance"] == 0

    selected = client.post(f"/api/projects/{project['id']}/match/{worker['id']}/choose", headers=homeowner)
    assert selected.status_code == 200
    pending = client.get(f"/api/projects/{project['id']}", headers=contractor).json()
    assert pending["homeowner_contact"] is None and pending["homeowner_lead_fee_paid"] is False
    assert owner["email"] not in _notifications(event="match.chosen", to=worker["email"])[-1].body
    assert client.post(f"/api/projects/{project['id']}/match/pay", headers=contractor).status_code == 402
    assert client.post(
        f"/api/admin/users/{worker['id']}/credits", json={"amount": 50, "note": "Test lead credit"}, headers=admin
    ).status_code == 200
    paid = client.post(f"/api/projects/{project['id']}/match/pay", headers=contractor)
    assert paid.status_code == 200 and paid.json()["homeowner_contact"]["email"] == owner["email"]
    assert client.post(f"/api/projects/{project['id']}/match/pay", headers=contractor).status_code == 200
    assert client.get("/api/auth/me", headers=contractor).json()["credit_balance"] == 15
    client.delete(f"/api/projects/{project['id']}/match/{worker['id']}/choose", headers=homeowner)
    client.post(f"/api/projects/{project['id']}/match/{worker['id']}/choose", headers=homeowner)
    assert client.get("/api/auth/me", headers=contractor).json()["credit_balance"] == 15
    with SessionLocal() as db:
        assert len(db.scalars(select(CreditEntry).where(CreditEntry.user_id == worker["id"], CreditEntry.kind == "lead_fee")).all()) == 1


# -------------------------------------------------------------------- billing (demo)


def test_bids_need_verification_and_credit(client, admin):
    sub, user, _ = _signup(client, "contractor", trade="electrical")
    board = client.get("/api/projects", params={"scope": "board"}, headers=sub).json()
    package = next(p for p in board if p["bid_fee"])
    assert client.post("/api/bids", json={"project_id": package["id"], "amount": 10000}, headers=sub).status_code == 403
    verified = client.patch(
        f"/api/admin/users/{user['id']}",
        json={"badges": ["business", "insurance"], "insurance_expires_on": str(date.today() + timedelta(days=30))},
        headers=admin,
    )
    assert verified.status_code == 200
    response = client.post("/api/bids", json={"project_id": package["id"], "amount": 10000}, headers=sub)
    assert response.status_code == 402 and "Top up" in response.json()["detail"]


def test_demo_top_up_and_pro_plan(client):
    sub, _, _ = _signup(client, "contractor", trade="electrical")
    checkout = client.post("/api/billing/topup", json={"amount": 50}, headers=sub).json()
    assert checkout["checkout_url"].endswith(f"/billing/checkout?payment={checkout['payment_id']}")

    paid = client.post(f"/api/billing/demo/{checkout['payment_id']}/complete", headers=sub)
    assert paid.status_code == 200 and paid.json()["status"] == "paid"
    again = client.post(f"/api/billing/demo/{checkout['payment_id']}/complete", headers=sub)
    assert again.status_code == 200
    overview = client.get("/api/billing", headers=sub).json()
    assert overview["credit_balance"] == 50  # not doubled by the second call
    assert overview["entries"][0]["kind"] == "topup" and overview["entries"][0]["balance_after"] == 50

    assert client.post("/api/billing/topup", json={"amount": 75}, headers=sub).status_code == 422

    pro = client.post("/api/billing/subscribe", json={"interval": "month"}, headers=sub).json()
    client.post(f"/api/billing/demo/{pro['payment_id']}/complete", headers=sub)
    assert client.get("/api/auth/me", headers=sub).json()["plan"] == "pro"
    board = client.get("/api/projects", params={"scope": "board"}, headers=sub).json()
    assert all(p["bid_fee"] == 0 for p in board if p["contract_value"] <= 25_000)

    assert client.post("/api/billing/subscribe", json={"interval": "year"}, headers=sub).status_code == 400
    cancelled = client.post("/api/billing/cancel", headers=sub).json()
    assert cancelled["plan"] == "pay_per_bid"


def test_billing_is_for_contractors_and_owners_only(client, sam, jordan):
    assert client.get("/api/billing", headers=sam).status_code == 403
    other, _, _ = _signup(client, "contractor")
    mine = client.post("/api/billing/topup", json={"amount": 50}, headers=jordan).json()
    assert client.post(f"/api/billing/demo/{mine['payment_id']}/complete", headers=other).status_code == 404
    assert client.get(f"/api/billing/payments/{mine['payment_id']}", headers=other).status_code == 404


# ------------------------------------------------------------------ billing (Stripe)


@pytest.fixture
def stripe_mode(monkeypatch):
    calls: list[httpx.Request] = []
    sessions: dict[str, dict] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.method == "POST" and request.url.path == "/v1/checkout/sessions":
            sid = f"cs_test_{uuid.uuid4().hex[:14]}"  # Stripe ids are unique across the account
            sessions[sid] = {"id": sid, "url": f"https://checkout.stripe.com/c/pay/{sid}", "payment_status": "unpaid"}
            return httpx.Response(200, json=sessions[sid])
        if request.method == "GET" and request.url.path.startswith("/v1/checkout/sessions/"):
            return httpx.Response(200, json=sessions[request.url.path.rsplit("/", 1)[1]])
        if request.method == "POST" and request.url.path.startswith("/v1/subscriptions/"):
            return httpx.Response(200, json={"id": "sub_1", "status": "active", "cancel_at_period_end": True, "cancel_at": 1893456000})
        return httpx.Response(404, json={"error": {"message": "no such route in the mock"}})

    monkeypatch.setattr(settings, "payments_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")
    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_test")
    monkeypatch.setattr(settings, "stripe_price_pro_monthly", "price_monthly")
    monkeypatch.setattr(settings, "stripe_tax_rate_id", "txr_hst")
    monkeypatch.setattr(billing, "_stripe_transport", httpx.MockTransport(handler))
    return calls, sessions


def _webhook(client, event: dict, secret="whsec_test"):
    payload = json.dumps(event).encode()
    return client.post(
        "/api/billing/stripe/webhook",
        content=payload,
        headers={"Stripe-Signature": sign_payload(payload, secret), "Content-Type": "application/json"},
    )


def test_stripe_top_up_via_signed_webhook(client, stripe_mode):
    calls, sessions = stripe_mode
    sub, user, _ = _signup(client, "contractor", trade="plumbing")
    checkout = client.post("/api/billing/topup", json={"amount": 100}, headers=sub).json()
    assert checkout["checkout_url"].startswith("https://checkout.stripe.com/")

    sent = parse_qs(calls[-1].content.decode())
    assert calls[-1].headers["authorization"] == "Bearer sk_test_123" and calls[-1].headers["idempotency-key"]
    assert sent["mode"] == ["payment"]
    assert sent["line_items[0][price_data][currency]"] == ["cad"]
    assert sent["line_items[0][price_data][unit_amount]"] == ["10000"]
    assert sent["line_items[0][tax_rates][0]"] == ["txr_hst"]
    assert sent["metadata[payment_id]"] == [str(checkout["payment_id"])]
    assert sent["customer_creation"] == ["always"]

    session_id = next(iter(sessions))
    event = {
        "id": "evt_1",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": session_id,
                "payment_status": "paid",
                "customer": "cus_123",
                "total_details": {"amount_tax": 1300},
            }
        },
    }
    assert _webhook(client, event, secret="whsec_wrong").status_code == 400
    assert _webhook(client, event).status_code == 200
    assert _webhook(client, event).status_code == 200  # Stripe retries: applied once

    overview = client.get("/api/billing", headers=sub).json()
    assert overview["credit_balance"] == 100
    with SessionLocal() as db:
        payment = db.get(Payment, checkout["payment_id"])
        assert payment.status == "paid" and payment.tax_cents == 1300
        assert db.get(User, user["id"]).stripe_customer_id == "cus_123"


def test_stripe_return_page_syncs_without_webhook(client, stripe_mode):
    _, sessions = stripe_mode
    sub, _, _ = _signup(client, "contractor", trade="painting")
    checkout = client.post("/api/billing/topup", json={"amount": 50}, headers=sub).json()
    pending = client.get(f"/api/billing/payments/{checkout['payment_id']}", headers=sub).json()
    assert pending["status"] == "pending"
    sessions[next(reversed(list(sessions)))]["payment_status"] = "paid"
    assert client.get(f"/api/billing/payments/{checkout['payment_id']}", headers=sub).json()["status"] == "paid"


def test_webhook_landing_during_a_return_page_check_grants_credit_once(client, stripe_mode, monkeypatch):
    # The return page asks Stripe about a pending checkout while Stripe sends the webhook, so the
    # two often overlap. Here the webhook completes the payment while the page's request is still
    # waiting for Stripe's answer; that request must not grant the same top-up a second time.
    _, sessions = stripe_mode
    sub, _, _ = _signup(client, "contractor", trade="painting")
    checkout = client.post("/api/billing/topup", json={"amount": 50}, headers=sub).json()
    session_id = next(reversed(list(sessions)))
    sessions[session_id]["payment_status"] = "paid"
    event = {
        "id": "evt_overlap",
        "type": "checkout.session.completed",
        "data": {"object": {"id": session_id, "payment_status": "paid"}},
    }
    stripe_api = billing._stripe_transport
    webhooks = []

    def answer_after_the_webhook(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and not webhooks:
            webhooks.append(_webhook(client, event).status_code)
        return stripe_api.handle_request(request)

    monkeypatch.setattr(billing, "_stripe_transport", httpx.MockTransport(answer_after_the_webhook))
    payment = client.get(f"/api/billing/payments/{checkout['payment_id']}", headers=sub).json()

    assert webhooks == [200] and payment["status"] == "paid"
    assert client.get("/api/billing", headers=sub).json()["credit_balance"] == 50
    with SessionLocal() as db:
        granted = db.scalars(select(CreditEntry.amount).where(CreditEntry.payment_id == checkout["payment_id"])).all()
    assert granted == [50]


def test_stripe_subscription_lifecycle(client, stripe_mode):
    calls, sessions = stripe_mode
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    client.post("/api/billing/subscribe", json={"interval": "month"}, headers=sub)
    sent = parse_qs(calls[-1].content.decode())
    assert sent["mode"] == ["subscription"] and sent["line_items[0][price]"] == ["price_monthly"]
    assert sent["subscription_data[metadata][user_id]"] == [str(user["id"])]

    session_id = list(sessions)[-1]
    completed = {
        "type": "checkout.session.completed",
        "data": {"object": {"id": session_id, "payment_status": "paid", "customer": "cus_9", "subscription": "sub_1"}},
    }
    assert _webhook(client, completed).status_code == 200
    assert client.get("/api/auth/me", headers=sub).json()["plan"] == "pro"

    cancelled = client.post("/api/billing/cancel", headers=sub).json()
    assert cancelled["plan"] == "pro" and cancelled["plan_ends_at"].startswith("2030-01-01")

    deleted = {"type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1", "status": "canceled"}}}
    assert _webhook(client, deleted).status_code == 200
    me = client.get("/api/auth/me", headers=sub).json()
    assert me["plan"] == "pay_per_bid" and me["plan_ends_at"] is None


def _pro_state(client, headers, user_id):
    me = client.get("/api/auth/me", headers=headers).json()
    with SessionLocal() as db:
        return me["plan"], me["plan_ends_at"], db.get(User, user_id).stripe_subscription_id


def _start_pro_checkout(client, headers, calls) -> dict:
    """Start a Pro checkout. Returns the metadata Stripe copies onto the subscription it creates."""
    assert client.post("/api/billing/subscribe", json={"interval": "month"}, headers=headers).status_code == 200
    sent = parse_qs(calls[-1].content.decode())
    return {key: sent[f"subscription_data[metadata][{key}]"][0] for key in ("payment_id", "user_id")}


def _new_subscription_id() -> str:
    return f"sub_{uuid.uuid4().hex[:14]}"  # Stripe ids are unique across the account


def _buy_pro(client, headers, stripe_mode) -> tuple[str, dict]:
    """Buy Pro through a checkout that completes. Returns the subscription's id and metadata."""
    calls, sessions = stripe_mode
    metadata = _start_pro_checkout(client, headers, calls)
    subscription = _new_subscription_id()
    session = {"id": list(sessions)[-1], "payment_status": "paid", "customer": "cus_7", "subscription": subscription}
    assert _webhook(client, {"type": "checkout.session.completed", "data": {"object": session}}).status_code == 200
    return subscription, metadata


@pytest.mark.parametrize(
    "kind, late",
    [
        ("customer.subscription.updated", {"status": "active", "cancel_at_period_end": True, "cancel_at": 1893456000}),
        ("customer.subscription.updated", {"status": "canceled"}),
        ("customer.subscription.deleted", {"status": "canceled"}),
    ],
    ids=["update-while-cancelling", "update-ended", "deleted"],
)
def test_events_for_a_replaced_subscription_leave_the_new_one_alone(client, stripe_mode, kind, late):
    # A contractor can cancel Pro and buy it again before the paid period ends. The old
    # subscription still ends on schedule, and Stripe doesn't promise to deliver its other events
    # in order. Those events used to end the Pro plan the contractor had just paid for, or put the
    # old subscription back on file, so a later cancel would stop the wrong one.
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    first, first_metadata = _buy_pro(client, sub, stripe_mode)
    assert client.post("/api/billing/cancel", headers=sub).status_code == 200
    second, _ = _buy_pro(client, sub, stripe_mode)
    assert _pro_state(client, sub, user["id"]) == ("pro", None, second)

    event = {"type": kind, "data": {"object": {"id": first, "metadata": first_metadata, **late}}}
    assert _webhook(client, event).status_code == 200
    assert _pro_state(client, sub, user["id"]) == ("pro", None, second)


def test_a_late_update_for_an_ended_subscription_does_not_restore_pro(client, stripe_mode):
    # Stripe retries an update it couldn't deliver, so the one sent when the contractor cancelled
    # can arrive after the subscription has ended. It used to put them back on Pro, with no
    # subscription left whose end would take it away again.
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    subscription, metadata = _buy_pro(client, sub, stripe_mode)
    assert client.post("/api/billing/cancel", headers=sub).status_code == 200
    ended = {"type": "customer.subscription.deleted", "data": {"object": {"id": subscription, "status": "canceled"}}}
    assert _webhook(client, ended).status_code == 200
    assert _pro_state(client, sub, user["id"]) == ("pay_per_bid", None, None)

    late = {"id": subscription, "status": "active", "cancel_at_period_end": True, "cancel_at": 1764547200, "metadata": metadata}
    assert _webhook(client, {"type": "customer.subscription.updated", "data": {"object": late}}).status_code == 200
    assert _pro_state(client, sub, user["id"]) == ("pay_per_bid", None, None)


@pytest.mark.parametrize("kind", ["customer.subscription.updated", "customer.subscription.deleted"])
def test_a_new_subscription_ending_before_checkout_completes_keeps_the_paid_plan(client, stripe_mode, kind):
    # A contractor who cancelled still has Pro until the paid period ends, and can start buying it
    # again. If the new subscription ends before its checkout completes (its first payment fails,
    # say), there is nothing to end: it used to take away the Pro plan they had already paid for.
    calls, _ = stripe_mode
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    _buy_pro(client, sub, stripe_mode)
    assert client.post("/api/billing/cancel", headers=sub).status_code == 200
    paid_for = _pro_state(client, sub, user["id"])
    assert paid_for[0] == "pro" and paid_for[1] is not None

    metadata = _start_pro_checkout(client, sub, calls)
    expired = {"id": _new_subscription_id(), "status": "incomplete_expired", "metadata": metadata}
    assert _webhook(client, {"type": kind, "data": {"object": expired}}).status_code == 200
    assert _pro_state(client, sub, user["id"]) == paid_for


def test_subscription_update_before_checkout_completes_still_starts_pro(client, stripe_mode):
    # Stripe may send the new subscription's update before checkout.session.completed. With no
    # subscription on file yet, the metadata from its checkout is how the contractor is found.
    calls, _ = stripe_mode
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    metadata = _start_pro_checkout(client, sub, calls)
    early = {"id": _new_subscription_id(), "status": "active", "metadata": metadata}
    assert _webhook(client, {"type": "customer.subscription.updated", "data": {"object": early}}).status_code == 200
    assert _pro_state(client, sub, user["id"]) == ("pro", None, early["id"])


def test_webhook_signature_rules():
    payload = b'{"type":"ping"}'
    header = sign_payload(payload, "whsec_x", timestamp=1_700_000_000)
    assert verify_webhook(payload, header + ",v0=ignored,payload=abc", "whsec_x", now=1_700_000_100) == {"type": "ping"}
    with pytest.raises(SignatureError, match="tolerance"):
        verify_webhook(payload, header, "whsec_x", now=1_700_000_000 + 301)  # too old
    with pytest.raises(SignatureError, match="mismatch"):
        verify_webhook(b'{"type":"pong"}', header, "whsec_x", now=1_700_000_000)  # body changed


def test_form_encoding_matches_stripe_brackets():
    pairs = encode_form({"line_items": [{"price_data": {"currency": "cad"}, "quantity": 1}], "flag": True, "skip": None})
    assert pairs == [("line_items[0][price_data][currency]", "cad"), ("line_items[0][quantity]", "1"), ("flag", "true")]


def test_stripe_client_closes_its_connection_after_each_call(monkeypatch):
    # billing.stripe_client() builds a client for every call. The client was never closed, so each
    # checkout, portal visit and status check left a connection to Stripe open until garbage collection.
    import gc
    import threading
    import warnings
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import stripe_client

    class KeepAliveStripe(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keeps connections open, as api.stripe.com does

        def do_GET(self):
            body = json.dumps({"id": "cs_1"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), KeepAliveStripe)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(stripe_client, "API_BASE", f"http://127.0.0.1:{server.server_port}/v1")
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            for _ in range(3):
                assert stripe_client.StripeClient("sk_test_123").retrieve_checkout_session("cs_1") == {"id": "cs_1"}
            gc.collect()
    finally:
        server.shutdown()
        server.server_close()
    assert [str(w.message) for w in caught if issubclass(w.category, ResourceWarning)] == []


def test_launch_check_stripe_calls_keep_their_shorter_timeout(monkeypatch):
    from ops import checks

    timeouts = []

    def handler(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"])
        return httpx.Response(200, json={})

    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")
    monkeypatch.setattr(checks, "_stripe_transport", httpx.MockTransport(handler))
    checks.stripe_client().get("/balance")
    billing.StripeClient("sk_test_123", transport=httpx.MockTransport(handler)).get("/balance")
    assert [t["read"] for t in timeouts] == [checks.TIMEOUT, 30]


# --------------------------------------------------------------------------- storage


def test_s3_storage_writes_public_objects():
    with mock_aws():
        s3 = boto3.client("s3", region_name="ca-central-1")
        s3.create_bucket(Bucket="homelynk-test", CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
        storage = S3Storage("homelynk-test", "https://cdn.homelynk.example/", client=s3)
        url = storage.save("abc.png", PNG_1PX, "image/png")
        assert url == "https://cdn.homelynk.example/uploads/abc.png"
        stored = s3.get_object(Bucket="homelynk-test", Key="uploads/abc.png")
        assert stored["ContentType"] == "image/png" and stored["Body"].read() == PNG_1PX
        assert "immutable" in stored["CacheControl"]


def test_upload_endpoint_uses_configured_storage(client, alex):
    with mock_aws():
        s3 = boto3.client("s3", region_name="ca-central-1")
        s3.create_bucket(Bucket="homelynk-test", CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
        set_storage(S3Storage("homelynk-test", "https://cdn.homelynk.example", client=s3))
        try:
            response = client.post("/api/uploads", files={"file": ("x.png", PNG_1PX, "image/png")}, headers=alex)
            assert response.status_code == 201
            assert response.json()["url"].startswith("https://cdn.homelynk.example/uploads/")
            product = client.post(
                "/api/products",
                json={"name": "S3 photo test", "category": "Tile", "project_type": "bathroom", "photo_url": response.json()["url"]},
                headers=alex,
            )
            assert product.status_code == 201
        finally:
            set_storage(LocalStorage(settings.upload_dir))


# ----------------------------------------------------------------------------- admin


def test_admin_is_admin_only(client, sam, riley):
    for headers in (sam, riley):
        assert client.get("/api/admin/summary", headers=headers).status_code == 403


def test_admin_summary_and_user_search(client, admin):
    summary = client.get("/api/admin/summary", headers=admin).json()
    assert summary["users"]["contractor"] >= 10 and "revenue_cents_30_days" in summary
    found = client.get("/api/admin/users", params={"q": "reid"}, headers=admin).json()
    assert [u["company"] for u in found] == ["Reid Renovations"]


def test_admin_verifies_badges_and_lapsed_insurance_hides_badge(client, admin, sam):
    _, contractor, email = _signup(client, "contractor", company="Lapse Test Co", town="Barrie")
    updated = client.patch(
        f"/api/admin/users/{contractor['id']}",
        json={"badges": ["business", "insurance"], "insurance_expires_on": str(date.today() + timedelta(days=30))},
        headers=admin,
    ).json()
    assert updated["active_badges"] == ["business", "insurance"]
    assert _notifications(event="verification.badge_added", to=email)

    lapsed = client.patch(
        f"/api/admin/users/{contractor['id']}",
        json={"insurance_expires_on": str(date.today() - timedelta(days=1))},
        headers=admin,
    ).json()
    assert lapsed["badges"] == ["business", "insurance"] and lapsed["active_badges"] == ["business"]

    audit = client.get("/api/admin/audit", headers=admin).json()
    assert any(a["action"] == "user.updated" and a["target_id"] == contractor["id"] for a in audit)


def test_document_badges_need_expiry_and_licence_expires(client, admin):
    _, contractor, _ = _signup(client, "contractor", company="Licence Test")
    path = f"/api/admin/users/{contractor['id']}"
    assert client.patch(path, json={"badges": ["licence"]}, headers=admin).status_code == 422
    expiry = date.today() + timedelta(days=1)
    verified = client.patch(
        path, json={"badges": ["licence", "wsib"], "licence_expires_on": str(expiry), "wsib_expires_on": str(expiry)}, headers=admin
    )
    assert set(verified.json()["active_badges"]) == {"licence", "wsib"}
    expired = client.patch(
        path, json={"licence_expires_on": str(date.today() - timedelta(days=1))}, headers=admin
    ).json()
    assert expired["badges"] == ["licence", "wsib"] and expired["active_badges"] == ["wsib"]


def test_expired_verification_removes_contractor_from_new_matching(client, admin):
    homeowner, _, _ = _signup(client, "homeowner")
    contractor, worker, worker_email = _signup(client, "contractor", company="Expiry Test", town="Unique Test Town")
    client.patch("/api/auth/me", json={"specialties": ["kitchen"], "service_area": ["Unique Test Town"]}, headers=contractor)
    project = client.post(
        "/api/projects", json={"project_type": "kitchen", "town": "Unique Test Town"}, headers=homeowner
    ).json()
    assert project["invited_count"] == 0
    client.patch(
        f"/api/admin/users/{worker['id']}",
        json={"badges": ["business", "insurance"], "insurance_expires_on": str(date.today() + timedelta(days=30))},
        headers=admin,
    )
    assert client.post(f"/api/projects/{project['id']}/match", headers=homeowner).json()["invited"] == 1
    assert client.post(f"/api/projects/{project['id']}/match", headers=homeowner).json()["invited"] == 1
    assert len(_notifications(event="lead.invited", to=worker_email)) == 1
    client.post(f"/api/projects/{project['id']}/match/interest", headers=contractor)
    client.patch(
        f"/api/admin/users/{worker['id']}", json={"insurance_expires_on": str(date.today() - timedelta(days=1))}, headers=admin
    )
    summary = client.get(f"/api/projects/{project['id']}/match", headers=homeowner).json()
    assert summary["interested"] == 0 and summary["contractors"] == []
    assert client.get(f"/api/projects/{project['id']}", headers=homeowner).json()["interested_count"] == 0
    assert client.post(f"/api/projects/{project['id']}/match/{worker['id']}/choose", headers=homeowner).status_code == 409


def test_admin_deactivation_signs_user_out(client, admin):
    headers, user, email = _signup(client, "homeowner")
    me_admin = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/admin/users/{me_admin['id']}", json={"is_active": False}, headers=admin).status_code == 409
    client.patch(f"/api/admin/users/{user['id']}", json={"is_active": False}, headers=admin)
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.post("/api/auth/token", json={"email": email, "password": "correct horse 42"}).status_code == 403
    client.patch(f"/api/admin/users/{user['id']}", json={"is_active": True}, headers=admin)
    token_for(client, email, "correct horse 42")


def test_admin_creates_staff(client, admin):
    email = f"pm-{uuid.uuid4().hex[:6]}@homelynk.example"
    created = client.post(
        "/api/admin/users",
        json={"email": email, "name": "New PM", "role": "pm", "password": "a long staff password"},
        headers=admin,
    )
    assert created.status_code == 201 and created.json()["role"] == "pm"
    assert client.get("/api/leads", headers=token_for(client, email, "a long staff password")).status_code == 200


def test_admin_leads_csv_escapes_formulas(client, admin, lead_mailer):
    client.post(
        "/api/leads",
        json={"kind": "early_access", "name": "=HYPERLINK(evil)", "email": "csv@homelynk.example", "consent": True},
    )
    export = client.get("/api/admin/leads.csv", headers=admin)
    assert export.status_code == 200 and export.headers["content-type"].startswith("text/csv")
    assert "'=HYPERLINK(evil)" in export.text


def test_admin_approves_held_package(client, admin, jordan):
    held = client.post(
        "/api/projects",
        json={"kind": "trade_package", "trade": "painting", "title": "Held for admin", "town": "Barrie",
              "size_sqft": 3000, "price_low": 500, "price_high": 900},
        headers=jordan,
    ).json()
    assert held["status"] == "held"
    queue = client.get("/api/admin/packages", headers=admin).json()
    assert held["id"] in [p["id"] for p in queue]
    approved = client.post(f"/api/admin/packages/{held['id']}/approve", headers=admin).json()
    assert approved["status"] == "open" and approved["price_check"] == "passed"
    assert client.post(f"/api/admin/packages/{held['id']}/approve", headers=admin).status_code == 409


def test_admin_payments_and_notifications_lists(client, admin):
    assert client.get("/api/admin/payments", headers=admin).status_code == 200
    rows = client.get("/api/admin/notifications", params={"status": "sent"}, headers=admin).json()
    assert rows and all(r["status"] == "sent" for r in rows)


# -------------------------------------------------------------------------- migrations


def test_v1_database_is_stamped_and_upgraded(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, event, inspect, text

    import database

    engine = create_engine(f"sqlite:///{tmp_path / 'v1.db'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    config = Config(str(database.BASE_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
        connection.execute(text("DROP TABLE alembic_version"))  # what a v1 create_all database looks like
        connection.execute(
            text(
                "INSERT INTO users (email, password_hash, name, role, specialties, service_area, badges, plan,"
                " credit_balance, is_sample, created_at) VALUES ('old@homelynk.example', 'x', 'Old', 'homeowner',"
                " '[]', '[]', '[]', 'pay_per_bid', 0, 0, '2026-01-01')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO users (id, email, password_hash, name, role, specialties, service_area, badges, plan,"
                " credit_balance, is_sample, created_at) VALUES (42, 'supplier@homelynk.example', 'x', 'Supplier', 'supplier',"
                " '[]', '[]', '[]', 'pay_per_bid', 0, 0, '2026-01-01')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO products (id, supplier_id, name, category, project_type, offer, status, impressions, clicks, created_at)"
                " VALUES (101, 42, 'Existing tile', 'Tile', 'bathroom', '', 'showing', 4, 2, '2026-01-01')"
            )
        )

    database.migrate(engine)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0003"
        assert connection.execute(text("SELECT is_active, notify_email FROM users WHERE email = 'old@homelynk.example'")).one() == (1, 1)
        assert "credit_entries" in inspect(connection).get_table_names()
        assert connection.execute(text("SELECT name, impressions, clicks FROM products WHERE id = 101")).one() == ("Existing tile", 4, 2)
        assert connection.execute(text("SELECT project_type FROM product_project_types WHERE product_id = 101")).scalar() == "bathroom"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
    engine.dispose()


def test_v2_upgrade_preserves_bid_ledger_and_product_placements(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, event, text

    import database

    engine = create_engine(f"sqlite:///{tmp_path / 'v2.db'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    config = Config(str(database.BASE_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False
    with database.migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0002")
        connection.execute(text(
            "INSERT INTO users (id, email, password_hash, name, role, specialties, service_area, badges, plan,"
            " credit_balance, is_sample, created_at) VALUES"
            " (1, 'supplier@example.test', 'x', 'Supplier', 'supplier', '[]', '[]', '[]', 'pay_per_bid', 0, 0, '2026-01-01'),"
            " (2, 'sub@example.test', 'x', 'Sub', 'contractor', '[]', '[]', '[]', 'pay_per_bid', 40, 0, '2026-01-01')"
        ))
        connection.execute(text(
            "INSERT INTO products (id, supplier_id, name, category, project_type, offer, status, impressions, clicks, created_at)"
            " VALUES (101, 1, 'Existing tile', 'Tile', 'bathroom', '', 'showing', 4, 2, '2026-01-01')"
        ))
        connection.execute(text(
            "INSERT INTO projects (id, owner_id, kind, title, town, description, status, flagged_by, created_at, updated_at)"
            " VALUES (201, 2, 'trade_package', 'Existing package', 'Barrie', '', 'open', '[]', '2026-01-01', '2026-01-01')"
        ))
        connection.execute(text(
            "INSERT INTO bids (id, project_id, bidder_id, amount, message, fee, fee_credited, status, created_at)"
            " VALUES (301, 201, 2, 4000, '', 10, 0, 'submitted', '2026-01-01')"
        ))
        connection.execute(text(
            "INSERT INTO credit_entries (id, user_id, kind, amount, balance_after, bid_id, note, created_at)"
            " VALUES (401, 2, 'bid_fee', -10, 40, 301, 'Existing fee', '2026-01-01')"
        ))

    database.migrate(engine)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT project_id, bid_id, amount FROM credit_entries WHERE id = 401")).one() == (201, 301, -10)
        assert connection.execute(text("SELECT project_type FROM product_project_types WHERE product_id = 101")).scalar() == "bathroom"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
    with database.migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0002")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0002"
        assert connection.execute(text("SELECT project_type FROM products WHERE id = 101")).scalar() == "bathroom"
        assert connection.execute(text("SELECT bid_id, amount FROM credit_entries WHERE id = 401")).one() == (301, -10)
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
    engine.dispose()


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ("account_consent", "account email consent"),
        ("licence", "licence verification"),
        ("lead_fee", "homeowner lead fee"),
        ("refund", "bid refund history"),
        ("placements", "additional product placements"),
    ],
)
def test_v3_downgrade_refuses_to_discard_new_data(tmp_path, changed, message):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, event, text
    from sqlalchemy.orm import Session

    import database
    from models import Match, Product, ProductProjectType, Project

    engine = create_engine(f"sqlite:///{tmp_path / 'v3.db'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    database.migrate(engine)
    with Session(engine) as db:
        homeowner = User(email="owner@example.test", password_hash="x", name="Owner", role="homeowner")
        contractor = User(email="sub@example.test", password_hash="x", name="Sub", role="contractor")
        supplier = User(email="supplier@example.test", password_hash="x", name="Supplier", role="supplier")
        project = Project(owner=homeowner, kind="homeowner", title="Kitchen", town="Barrie")
        match = Match(project=project, contractor=contractor, status="interested")
        product = Product(
            supplier=supplier, name="Tile", category="Tile", project_type="kitchen",
            placements=[ProductProjectType(project_type="kitchen")],
        )
        db.add_all([project, match, product])
        db.flush()
        if changed == "account_consent":
            homeowner.marketing_opt_in = True
        elif changed == "licence":
            contractor.licence_expires_on = date(2030, 1, 1)
        elif changed == "lead_fee":
            match.lead_fee = 0
        elif changed == "refund":
            db.add(CreditEntry(user_id=contractor.id, kind="refund", amount=10, balance_after=10, project_id=project.id))
        else:
            product.placements.append(ProductProjectType(project_type="bathroom"))
        db.commit()

    config = Config(str(database.BASE_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False
    with pytest.raises(RuntimeError, match=message):
        with database.migration_connection(engine) as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0002")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0003"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
    engine.dispose()


def test_session_endpoint_is_quiet_when_signed_out(client):
    anonymous = client.get("/api/auth/session")
    assert anonymous.status_code == 200
    assert anonymous.json() == {"user": None}

    login = client.post("/api/auth/login", json={"email": "sam@homelynk.example", "password": "homelynk-demo"})
    assert login.status_code == 200
    signed_in = client.get("/api/auth/session")
    assert signed_in.status_code == 200
    assert signed_in.json()["user"]["email"] == "sam@homelynk.example"

    client.post("/api/auth/logout", headers={"X-CSRF-Token": login.json()["csrf_token"]})
    assert client.get("/api/auth/session").json() == {"user": None}


def test_sms_turns_off_when_phone_is_cleared(client, sam):
    headers = sam
    original = client.get("/api/auth/me", headers=headers).json()["phone"]
    on = client.patch("/api/auth/me", json={"notify_sms": True}, headers=headers)
    assert on.status_code == 200 and on.json()["notify_sms"] is True
    cleared = client.patch("/api/auth/me", json={"phone": ""}, headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["phone"] is None and cleared.json()["notify_sms"] is False
    refused = client.patch("/api/auth/me", json={"notify_sms": True, "phone": ""}, headers=headers)
    assert refused.status_code == 422
    client.patch("/api/auth/me", json={"phone": original, "notify_sms": False}, headers=headers)


def test_receipt_is_emailed_even_with_email_turned_off(client):
    signup = client.post(
        "/api/auth/token",
        json={"email": "jordan@homelynk.example", "password": "homelynk-demo"},
    )
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    client.patch("/api/auth/me", json={"notify_email": False}, headers=headers)
    try:
        start = client.post("/api/billing/topup", json={"amount": 50}, headers=headers).json()
        paid = client.post(f"/api/billing/demo/{start['payment_id']}/complete", headers=headers)
        assert paid.status_code == 200
        admin = auth_headers(client, "admin")
        outbox = client.get("/api/admin/notifications?status=all", headers=admin).json()
        receipts = [n for n in outbox if n["event"] == "billing.paid" and n["to_address"] == "jordan@homelynk.example"]
        assert receipts, "the receipt should be queued even with email turned off"
    finally:
        client.patch("/api/auth/me", json={"notify_email": True}, headers=headers)
