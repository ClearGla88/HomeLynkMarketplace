import os
import tempfile
from pathlib import Path

# Configure before the app modules are imported.
_TMP = Path(tempfile.mkdtemp(prefix="homelynk-test-"))
os.environ["HOMELYNK_DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ["HOMELYNK_UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["HOMELYNK_PBKDF2_ITERATIONS"] = "1000"
os.environ["HOMELYNK_SECRET_KEY"] = "test-only-secret-key-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

DEMO_PASSWORD = "homelynk-demo"


@pytest.fixture(scope="session")
def client():
    from main import app

    with TestClient(app) as test_client:
        yield test_client


def auth_headers(client: TestClient, handle: str) -> dict:
    response = client.post("/api/auth/login", json={"email": f"{handle}@homelynk.example", "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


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
