"""Launch checks engine (ops/checks.py) and `python manage.py check`.

No network: SMTP is a fake class, Twilio and Stripe answer through httpx.MockTransport,
S3 is moto, and the public-URL fetch is monkeypatched.
"""

import copy
import inspect
import re
import smtplib
from urllib.parse import parse_qs

import boto3
import httpx
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws
from sqlalchemy import func, select

import billing
import manage
import notifications
from database import SessionLocal
from models import Notification
from ops import checks
from settings import settings

OWNER = "owner@homelynk.example"
WEBHOOK_URL = "http://testserver/api/billing/stripe/webhook"


def _check_rows() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(Notification).where(Notification.event.like("check.%")))


@pytest.fixture
def db_ready(client):
    """Email and SMS checks write to the outbox, so the app (and its tables) must be up."""
    return client


# --------------------------------------------------------------------------- contract


def test_contract_shape():
    assert [c["name"] for c in checks.CHECKS] == ["email", "sms", "stripe", "s3"]
    for check in checks.CHECKS:
        assert set(check) == {"name", "label", "description", "needs_target"}
    assert [c["needs_target"] for c in checks.CHECKS] == [True, True, False, False]
    with pytest.raises(KeyError):
        checks.run_check("fax")
    with pytest.raises(KeyError):
        checks.configured("fax")


def test_configured_reports_backend_and_readiness(monkeypatch):
    assert [checks.configured(n) for n in checks.NAMES] == [
        (False, "console"),
        (False, "console"),
        (False, "demo"),
        (False, "local"),
    ]
    monkeypatch.setattr(settings, "email_backend", "smtp")
    assert checks.configured("email") == (False, "smtp")  # no host yet
    monkeypatch.setattr(settings, "smtp_host", "smtp.mailer.example")
    assert checks.configured("email") == (True, "smtp")

    monkeypatch.setattr(settings, "sms_backend", "twilio")
    monkeypatch.setattr(settings, "twilio_account_sid", "AC123")
    monkeypatch.setattr(settings, "twilio_auth_token", "fake-twilio-token")
    assert checks.configured("sms") == (False, "twilio")  # no from number
    monkeypatch.setattr(settings, "twilio_from", "+17055550199")
    assert checks.configured("sms") == (True, "twilio")

    monkeypatch.setattr(settings, "payments_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_fake")
    assert checks.configured("stripe") == (False, "stripe")  # no webhook secret
    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_fake")
    assert checks.configured("stripe") == (True, "stripe")

    monkeypatch.setattr(settings, "storage_backend", "s3")
    monkeypatch.setattr(settings, "s3_bucket", "homelynk-checks")
    assert checks.configured("s3") == (False, "s3")
    monkeypatch.setattr(settings, "s3_public_base_url", "https://cdn.homelynk.example")
    assert checks.configured("s3") == (True, "s3")


def test_a_crashing_check_fails_instead_of_raising(monkeypatch):
    monkeypatch.setattr(settings, "storage_backend", "s3")
    monkeypatch.setattr(settings, "s3_bucket", "homelynk-checks")
    monkeypatch.setattr(settings, "s3_public_base_url", "https://cdn.homelynk.example")

    def broken():
        raise RuntimeError("boto3 exploded")

    monkeypatch.setattr(checks, "s3_storage", broken)
    result = checks.run_check("s3")
    assert result["status"] == "fail" and "RuntimeError: boto3 exploded" in result["detail"]
    assert result["name"] == "s3" and "seconds" in result["data"]


# ------------------------------------------------------------------------- redaction


def test_redact_replaces_every_configured_secret(monkeypatch):
    monkeypatch.setattr(settings, "smtp_password", "smtp-secret-aaa")
    monkeypatch.setattr(settings, "twilio_auth_token", "twilio-secret-bbb")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_live_secret_ccc")
    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_secret_ddd")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret-eee")
    value = {
        "a": "login smtp-secret-aaa failed, token twilio-secret-bbb",
        "b": ["sk_live_secret_ccc", {"c": "whsec_secret_ddd", "d": ("aws-secret-eee",)}],
        "e": 5,
        "f": None,
        "g": True,
        "h": f"{settings.secret_key}!",
    }
    assert checks._redact(value) == {
        "a": "login [redacted] failed, token [redacted]",
        "b": ["[redacted]", {"c": "[redacted]", "d": ["[redacted]"]}],
        "e": 5,
        "f": None,
        "g": True,
        "h": "[redacted]!",
    }
    monkeypatch.setattr(settings, "smtp_password", "abc")  # too short to be a real secret; left alone
    assert checks._redact("abc") == "abc"


