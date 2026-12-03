"""Launch checks: one real email, one real text, a Stripe setup check and one S3 upload.

Run them before launch, and again after changing a key:

    python manage.py check all --email-to you@example.com --sms-to 705-555-0123
    python manage.py check stripe -v

The admin console runs the same checks (Admin, Launch checks) through
``POST /api/admin/checks/{name}``.

Contract (routers/admin.py and the frontend rely on it):

    CHECKS            [{name, label, description, needs_target}] in display order
    run_check(name, *, to=None) -> {name, status, detail, data}
                      status is "pass", "fail" or "skipped"; detail is one or two
                      plain-English sentences; data holds non-secret facts. Never
                      raises, except KeyError for an unknown name.
    configured(name) -> (bool, str): whether the live service is set up, and the
                      backend's short name ("smtp" / "console", "twilio" / "console",
                      "stripe" / "demo", "s3" / "local").

Email and SMS send a real message through the outbox, so it shows in Admin, Outbox.
Stripe makes read-only API calls: nothing is created or charged. S3 uploads a tiny
file, fetches it from the public address and deletes it. No configured secret ever
appears in a result (see _redact).
"""

from __future__ import annotations

import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import httpx

    from storage import S3Storage
    from stripe_client import StripeClient

TIMEOUT = 15  # seconds, for every call this module makes itself
FETCH_TIMEOUT = 10
REDACTED = "[redacted]"
TEST_CARD = "4242 4242 4242 4242"  # Stripe's test Visa: any future expiry, any CVC, test keys only

CHECKS: list[dict] = [
    {
        "name": "email",
        "label": "Email (SMTP)",
        "description": "Sends one real email through your mail server and confirms the server accepted it.",
        "needs_target": True,
    },
    {
        "name": "sms",
        "label": "Texts (Twilio)",
        "description": "Sends one real text message through Twilio and confirms Twilio accepted it.",
        "needs_target": True,
    },
    {
        "name": "stripe",
        "label": "Payments (Stripe)",
        "description": "Checks the secret key, the Pro Bidder prices, the webhook and the tax rate. Nothing is charged.",
        "needs_target": False,
    },
    {
        "name": "s3",
        "label": "Uploads (S3)",
        "description": "Uploads a tiny file, reads it back from the public address, then deletes it.",
        "needs_target": False,
    },
]
NAMES = tuple(check["name"] for check in CHECKS)

EMAIL_SUBJECT = "HomeLink test email"
SMS_BODY = "HomeLink: test text from the launch checks."
WEBHOOK_PATH = "/api/billing/stripe/webhook"
# Every event billing.handle_stripe_event acts on; the webhook endpoint must send all of them.
STRIPE_EVENTS = (
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
    "checkout.session.async_payment_failed",
    "checkout.session.expired",
    "customer.subscription.updated",
    "customer.subscription.deleted",
)

_stripe_transport: httpx.BaseTransport | None = None  # tests swap in a mock transport


def _settings():
    from settings import settings  # imported late so `manage.py --help` stays fast

    return settings


# ------------------------------------------------------------------------ helpers


def _result(name: str, status: str, detail: str, **data: Any) -> dict:
    return {"name": name, "status": status, "detail": detail, "data": {k: v for k, v in data.items() if v is not None}}


def _describe(exc: BaseException) -> str:
    text = str(exc).strip()
    return (f"{type(exc).__name__}: {text}" if text else type(exc).__name__)[:300]


def _join(items: list[str]) -> str:
    """'a', 'a and b', 'a, b and c'."""
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    text = text[0].upper() + text[1:]
    return text if text.endswith((".", "!", "?")) else f"{text}."


def _secret_values() -> list[str]:
    settings = _settings()
    values = {
        settings.smtp_password,
        settings.twilio_auth_token,
        settings.stripe_secret_key,
        settings.stripe_webhook_secret,
        settings.secret_key,
        os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
        os.environ.get("AWS_SESSION_TOKEN", ""),
    }
    # Longest first, so a secret that contains another is replaced whole. Very short
    # values are skipped: they would mangle ordinary words and protect nothing.
    return sorted((v for v in values if v and len(v) >= 6), key=len, reverse=True)


