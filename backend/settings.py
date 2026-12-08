"""All configuration, read from environment variables once at import.

Every value has a safe local default so `uvicorn main:app --reload` works with no
setup. The README lists what to set before deploying.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
log = logging.getLogger("homelynk")

_DEV_SECRET = "homelynk-dev-secret-change-me-before-deploying"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else default


def normalize_database_url(url: str) -> str:
    """Accept postgres:// and postgresql:// URLs (Heroku, Render, Railway) and use psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings:
    """Mutable on purpose, so tests can monkeypatch individual values."""

    def __init__(self) -> None:
        # Core
        self.database_url = normalize_database_url(
            _env("HOMELYNK_DATABASE_URL") or f"sqlite:///{BASE_DIR / 'homelynk.db'}"
        )
        self.auto_migrate = _flag("HOMELYNK_AUTO_MIGRATE", True)
        # Sample data (with demo logins) loads into an empty database. On by default only for
        # SQLite, so a production Postgres database never gets accounts with a published password.
        self.seed = _flag("HOMELYNK_SEED", self.database_url.startswith("sqlite"))
        # Render sets RENDER_EXTERNAL_URL (https://<service>.onrender.com) on every web service.
        self.public_url = (
            _env("HOMELYNK_PUBLIC_URL") or _env("RENDER_EXTERNAL_URL") or "http://localhost:5173"
        ).rstrip("/")
        self.cors_origins = [
            o.strip()
            for o in _env(
                "HOMELYNK_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
            ).split(",")
            if o.strip()
        ]

        # Auth
        self.secret_key = _env("HOMELYNK_SECRET_KEY") or _DEV_SECRET
        self.token_ttl_hours = _int("HOMELYNK_TOKEN_TTL_HOURS", 168)
        self.pbkdf2_iterations = _int("HOMELYNK_PBKDF2_ITERATIONS", 600_000)
        self.cookie_secure = _flag("HOMELYNK_COOKIE_SECURE", self.public_url.startswith("https://"))
        self.cookie_samesite = _env("HOMELYNK_COOKIE_SAMESITE", "lax").lower()
        self.session_cookie = "homelynk_session"
        self.csrf_cookie = "homelynk_csrf"

        # Rate limiting
        self.rate_limits_enabled = _flag("HOMELYNK_RATE_LIMITS", True)

        # Email: "console" logs messages instead of sending them.
        self.email_backend = _env("HOMELYNK_EMAIL_BACKEND", "console").lower()
        # A blank value (a host dashboard field left empty) also means the default.
        self.email_from = _env("HOMELYNK_EMAIL_FROM") or "HomeLynk <no-reply@homelynk.example>"
        self.smtp_host = _env("HOMELYNK_SMTP_HOST")
        self.smtp_port = _int("HOMELYNK_SMTP_PORT", 587)
        self.smtp_user = _env("HOMELYNK_SMTP_USER")
        self.smtp_password = _env("HOMELYNK_SMTP_PASSWORD")
        self.smtp_security = _env("HOMELYNK_SMTP_SECURITY", "starttls").lower()  # starttls | ssl | none
        self.team_email = _env("HOMELYNK_TEAM_EMAIL")
        # CASL: commercial emails must identify the sender with a mailing address.
        self.mailing_address = _env("HOMELYNK_MAILING_ADDRESS")

        # SMS: "console" logs messages instead of sending them.
        self.sms_backend = _env("HOMELYNK_SMS_BACKEND", "console").lower()
        self.twilio_account_sid = _env("HOMELYNK_TWILIO_ACCOUNT_SID")
        self.twilio_auth_token = _env("HOMELYNK_TWILIO_AUTH_TOKEN")
        self.twilio_from = _env("HOMELYNK_TWILIO_FROM")

        # Payments: "demo" completes checkouts without charging anyone.
        self.payments_provider = _env("HOMELYNK_PAYMENTS_PROVIDER", "demo").lower()
        lead_fee = _env("HOMELYNK_HOMEOWNER_LEAD_FEE")
        self.homeowner_lead_fee = int(lead_fee) if lead_fee else None
        self.stripe_secret_key = _env("HOMELYNK_STRIPE_SECRET_KEY")
        self.stripe_webhook_secret = _env("HOMELYNK_STRIPE_WEBHOOK_SECRET")
        self.stripe_price_pro_monthly = _env("HOMELYNK_STRIPE_PRICE_PRO_MONTHLY")
        self.stripe_price_pro_yearly = _env("HOMELYNK_STRIPE_PRICE_PRO_YEARLY")
        self.stripe_tax_rate_id = _env("HOMELYNK_STRIPE_TAX_RATE_ID")  # e.g. a 13% Ontario HST tax rate

        # File storage: "local" disk, or "s3" (AWS S3 or any S3-compatible store).
        self.storage_backend = _env("HOMELYNK_STORAGE_BACKEND", "local").lower()
        self.upload_dir = Path(_env("HOMELYNK_UPLOAD_DIR") or BASE_DIR / "uploads")
        self.s3_bucket = _env("HOMELYNK_S3_BUCKET")
        self.s3_region = _env("HOMELYNK_S3_REGION")
        self.s3_endpoint_url = _env("HOMELYNK_S3_ENDPOINT_URL")
        self.s3_prefix = _env("HOMELYNK_S3_PREFIX", "uploads/")
        self.s3_public_base_url = _env("HOMELYNK_S3_PUBLIC_BASE_URL").rstrip("/")

        # Deploy: the built React app (frontend/dist) to serve from this same origin.
        # Unset means API only, which is the development setup: Vite serves the pages.
        frontend_dist = _env("HOMELYNK_FRONTEND_DIST")
        self.frontend_dist: Path | None = Path(frontend_dist) if frontend_dist else None
        self.on_render = bool(_env("RENDER"))  # Render sets RENDER=true in every service
        # The console email backend writes whole emails to the log. On Render that is the production
        # log, so by default it hides the tokens in reset, invite and unsubscribe links there.
        self.console_hides_links = _flag("HOMELYNK_CONSOLE_HIDE_LINKS", self.on_render)
        self.git_commit = _env("RENDER_GIT_COMMIT")[:7]  # shown by /api/health; empty elsewhere

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def using_dev_secret(self) -> bool:
        return self.secret_key == _DEV_SECRET

    def warnings(self) -> list[str]:
        found = []
        if self.using_dev_secret:
            found.append("HOMELYNK_SECRET_KEY is not set; using the development signing key.")
        if self.email_backend == "smtp" and not self.smtp_host:
            found.append("HOMELYNK_EMAIL_BACKEND=smtp but HOMELYNK_SMTP_HOST is empty.")
        if self.email_backend == "smtp" and not self.mailing_address:
            found.append("Set HOMELYNK_MAILING_ADDRESS: CASL requires a mailing address in commercial email.")
        if self.sms_backend == "twilio" and not (self.twilio_account_sid and self.twilio_auth_token and self.twilio_from):
            found.append("HOMELYNK_SMS_BACKEND=twilio needs the Twilio account SID, auth token and from number.")
        if self.payments_provider == "stripe" and not (self.stripe_secret_key and self.stripe_webhook_secret):
            found.append("HOMELYNK_PAYMENTS_PROVIDER=stripe needs the Stripe secret key and webhook secret.")
        if self.homeowner_lead_fee is None:
            found.append("HOMELYNK_HOMEOWNER_LEAD_FEE is not set; new homeowner lead interest is unavailable.")
        if self.storage_backend == "s3" and not (self.s3_bucket and self.s3_public_base_url):
            found.append("HOMELYNK_STORAGE_BACKEND=s3 needs HOMELYNK_S3_BUCKET and HOMELYNK_S3_PUBLIC_BASE_URL.")
        if not self.cookie_secure and self.public_url.startswith("https://"):
            found.append("HOMELYNK_COOKIE_SECURE is off on an https site.")
        if self.seed and not self.is_sqlite:
            found.append(
                "HOMELYNK_SEED is on with a non-SQLite database: if it is empty, demo accounts with the "
                "published password homelynk-demo will be created. Set HOMELYNK_SEED=0 for a real site."
            )
        if self.email_backend == "console" and self.on_render:
            hidden = ", with the links in them hidden" if self.console_hides_links else ""
            found.append(
                f"HOMELYNK_EMAIL_BACKEND=console on Render: emails go to the log instead of being sent{hidden}. "
                "Password resets and invites can't reach anyone, and the public forms are turned off, "
                "until you set up SMTP."
            )
        if self.on_render and not self.team_email:
            found.append(
                "HOMELYNK_TEAM_EMAIL is empty, so the public forms are turned off: visitors are asked to try "
                "again later and nothing is stored. Set it to the inbox that should get them (SMTP must be set up too)."
            )
        if self.storage_backend == "local" and self.on_render:
            found.append(
                "HOMELYNK_STORAGE_BACKEND=local on Render: uploads are lost when the service restarts or "
                "redeploys, unless HOMELYNK_UPLOAD_DIR is on a persistent disk. Use S3."
            )
        return found

    def startup_errors(self) -> list[str]:
        """Problems serious enough that the app must not start. Empty when it's safe to run."""
        found = []
        if self.using_dev_secret and not self.is_sqlite:
            found.append(
                "HOMELYNK_SECRET_KEY is not set, and the development key must never sign sessions for a "
                "real database: anyone could forge a login. Set HOMELYNK_SECRET_KEY to a long random "
                "value (python manage.py generate-secret prints one) and start again."
            )
        if self.homeowner_lead_fee is not None and not 0 <= self.homeowner_lead_fee <= 10_000:
            found.append("HOMELYNK_HOMEOWNER_LEAD_FEE must be a whole-dollar amount from 0 to 10000.")
        return found


settings = Settings()