# ----------------------------------------------------------------------------- email


@pytest.fixture
def smtp(monkeypatch):
    log = {"connect": [], "messages": [], "fail": None}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            log["connect"].append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self, context=None):
            pass

        def login(self, user, password):
            if log["fail"]:
                raise log["fail"]

        def send_message(self, message):
            log["messages"].append(message)

    monkeypatch.setattr(notifications.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.mailer.example")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_security", "starttls")
    monkeypatch.setattr(settings, "smtp_user", "mailer")
    monkeypatch.setattr(settings, "smtp_password", "fake-smtp-password-123")
    return log


def test_console_email_and_sms_are_skipped(db_ready):
    before = _check_rows()
    email = checks.run_check("email", to=OWNER)
    sms = checks.run_check("sms", to="705-555-0123")
    assert email["status"] == "skipped" and email["detail"] == (
        "Email is set to console, so messages go to the server log. Set HOMELYNK_EMAIL_BACKEND=smtp to send real email."
    )
    assert sms["status"] == "skipped" and "HOMELYNK_SMS_BACKEND=twilio" in sms["detail"]
    assert email["data"] == {"backend": "console"} and sms["data"] == {"backend": "console"}
    assert _check_rows() == before  # nothing queued


def test_email_check_sends_one_real_message_through_the_outbox(db_ready, smtp):
    result = checks.run_check("email", to=f"  {OWNER} ")
    assert result["status"] == "pass", result
    assert result["detail"].startswith(f"smtp.mailer.example accepted the test email to {OWNER}.")

    message = smtp["messages"][-1]
    assert smtp["connect"][-1] == ("smtp.mailer.example", 587)
    assert message["To"] == OWNER and message["Subject"] == "HomeLink test email"
    assert message["List-Unsubscribe"] is None  # a launch check is not a mailing
    content = message.get_content()
    assert "launch checks" in content and "Turn off these emails" not in content

    data = result["data"]
    assert data["backend"] == "smtp" and data["host"] == "smtp.mailer.example" and data["port"] == 587
    assert data["security"] == "starttls" and data["from"] == settings.email_from and data["to"] == OWNER
    assert isinstance(data["seconds"], float)
    with SessionLocal() as db:
        row = db.get(Notification, data["notification_id"])
        assert (row.channel, row.event, row.status, row.to_address) == ("email", "check.email", "sent", OWNER)


def test_email_failure_shows_the_error_but_never_the_password(db_ready, smtp):
    smtp["fail"] = smtplib.SMTPAuthenticationError(535, b"5.7.8 Rejected password fake-smtp-password-123")
    result = checks.run_check("email", to=OWNER)
    assert result["status"] == "fail"
    assert "SMTPAuthenticationError" in result["detail"] and "5.7.8 Rejected password [redacted]" in result["detail"]
    assert "Check HOMELYNK_SMTP_USER and HOMELYNK_SMTP_PASSWORD." in result["detail"]
    assert "fake-smtp-password-123" not in repr(result)
    with SessionLocal() as db:
        assert db.get(Notification, result["data"]["notification_id"]).status == "failed"  # kept for a retry


def test_email_needs_a_host_and_a_valid_address(db_ready, smtp, monkeypatch):
    before = _check_rows()
    assert checks.run_check("email")["detail"] == "Give an email address to send the test email to."
    assert checks.run_check("email", to="not-an-address")["detail"] == "That isn't a valid email address."
    monkeypatch.setattr(settings, "smtp_host", "")
    result = checks.run_check("email", to=OWNER)
    assert result["status"] == "fail" and "HOMELYNK_SMTP_HOST is empty" in result["detail"]
    assert _check_rows() == before and not smtp["messages"]


# ------------------------------------------------------------------------------- sms


@pytest.fixture
def twilio(monkeypatch):
    requests: list[httpx.Request] = []
    reply = {"status": 201, "json": {"sid": "SM123", "status": "queued"}}

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(reply["status"], json=reply["json"])

    monkeypatch.setattr(settings, "sms_backend", "twilio")
    monkeypatch.setattr(settings, "twilio_account_sid", "AC123")
    monkeypatch.setattr(settings, "twilio_auth_token", "fake-twilio-token-456")
    monkeypatch.setattr(settings, "twilio_from", "+17055550199")
    monkeypatch.setattr(notifications, "_sms_transport", httpx.MockTransport(handler))
    return requests, reply