def _redact(value: Any, secrets: list[str] | None = None) -> Any:
    """Replace every configured secret value with [redacted], in strings, lists and dict values."""
    if secrets is None:
        secrets = _secret_values()
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, REDACTED)
        return value
    if isinstance(value, dict):
        return {key: _redact(item, secrets) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact(item, secrets) for item in value]
    return value


# ------------------------------------------------------------------------ contract


def configured(name: str) -> tuple[bool, str]:
    """Whether the live service behind a check is set up, and the backend's short name."""
    settings = _settings()
    if name == "email":
        if settings.email_backend != "smtp":
            return False, "console"
        return bool(settings.smtp_host), "smtp"
    if name == "sms":
        if settings.sms_backend != "twilio":
            return False, "console"
        return bool(settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from), "twilio"
    if name == "stripe":
        if settings.payments_provider != "stripe":
            return False, "demo"
        return bool(settings.stripe_secret_key and settings.stripe_webhook_secret), "stripe"
    if name == "s3":
        if settings.storage_backend != "s3":
            return False, "local"
        return bool(settings.s3_bucket and settings.s3_public_base_url), "s3"
    raise KeyError(name)


def run_check(name: str, *, to: str | None = None) -> dict:
    """Run one check against the live service. Never raises, except KeyError for an unknown name."""
    check = _RUNNERS[name]
    target = to.strip() if isinstance(to, str) and to.strip() else None
    started = time.monotonic()
    try:
        result = check(target)
    except Exception as exc:  # noqa: BLE001 - a check reports a problem, it never crashes its caller
        result = _result(name, "fail", f"The check stopped with an error: {_describe(exc)}")
    if result["status"] != "skipped":
        result["data"]["seconds"] = round(time.monotonic() - started, 2)
    secrets = _secret_values()
    result["detail"] = _redact(result["detail"], secrets)
    result["data"] = _redact(result["data"], secrets)
    return result


# --------------------------------------------------------------------------- email


def _valid_email(address: str) -> bool:
    from pydantic import EmailStr, TypeAdapter, ValidationError

    try:
        TypeAdapter(EmailStr).validate_python(address)
    except ValidationError:
        return False
    return True


def _email_hint(error: str) -> str:
    kind = error.split(":", 1)[0]
    if kind == "SMTPAuthenticationError":
        return " Check HOMELYNK_SMTP_USER and HOMELYNK_SMTP_PASSWORD."
    if kind == "SMTPSenderRefused":
        return " Check that HOMELYNK_EMAIL_FROM is an address your mail provider lets you send from."
    if "SSL" in kind or kind == "SMTPNotSupportedError":
        return " Check HOMELYNK_SMTP_SECURITY: starttls for port 587, ssl for port 465."
    if kind in {"gaierror", "ConnectionRefusedError", "TimeoutError", "timeout", "SMTPConnectError", "SMTPServerDisconnected", "OSError"}:
        return " Check HOMELYNK_SMTP_HOST and HOMELYNK_SMTP_PORT."
    return ""


def _check_email(to: str | None) -> dict:
    settings = _settings()
    if settings.email_backend != "smtp":
        return _result(
            "email",
            "skipped",
            "Email is set to console, so messages go to the server log. Set HOMELYNK_EMAIL_BACKEND=smtp to send real email.",
            backend="console",
        )
    facts = {
        "backend": "smtp",
        "host": settings.smtp_host or None,
        "port": settings.smtp_port,
        "security": settings.smtp_security,
        "from": settings.email_from,
    }
    if not settings.smtp_host:
        return _result("email", "fail", "HOMELYNK_SMTP_HOST is empty, so there's no mail server to send through.", **facts)
    if not to:
        return _result("email", "fail", "Give an email address to send the test email to.", **facts)
    if not _valid_email(to):
        return _result("email", "fail", "That isn't a valid email address.", **facts)

    from database import SessionLocal
    from notifications import queue_email, send_one

    sent_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    body = (
        "This is a test email from HomeLink's launch checks.\n\n"
        "If you can read it, HomeLink can send email: sign-up confirmations, password resets, "
        "receipts and job alerts will reach people.\n\n"
        f"Sent {sent_at} UTC."
    )
    with SessionLocal() as db:
        notification = queue_email(
            db,
            to=to,
            subject=EMAIL_SUBJECT,
            body=body,
            event="check.email",
            reason="You're getting this because a HomeLink admin ran the launch checks.",
        )
        db.commit()
        send_one(db, notification)  # sends now and records the result in the outbox
        status, error = notification.status, notification.error or "no error recorded"
        facts.update(to=to, notification_id=notification.id)
    if status == "sent":
        return _result(
            "email",
            "pass",
            f"{settings.smtp_host} accepted the test email to {to}. Check that inbox, and the spam folder, to confirm it arrived.",
            **facts,
        )
    return _result("email", "fail", f"The mail server didn't take the test email: {error.rstrip('.')}.{_email_hint(error)}", **facts)


