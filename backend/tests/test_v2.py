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
from models import Notification, Payment, User
from ratelimit import limiter
from settings import settings
from storage import LocalStorage, S3Storage, set_storage
from stripe_client import encode_form, sign_payload, verify_webhook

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


def test_cross_site_writes_are_blocked(client):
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


def test_lead_form_rate_limit(client, rate_limits):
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
    assert message["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "/api/notifications/unsubscribe?token=" in message["List-Unsubscribe"]
    assert "123 Example St, Barrie ON" in message.get_content()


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


def test_lead_sends_receipt_and_team_alert(client):
    client.post(
        "/api/leads",
        json={"kind": "supplier_inquiry", "name": "Robin Shaw", "email": "robin@homelynk.example", "consent": True},
    )
    assert _notifications(event="lead.supplier_inquiry.ack", to="robin@homelynk.example")
    team = _notifications(event="lead.supplier_inquiry.team", to="team@homelynk.example")[-1]
    assert "Robin Shaw" in team.subject


# -------------------------------------------------------------------- billing (demo)


def test_bids_need_credit(client):
    sub, _, _ = _signup(client, "contractor", trade="electrical")
    board = client.get("/api/projects", params={"scope": "board"}, headers=sub).json()
    package = next(p for p in board if p["bid_fee"])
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


def test_stripe_subscription_lifecycle(client, stripe_mode):
    calls, sessions = stripe_mode
    sub, user, _ = _signup(client, "contractor", trade="roofing")
    checkout = client.post("/api/billing/subscribe", json={"interval": "month"}, headers=sub).json()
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


def test_webhook_signature_rules():
    payload = b'{"type":"ping"}'
    header = sign_payload(payload, "whsec_x", timestamp=1_700_000_000)
    assert verify_webhook(payload, header + ",v0=ignored,payload=abc", "whsec_x", now=1_700_000_100) == {"type": "ping"}
    with pytest.raises(Exception):
        verify_webhook(payload, header, "whsec_x", now=1_700_000_000 + 301)  # too old
    with pytest.raises(Exception):
        verify_webhook(b'{"type":"pong"}', header, "whsec_x", now=1_700_000_000)  # body changed


def test_form_encoding_matches_stripe_brackets():
    pairs = encode_form({"line_items": [{"price_data": {"currency": "cad"}, "quantity": 1}], "flag": True, "skip": None})
    assert pairs == [("line_items[0][price_data][currency]", "cad"), ("line_items[0][quantity]", "1"), ("flag", "true")]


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


def test_admin_leads_csv_escapes_formulas(client, admin):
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
    from sqlalchemy import create_engine, inspect, text

    import database

    engine = create_engine(f"sqlite:///{tmp_path / 'v1.db'}")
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

    database.migrate(engine)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0002"
        assert connection.execute(text("SELECT is_active, notify_email FROM users")).one() == (1, 1)
        assert "credit_entries" in inspect(connection).get_table_names()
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