def test_sms_check_sends_one_real_text(db_ready, twilio):
    requests, _ = twilio
    result = checks.run_check("sms", to="(705) 555-0123")
    assert result["status"] == "pass", result
    assert result["detail"].startswith("Twilio accepted the test text to +17055550123.")
    assert requests[-1].url.path == "/2010-04-01/Accounts/AC123/Messages.json"
    form = parse_qs(requests[-1].content.decode())
    assert form == {"To": ["+17055550123"], "From": ["+17055550199"], "Body": ["HomeLink: test text from the launch checks."]}
    data = result["data"]
    assert data["backend"] == "twilio" and data["from"] == "+17055550199" and data["to"] == "+17055550123"
    with SessionLocal() as db:
        row = db.get(Notification, data["notification_id"])
        assert (row.channel, row.event, row.status) == ("sms", "check.sms", "sent")


def test_sms_failure_is_reported(db_ready, twilio):
    requests, reply = twilio
    reply.update(status=400, json={"code": 21211, "message": "The 'To' number +17055550123 is not a valid phone number."})
    result = checks.run_check("sms", to="705-555-0123")
    assert result["status"] == "fail"
    assert "Twilio error 400: The 'To' number +17055550123 is not a valid phone number." in result["detail"]

    reply.update(status=401, json={"code": 20003, "message": "Authenticate fake-twilio-token-456"})
    result = checks.run_check("sms", to="705-555-0123")
    assert result["status"] == "fail" and "Check HOMELYNK_TWILIO_ACCOUNT_SID and HOMELYNK_TWILIO_AUTH_TOKEN." in result["detail"]
    assert "fake-twilio-token-456" not in repr(result)


def test_sms_rejects_numbers_it_cannot_text(db_ready, twilio, monkeypatch):
    requests, _ = twilio
    for bad in ("12345", "call me"):
        result = checks.run_check("sms", to=bad)
        assert result == {
            "name": "sms",
            "status": "fail",
            "detail": "That isn't a mobile number HomeLink can text.",
            "data": {"backend": "twilio", "from": "+17055550199", "seconds": result["data"]["seconds"]},
        }
    assert checks.run_check("sms")["detail"] == "Give a mobile number to send the test text to."
    monkeypatch.setattr(settings, "twilio_from", "")
    assert checks.run_check("sms", to="705-555-0123")["detail"] == "Twilio needs HOMELYNK_TWILIO_FROM."
    assert not requests


# ---------------------------------------------------------------------------- stripe

GOOD_STRIPE = {
    "account": {"id": "acct_123", "charges_enabled": True, "settings": {"dashboard": {"display_name": "HomeLink"}}},
    "prices": {
        "price_month": {
            "id": "price_month",
            "active": True,
            "currency": "cad",
            "unit_amount": 7900,
            "recurring": {"interval": "month", "interval_count": 1},
        },
        "price_year": {
            "id": "price_year",
            "active": True,
            "currency": "cad",
            "unit_amount": 79000,
            "recurring": {"interval": "year", "interval_count": 1},
        },
    },
    "endpoints": [{"id": "we_1", "url": WEBHOOK_URL, "status": "enabled", "enabled_events": list(checks.STRIPE_EVENTS)}],
    "tax_rates": {"txr_hst": {"id": "txr_hst", "active": True, "percentage": 13.0}},
}


@pytest.fixture
def stripe_api(monkeypatch):
    state = copy.deepcopy(GOOD_STRIPE)
    calls: list[httpx.Request] = []

    def not_found(kind: str, ident: str) -> httpx.Response:
        return httpx.Response(404, json={"error": {"message": f"No such {kind}: '{ident}'"}})

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if request.method != "GET":
            return httpx.Response(405, json={"error": {"message": "the check must only read"}})
        if path == "/v1/account":
            if state.get("reject_key"):
                key = request.headers["authorization"].removeprefix("Bearer ")
                return httpx.Response(401, json={"error": {"message": f"Invalid API Key provided: {key}"}})
            return httpx.Response(200, json=state["account"])
        if path.startswith("/v1/prices/"):
            ident = path.rsplit("/", 1)[1]
            return httpx.Response(200, json=state["prices"][ident]) if ident in state["prices"] else not_found("price", ident)
        if path == "/v1/webhook_endpoints":
            return httpx.Response(200, json={"object": "list", "data": state["endpoints"], "has_more": False})
        if path.startswith("/v1/tax_rates/"):
            ident = path.rsplit("/", 1)[1]
            return httpx.Response(200, json=state["tax_rates"][ident]) if ident in state["tax_rates"] else not_found("tax_rate", ident)
        return httpx.Response(404, json={"error": {"message": "no such route in the mock"}})

    monkeypatch.setattr(settings, "payments_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_fake_key_789")
    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_fake_secret_000")
    monkeypatch.setattr(settings, "stripe_price_pro_monthly", "price_month")
    monkeypatch.setattr(settings, "stripe_price_pro_yearly", "price_year")
    monkeypatch.setattr(settings, "stripe_tax_rate_id", "txr_hst")
    monkeypatch.setattr(checks, "_stripe_transport", httpx.MockTransport(handler))
    return state, calls