# ----------------------------------------------------------------------------- sms


def _sms_hint(error: str) -> str:
    if "Twilio error 401" in error:
        return " Check HOMELYNK_TWILIO_ACCOUNT_SID and HOMELYNK_TWILIO_AUTH_TOKEN."
    if "unverified" in error.lower():
        return " Twilio trial accounts can only text numbers you've verified in the Twilio console."
    if any(phrase in error.lower() for phrase in ("'from'", "from phone number", "from +")):
        return " Check that HOMELYNK_TWILIO_FROM is a number on your Twilio account that can send texts."
    return ""


def _check_sms(to: str | None) -> dict:
    settings = _settings()
    if settings.sms_backend != "twilio":
        return _result(
            "sms",
            "skipped",
            "Texts are set to console, so messages go to the server log. Set HOMELYNK_SMS_BACKEND=twilio to send real texts.",
            backend="console",
        )
    facts = {"backend": "twilio", "from": settings.twilio_from or None}
    missing = [
        env
        for env, value in (
            ("HOMELYNK_TWILIO_ACCOUNT_SID", settings.twilio_account_sid),
            ("HOMELYNK_TWILIO_AUTH_TOKEN", settings.twilio_auth_token),
            ("HOMELYNK_TWILIO_FROM", settings.twilio_from),
        )
        if not value
    ]
    if missing:
        return _result("sms", "fail", f"Twilio needs {_join(missing)}.", **facts)
    if not to:
        return _result("sms", "fail", "Give a mobile number to send the test text to.", **facts)

    # _normalize_phone is private, but sharing it means the check accepts exactly the numbers the app texts.
    from notifications import _normalize_phone, send_one

    number = _normalize_phone(to)
    if number is None:
        return _result("sms", "fail", "That isn't a mobile number HomeLink can text.", **facts)

    from database import SessionLocal
    from models import Notification

    with SessionLocal() as db:
        # Written like notify_user writes texts, so it shows in Admin, Outbox.
        notification = Notification(
            user_id=None,
            channel="sms",
            to_address=number,
            event="check.sms",
            subject="",
            body=SMS_BODY,
            status="queued",
            attempts=0,
        )
        db.add(notification)
        db.commit()
        send_one(db, notification)
        status, error = notification.status, notification.error or "no error recorded"
        facts.update(to=number, notification_id=notification.id)
    if status == "sent":
        return _result("sms", "pass", f"Twilio accepted the test text to {number}. Check the phone to confirm it arrived.", **facts)
    return _result("sms", "fail", f"Twilio didn't take the test text: {error.rstrip('.')}.{_sms_hint(error)}", **facts)


# -------------------------------------------------------------------------- stripe


def stripe_client() -> StripeClient:
    """The Stripe client the check uses (tests swap _stripe_transport, or this function)."""
    import httpx

    from stripe_client import StripeClient

    client = StripeClient(_settings().stripe_secret_key, transport=_stripe_transport)
    client._client.timeout = httpx.Timeout(TIMEOUT)  # StripeClient waits up to 30 s; a check answers sooner
    return client


def _stripe_mode(key: str) -> str | None:
    if key.startswith(("sk_test_", "rk_test_")):
        return "test"
    if key.startswith(("sk_live_", "rk_live_")):
        return "live"
    return None


def _money(cents: int) -> str:
    return f"${cents / 100:,.2f}".replace(".00", "")


