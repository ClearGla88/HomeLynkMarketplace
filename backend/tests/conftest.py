"""Test setup.

Runs against a throwaway SQLite file by default. To run the same suite against
Postgres, point HOMELYNK_TEST_DATABASE_URL at an empty database you can wipe:

    HOMELYNK_TEST_DATABASE_URL=postgresql://user:pass@localhost/homelynk_test pytest
"""

import os
import tempfile
from pathlib import Path

# Configure before any app module is imported.
_TMP = Path(tempfile.mkdtemp(prefix="homelynk-test-"))
TEST_DATABASE_URL = os.environ.get("HOMELYNK_TEST_DATABASE_URL") or f"sqlite:///{_TMP / 'test.db'}"
os.environ.update(
    {
        "HOMELYNK_DATABASE_URL": TEST_DATABASE_URL,
        "HOMELYNK_UPLOAD_DIR": str(_TMP / "uploads"),
        "HOMELYNK_PBKDF2_ITERATIONS": "1000",
        "HOMELYNK_SECRET_KEY": "test-only-secret-key-that-is-long-enough-for-hs256",
        "HOMELYNK_RATE_LIMITS": "0",
        "HOMELYNK_SEED": "1",
        "HOMELYNK_PUBLIC_URL": "http://testserver",
        "HOMELYNK_EMAIL_BACKEND": "console",
        "HOMELYNK_SMS_BACKEND": "console",
        "HOMELYNK_PAYMENTS_PROVIDER": "demo",
        "HOMELYNK_HOMEOWNER_LEAD_FEE": "0",
        "HOMELYNK_STORAGE_BACKEND": "local",
        "HOMELYNK_TEAM_EMAIL": "team@homelynk.example",
        "HOMELYNK_MAILING_ADDRESS": "123 Example Street, Barrie, ON",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

DEMO_PASSWORD = "homelynk-demo"


def _wipe_postgres() -> None:
    from sqlalchemy import MetaData, create_engine

    from settings import normalize_database_url

    engine = create_engine(normalize_database_url(TEST_DATABASE_URL))
    metadata = MetaData()
    metadata.reflect(engine)
    metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="session")
def client():
    if not TEST_DATABASE_URL.startswith("sqlite"):
        _wipe_postgres()
    from main import app

    with TestClient(app) as test_client:
        yield test_client


def token_for(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict:
    response = client.post("/api/auth/token", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def auth_headers(client: TestClient, handle: str) -> dict:
    return token_for(client, f"{handle}@homelynk.example")


@pytest.fixture(scope="session")
def sam(client):
    return auth_headers(client, "sam")


@pytest.fixture(scope="session")
def jordan(client):
    return auth_headers(client, "jordan")


@pytest.fixture(scope="session")
def alex(client):
    return auth_headers(client, "alex")


@pytest.fixture(scope="session")
def riley(client):
    return auth_headers(client, "riley")


@pytest.fixture(scope="session")
def admin(client):
    return auth_headers(client, "admin")


@pytest.fixture
def lead_mailer(monkeypatch):
    import notifications
    from settings import settings

    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(notifications.SmtpEmail, "send", lambda self, *args, **kwargs: None)