def test_stripe_good_test_mode_setup_passes(stripe_api):
    _, calls = stripe_api
    result = checks.run_check("stripe")
    assert result["status"] == "pass", result
    assert result["detail"] == (
        "Test mode. Prices, webhook and key look right. Next, as a contractor, buy a $50 top-up and Pro Bidder "
        "monthly with Stripe's test card 4242 4242 4242 4242."
    )
    data = result["data"]
    assert data["mode"] == "test" and data["account"] == "acct_123" and data["account_name"] == "HomeLink"
    assert data["charges_enabled"] is True and data["webhook_endpoint"] == "we_1" and data["webhook_url"] == WEBHOOK_URL
    assert (data["price_monthly"], data["price_yearly"], data["tax_rate"], data["tax_percentage"]) == (
        "price_month",
        "price_year",
        "txr_hst",
        13.0,
    )
    assert {c.method for c in calls} == {"GET"}  # read-only: nothing created, nothing charged
    assert calls[0].headers["authorization"] == "Bearer sk_test_fake_key_789"
    webhook_list = next(c for c in calls if c.url.path == "/v1/webhook_endpoints")
    assert webhook_list.url.params["limit"] == "100"
    assert "sk_test_fake_key_789" not in repr(result) and "whsec_fake_secret_000" not in repr(result)


def test_stripe_webhook_missing_an_event_fails(stripe_api):
    state, _ = stripe_api
    state["endpoints"][0]["enabled_events"].remove("checkout.session.expired")
    result = checks.run_check("stripe")
    assert result["status"] == "fail"
    assert result["detail"] == "Test mode. The webhook endpoint we_1 doesn't send checkout.session.expired."

    state["endpoints"][0]["enabled_events"] = ["*"]  # "all events" covers them
    assert checks.run_check("stripe")["status"] == "pass"


def test_stripe_live_key_is_reported_as_live(stripe_api, monkeypatch):
    state, _ = stripe_api
    monkeypatch.setattr(settings, "stripe_secret_key", "rk_live_fake_key_789")
    result = checks.run_check("stripe")
    assert result["status"] == "pass" and result["data"]["mode"] == "live"
    assert result["detail"] == "Live mode. Prices, webhook and key look right."  # no test-card step in live mode

    state["account"]["charges_enabled"] = False
    result = checks.run_check("stripe")
    assert result["status"] == "fail" and "hasn't turned on live charges" in result["detail"]


def test_stripe_demo_is_skipped(monkeypatch):
    result = checks.run_check("stripe")
    assert result["status"] == "skipped" and result["data"] == {"backend": "demo"}
    assert result["detail"].startswith("Payments are in demo mode")


def test_stripe_lists_every_problem(stripe_api, monkeypatch):
    state, _ = stripe_api
    state["prices"]["price_month"].update(currency="usd", unit_amount=8900)
    state["prices"]["price_month"]["recurring"] = {"interval": "month", "interval_count": 3}
    state["endpoints"][0]["status"] = "disabled"
    state["tax_rates"]["txr_hst"]["active"] = False
    monkeypatch.setattr(settings, "stripe_price_pro_yearly", "")
    monkeypatch.setattr(settings, "stripe_webhook_secret", "not-a-signing-secret")
    result = checks.run_check("stripe")
    assert result["status"] == "fail"
    detail = result["detail"]
    assert detail.startswith("Test mode. 5 things to fix: ")
    assert "the Pro Bidder monthly price price_month is in USD, not CAD, is $89, not $79 and bills every 3 months, not every month" in detail
    assert "HOMELYNK_STRIPE_PRICE_PRO_YEARLY is empty, so contractors can't buy Pro Bidder yearly" in detail
    assert "the webhook endpoint we_1 is disabled" in detail
    assert "HOMELYNK_STRIPE_WEBHOOK_SECRET should start with whsec_" in detail
    assert "the tax rate txr_hst isn't active" in detail
    assert "not-a-signing-secret" not in repr(result)