def _price_problems(price: dict, interval: str, dollars: int) -> list[str]:
    found = []
    if not price.get("active"):
        found.append("isn't active")
    currency = str(price.get("currency") or "").lower()
    if currency != "cad":
        found.append(f"is in {currency.upper() or 'an unknown currency'}, not CAD")
    amount = price.get("unit_amount")
    if amount != dollars * 100:
        found.append(f"is {_money(amount)}, not ${dollars}" if isinstance(amount, int) else f"has no fixed amount (it should be ${dollars})")
    recurring = price.get("recurring") or {}
    if not recurring:
        found.append(f"is a one-time price, not billed every {interval}")
    elif recurring.get("interval") != interval or (recurring.get("interval_count") or 1) != 1:
        count = recurring.get("interval_count") or 1
        every = recurring.get("interval") if count == 1 else f"{count} {recurring.get('interval')}s"
        found.append(f"bills every {every}, not every {interval}")
    return found


def _webhook_problems(endpoint: dict) -> list[str]:
    found = []
    if endpoint.get("status") != "enabled":
        found.append(f"is {endpoint.get('status') or 'not enabled'}")
    events = set(endpoint.get("enabled_events") or [])
    if "*" not in events:
        missing = [event for event in STRIPE_EVENTS if event not in events]
        if missing:
            found.append(f"doesn't send {_join(missing)}")
    return found


def _check_stripe(to: str | None) -> dict:
    import pricing
    from stripe_client import StripeError

    settings = _settings()
    if settings.payments_provider != "stripe":
        return _result(
            "stripe",
            "skipped",
            "Payments are in demo mode, so checkouts finish without charging anyone. "
            "Set HOMELYNK_PAYMENTS_PROVIDER=stripe and the Stripe keys to take real payments.",
            backend="demo",
        )
    key = settings.stripe_secret_key
    if not key:
        return _result("stripe", "fail", "HOMELYNK_STRIPE_SECRET_KEY is empty.")
    mode = _stripe_mode(key)
    if mode is None:
        if key.startswith("pk_"):
            return _result(
                "stripe",
                "fail",
                "HOMELYNK_STRIPE_SECRET_KEY holds a publishable key. Use the secret key, which starts with sk_test_ or sk_live_.",
            )
        return _result(
            "stripe",
            "fail",
            "HOMELYNK_STRIPE_SECRET_KEY should start with sk_test_ or sk_live_ (rk_test_ or rk_live_ for a restricted key).",
        )

    label = "Test mode" if mode == "test" else "Live mode"
    webhook_url = f"{settings.public_url}{WEBHOOK_PATH}"
    facts: dict[str, Any] = {"mode": mode}
    problems: list[str] = []
    client = stripe_client()

    try:
        account = client.get("/account")
    except StripeError as exc:
        # Nothing else can work without a key Stripe accepts, so stop here.
        return _result("stripe", "fail", f"{label}. Stripe didn't accept the secret key: {exc}", **facts)
    dashboard = (account.get("settings") or {}).get("dashboard") or {}
    facts.update(
        account=account.get("id"),
        account_name=dashboard.get("display_name") or (account.get("business_profile") or {}).get("name"),
        charges_enabled=bool(account.get("charges_enabled")),
    )
    if mode == "live" and not account.get("charges_enabled"):
        problems.append("Stripe hasn't turned on live charges for this account yet; finish activating it in the Stripe dashboard")

    for interval, plan, env, price_id, dollars in (
        ("month", "monthly", "HOMELYNK_STRIPE_PRICE_PRO_MONTHLY", settings.stripe_price_pro_monthly, pricing.PRO_MONTHLY),
        ("year", "yearly", "HOMELYNK_STRIPE_PRICE_PRO_YEARLY", settings.stripe_price_pro_yearly, pricing.PRO_YEARLY),
    ):
        if not price_id:
            problems.append(f"{env} is empty, so contractors can't buy Pro Bidder {plan}")
            continue
        facts[f"price_{plan}"] = price_id
        try:
            price = client.get(f"/prices/{price_id}")
        except StripeError as exc:
            problems.append(f"the Pro Bidder {plan} price {price_id} couldn't be read ({exc})")
            continue
        wrong = _price_problems(price, interval, dollars)
        if wrong:
            problems.append(f"the Pro Bidder {plan} price {price_id} {_join(wrong)}")

    facts["webhook_url"] = webhook_url
    try:
        endpoints = client.get("/webhook_endpoints", {"limit": 100}).get("data") or []
    except StripeError as exc:
        problems.append(f"the webhook endpoints couldn't be listed ({exc})")
    else:
        matches = [endpoint for endpoint in endpoints if endpoint.get("url") == webhook_url]
        if not matches:
            hint = ""
            if "localhost" in webhook_url or "127.0.0.1" in webhook_url:
                hint = " (Stripe can't reach this computer: set HOMELYNK_PUBLIC_URL to the site's public https address)"
            problems.append(f"no Stripe webhook endpoint sends events to {webhook_url}{hint}")
        else:
            best = min(matches, key=lambda endpoint: len(_webhook_problems(endpoint)))
            facts.update(webhook_endpoint=best.get("id"), webhook_status=best.get("status"))
            wrong = _webhook_problems(best)
            if wrong:
                problems.append(f"the webhook endpoint {best.get('id')} {_join(wrong)}")

    secret = settings.stripe_webhook_secret
    if not secret:
        problems.append("HOMELYNK_STRIPE_WEBHOOK_SECRET is empty, so HomeLink can't confirm payments")
    elif not secret.startswith("whsec_"):
        problems.append("HOMELYNK_STRIPE_WEBHOOK_SECRET should start with whsec_ (the endpoint's signing secret)")

    tax_rate_id = settings.stripe_tax_rate_id
    if tax_rate_id:
        facts["tax_rate"] = tax_rate_id
        try:
            rate = client.get(f"/tax_rates/{tax_rate_id}")
        except StripeError as exc:
            problems.append(f"the tax rate {tax_rate_id} couldn't be read ({exc})")
        else:
            facts["tax_percentage"] = rate.get("percentage")
            if not rate.get("active"):
                problems.append(f"the tax rate {tax_rate_id} isn't active")

    if problems:
        if len(problems) == 1:
            return _result("stripe", "fail", f"{label}. {_sentence(problems[0])}", **facts)
        return _result("stripe", "fail", f"{label}. {len(problems)} things to fix: {'; '.join(problems)}.", **facts)
    detail = f"{label}. Prices, webhook and key look right."
    if mode == "test":
        detail += f" Next, as a contractor, buy a $50 top-up and Pro Bidder monthly with Stripe's test card {TEST_CARD}."
    return _result("stripe", "pass", detail, **facts)