def test_stripe_unknown_price_and_unreachable_webhook_url(stripe_api, monkeypatch):
    monkeypatch.setattr(settings, "stripe_price_pro_monthly", "price_gone")
    monkeypatch.setattr(settings, "public_url", "http://localhost:5173")
    detail = checks.run_check("stripe")["detail"]
    assert "the Pro Bidder monthly price price_gone couldn't be read (No such price: 'price_gone')" in detail
    assert "no Stripe webhook endpoint sends events to http://localhost:5173/api/billing/stripe/webhook" in detail
    assert "Stripe can't reach this computer" in detail


def test_stripe_rejected_key_stops_early_and_is_redacted(stripe_api):
    state, calls = stripe_api
    state["reject_key"] = True
    result = checks.run_check("stripe")
    assert result["status"] == "fail" and len(calls) == 1
    assert result["detail"] == "Test mode. Stripe didn't accept the secret key: Invalid API Key provided: [redacted]"


def test_stripe_key_prefix_is_checked_before_calling_stripe(stripe_api, monkeypatch):
    _, calls = stripe_api
    monkeypatch.setattr(settings, "stripe_secret_key", "pk_test_publishable")
    assert "holds a publishable key" in checks.run_check("stripe")["detail"]
    monkeypatch.setattr(settings, "stripe_secret_key", "whatever_key")
    assert "should start with sk_test_ or sk_live_" in checks.run_check("stripe")["detail"]
    monkeypatch.setattr(settings, "stripe_secret_key", "")
    assert checks.run_check("stripe")["detail"] == "HOMELYNK_STRIPE_SECRET_KEY is empty."
    assert not calls


def test_webhook_events_match_what_billing_handles():
    source = inspect.getsource(billing.handle_stripe_event)
    handled = set(re.findall(r'"((?:checkout\.session|customer\.subscription)\.[a-z_]+)"', source))
    assert handled == set(checks.STRIPE_EVENTS)


# -------------------------------------------------------------------------------- s3

BUCKET = "homelynk-checks"
CDN = "https://cdn.homelynk.example"


@pytest.fixture
def s3_bucket(monkeypatch):
    with mock_aws():
        client = boto3.client("s3", region_name="ca-central-1")
        client.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
        monkeypatch.setattr(settings, "storage_backend", "s3")
        monkeypatch.setattr(settings, "s3_bucket", BUCKET)
        monkeypatch.setattr(settings, "s3_region", "ca-central-1")
        monkeypatch.setattr(settings, "s3_endpoint_url", "")
        monkeypatch.setattr(settings, "s3_prefix", "uploads/")
        monkeypatch.setattr(settings, "s3_public_base_url", CDN)
        yield client


def _serve(client, status=200, content=None):
    """A stand-in for the public CDN: answers from the (moto) bucket."""

    def fetch(url: str) -> httpx.Response:
        assert url.startswith(f"{CDN}/uploads/launch-checks/")
        if status != 200:
            return httpx.Response(status, content=b"<Error><Code>AccessDenied</Code></Error>")
        key = url.removeprefix(f"{CDN}/")
        body = content if content is not None else client.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        return httpx.Response(200, content=body)

    return fetch


def _objects(client) -> list[str]:
    return [o["Key"] for o in client.list_objects_v2(Bucket=BUCKET).get("Contents", [])]


def test_s3_uploads_reads_back_and_deletes(s3_bucket, monkeypatch):
    monkeypatch.setattr(checks, "fetch_public", _serve(s3_bucket))
    result = checks.run_check("s3")
    assert result["status"] == "pass", result
    assert result["detail"] == f"Uploaded a test file to {BUCKET}, read it back from {CDN} and deleted it."
    data = result["data"]
    assert re.fullmatch(r"uploads/launch-checks/[0-9a-f]{32}\.txt", data["key"])
    assert data["public_url"] == f"{CDN}/{data['key']}" and data["http_status"] == 200
    assert (data["bucket"], data["region"], data["deleted"]) == (BUCKET, "ca-central-1", True)
    assert "endpoint" not in data
    assert _objects(s3_bucket) == []