# ------------------------------------------------------------------------------ s3


def s3_storage() -> S3Storage:
    """S3 storage built from the settings, with short timeouts (tests swap this function)."""
    import boto3
    from botocore.config import Config

    from storage import S3Storage

    settings = _settings()
    client = boto3.client(
        "s3",
        region_name=settings.s3_region or None,
        endpoint_url=settings.s3_endpoint_url or None,
        config=Config(connect_timeout=5, read_timeout=TIMEOUT, retries={"max_attempts": 2, "mode": "standard"}),
    )
    return S3Storage(
        bucket=settings.s3_bucket,
        public_base_url=settings.s3_public_base_url,
        prefix=settings.s3_prefix,
        client=client,
    )


def fetch_public(url: str) -> httpx.Response:
    """GET a public file the way a visitor's browser would (tests swap this function)."""
    import httpx

    return httpx.get(url, timeout=FETCH_TIMEOUT, follow_redirects=True)


def _aws_error(exc: BaseException) -> str:
    error = getattr(exc, "response", None)
    if isinstance(error, dict) and error.get("Error"):
        code = error["Error"].get("Code") or "Error"
        message = error["Error"].get("Message") or ""
        return f"{code}: {message}".rstrip(": ")
    if type(exc).__name__ == "NoCredentialsError":
        return "no AWS credentials found; set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or give the server an IAM role"
    return _describe(exc)


def _fetch_hint(status: int) -> str:
    if status in (401, 403):
        return "Allow public reads of the upload prefix (a bucket policy) or put a CDN in front, then check HOMELYNK_S3_PUBLIC_BASE_URL."
    if status == 404:
        return "Check that HOMELYNK_S3_PUBLIC_BASE_URL points at this bucket."
    return "Check HOMELYNK_S3_PUBLIC_BASE_URL."


def _check_s3(to: str | None) -> dict:
    settings = _settings()
    if settings.storage_backend != "s3":
        return _result(
            "s3",
            "skipped",
            "Uploads are saved on this server's disk, so there's no bucket to check. "
            "Set HOMELYNK_STORAGE_BACKEND=s3 to keep them in S3.",
            backend="local",
        )
    facts: dict[str, Any] = {
        "bucket": settings.s3_bucket or None,
        "region": settings.s3_region or None,
        "endpoint": settings.s3_endpoint_url or None,
    }
    missing = [
        env
        for env, value in (("HOMELYNK_S3_BUCKET", settings.s3_bucket), ("HOMELYNK_S3_PUBLIC_BASE_URL", settings.s3_public_base_url))
        if not value
    ]
    if missing:
        return _result("s3", "fail", f"S3 storage needs {_join(missing)}.", **facts)

    storage = s3_storage()
    facts["region"] = getattr(getattr(storage.client, "meta", None), "region_name", None) or facts["region"]
    name = f"launch-checks/{uuid.uuid4().hex}.txt"
    key = f"{storage.prefix}{name}"
    body = f"HomeLink launch check {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n".encode()
    facts["key"] = key
    try:
        url = storage.save(name, body, "text/plain")
    except Exception as exc:  # noqa: BLE001
        return _result("s3", "fail", f"Couldn't upload a test file to {storage.bucket}: {_aws_error(exc)}.", **facts)
    facts["public_url"] = url

    problem = None
    try:
        try:
            response = fetch_public(url)
        except Exception as exc:  # noqa: BLE001
            problem = f"it couldn't be fetched from its public address ({_describe(exc)}). Check HOMELYNK_S3_PUBLIC_BASE_URL."
        else:
            facts["http_status"] = response.status_code
            if response.status_code != 200:
                problem = (
                    f"its public address answered {response.status_code}, so visitors can't see uploaded photos. "
                    f"{_fetch_hint(response.status_code)}"
                )
            elif response.content != body:
                problem = "its public address returned different content. Check that HOMELYNK_S3_PUBLIC_BASE_URL points at this bucket."
    finally:
        try:  # always clean up, even when the fetch failed
            storage.client.delete_object(Bucket=storage.bucket, Key=key)
            delete_error = None
        except Exception as exc:  # noqa: BLE001
            delete_error = _aws_error(exc)
    facts["deleted"] = delete_error is None

    leftover = f" Couldn't delete it afterwards ({delete_error}), so remove {key} by hand." if delete_error else ""
    if problem:
        return _result("s3", "fail", f"Uploaded a test file to {storage.bucket}, but {problem}{leftover}", **facts)
    if delete_error:
        return _result(
            "s3", "pass", f"Uploaded a test file to {storage.bucket} and read it back from {storage.public_base_url}.{leftover}", **facts
        )
    return _result(
        "s3", "pass", f"Uploaded a test file to {storage.bucket}, read it back from {storage.public_base_url} and deleted it.", **facts
    )


_RUNNERS = {"email": _check_email, "sms": _check_sms, "stripe": _check_stripe, "s3": _check_s3}


# ----------------------------------------------------------------------------- CLI


def format_line(result: dict) -> str:
    """PASS     stripe  Test mode. Prices, webhook and key look right."""
    return f"{result['status'].upper():<8} {result['name']:<7} {result['detail']}"


def register(commands) -> None:
    parser = commands.add_parser(
        "check",
        help="run the launch checks against the live services (email and sms send a real message)",
        description="Run the launch checks against the live services. Exits 1 if any check fails.",
    )
    parser.add_argument("name", choices=[*NAMES, "all"], metavar="NAME", help="email, sms, stripe, s3 or all")
    parser.add_argument("--to", help="for email or sms: the address or mobile number to send the test to")
    parser.add_argument("--email-to", metavar="ADDRESS", help="for all: where to send the test email")
    parser.add_argument("--sms-to", metavar="NUMBER", help="for all: the mobile number to text")
    parser.add_argument("-v", "--verbose", action="store_true", help="also print the facts each check collected")
    parser.set_defaults(handler=_handle)


def _handle(args) -> int:
    targets = {"email": args.email_to, "sms": args.sms_to}
    if args.name == "all":
        if args.to:
            print("With all, use --email-to and --sms-to instead of --to.", file=sys.stderr)
            return 2
        plan = [(name, targets.get(name)) for name in NAMES]
    else:
        plan = [(args.name, args.to or targets.get(args.name))]
    failed = False
    for name, to in plan:
        result = run_check(name, to=to)
        print(format_line(result), flush=True)
        if args.verbose:
            for key, value in result["data"].items():
                print(f"{'':17}{key}: {value}")
        failed = failed or result["status"] == "fail"
    return 1 if failed else 0