def test_s3_forbidden_fetch_fails_but_still_deletes(s3_bucket, monkeypatch):
    monkeypatch.setattr(checks, "fetch_public", _serve(s3_bucket, status=403))
    result = checks.run_check("s3")
    assert result["status"] == "fail"
    assert "its public address answered 403, so visitors can't see uploaded photos" in result["detail"]
    assert "Allow public reads of the upload prefix" in result["detail"]
    assert result["data"]["deleted"] is True and _objects(s3_bucket) == []


def test_s3_wrong_content_or_unreachable_cdn_fails(s3_bucket, monkeypatch):
    monkeypatch.setattr(checks, "fetch_public", _serve(s3_bucket, content=b"something else"))
    assert "returned different content" in checks.run_check("s3")["detail"]

    def offline(url):
        raise httpx.ConnectError("Name or service not known")

    monkeypatch.setattr(checks, "fetch_public", offline)
    result = checks.run_check("s3")
    assert result["status"] == "fail" and "ConnectError: Name or service not known" in result["detail"]
    assert _objects(s3_bucket) == []


def test_s3_upload_error_and_cleanup_error(s3_bucket, monkeypatch):
    monkeypatch.setattr(settings, "s3_bucket", "no-such-bucket")
    result = checks.run_check("s3")
    assert result["status"] == "fail" and result["detail"].startswith("Couldn't upload a test file to no-such-bucket: NoSuchBucket")

    monkeypatch.setattr(settings, "s3_bucket", BUCKET)
    monkeypatch.setattr(checks, "fetch_public", _serve(s3_bucket))
    build = checks.s3_storage

    def upload_only_key():
        storage = build()

        def denied(**kwargs):
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "Access Denied"}}, "DeleteObject")

        storage.client.delete_object = denied
        return storage

    monkeypatch.setattr(checks, "s3_storage", upload_only_key)
    result = checks.run_check("s3")
    assert result["status"] == "pass"  # the app never deletes, so an upload-only key is fine
    assert "Couldn't delete it afterwards (AccessDenied: Access Denied)" in result["detail"]
    assert result["data"]["deleted"] is False


def test_s3_local_and_missing_settings(monkeypatch):
    result = checks.run_check("s3")
    assert result["status"] == "skipped" and result["data"] == {"backend": "local"}
    monkeypatch.setattr(settings, "storage_backend", "s3")
    monkeypatch.setattr(settings, "s3_bucket", "")
    monkeypatch.setattr(settings, "s3_public_base_url", "")
    assert checks.run_check("s3")["detail"] == "S3 storage needs HOMELYNK_S3_BUCKET and HOMELYNK_S3_PUBLIC_BASE_URL."


# ------------------------------------------------------------------------------- CLI


def test_cli_all_skips_everything_in_development(capsys):
    assert manage.main(["check", "all"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[:2] for line in lines] == [["SKIPPED", name] for name in checks.NAMES]
    assert lines[0] == (
        "SKIPPED  email   Email is set to console, so messages go to the server log. "
        "Set HOMELYNK_EMAIL_BACKEND=smtp to send real email."
    )


def test_cli_exit_code_follows_failures(stripe_api, capsys):
    state, _ = stripe_api
    assert manage.main(["check", "stripe"]) == 0
    assert capsys.readouterr().out.startswith("PASS     stripe  Test mode. Prices, webhook and key look right.")

    state["endpoints"].clear()
    assert manage.main(["check", "stripe", "-v"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("FAIL     stripe  Test mode. No Stripe webhook endpoint sends events to")
    assert f"webhook_url: {WEBHOOK_URL}" in out and "account: acct_123" in out


def test_cli_sends_to_the_given_targets(db_ready, smtp, twilio, capsys):
    requests, _ = twilio
    assert manage.main(["check", "all", "--email-to", OWNER, "--sms-to", "705-555-0123"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[:2] for line in lines] == [["PASS", "email"], ["PASS", "sms"], ["SKIPPED", "stripe"], ["SKIPPED", "s3"]]
    assert smtp["messages"][-1]["To"] == OWNER
    assert parse_qs(requests[-1].content.decode())["To"] == ["+17055550123"]

    assert manage.main(["check", "email"]) == 1  # SMTP is on, but no address given
    assert capsys.readouterr().out.startswith("FAIL     email   Give an email address")
    assert manage.main(["check", "sms", "--to", "705-555-0123"]) == 0


def test_cli_rejects_bad_arguments(capsys):
    assert manage.main(["check", "all", "--to", OWNER]) == 2
    assert "--email-to and --sms-to" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        manage.main(["check", "fax"])
    assert exc.value.code == 2
