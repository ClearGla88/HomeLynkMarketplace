"""Admin API for the launch checks: GET /api/admin/checks and POST /api/admin/checks/{name}.

The engine (ops/checks.py) has its own tests; here the router's run_check and
configured are swapped for fakes, except in the one end-to-end test at the bottom.
"""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from conftest import token_for
from ratelimit import limiter
from routers import admin as admin_routes
from settings import settings

ADMIN_EMAIL = "admin@homelynk.example"


@pytest.fixture
def fake_run(monkeypatch):
    """Record what the router asks the engine to run, and answer with a canned result."""
    calls: list[tuple[str, str | None]] = []

    def run_check(name, *, to=None):
        calls.append((name, to))
        return {"name": name, "status": "pass", "detail": f"Fake {name} check passed.", "data": {"backend": "fake", "seconds": 0.01}}

    monkeypatch.setattr(admin_routes, "run_check", run_check)
    return calls


@pytest.fixture
def fresh(client):
    """A separate browser with its own cookie jar."""
    with TestClient(client.app) as browser:
        yield browser


def _audit(client, admin):
    return [entry for entry in client.get("/api/admin/audit", headers=admin).json() if entry["action"] == "check.run"]


def test_checks_are_admin_only(fresh, jordan, fake_run):
    assert fresh.get("/api/admin/checks").status_code == 401
    assert fresh.post("/api/admin/checks/stripe", json={}).status_code == 401
    assert fresh.get("/api/admin/checks", headers=jordan).status_code == 403
    assert fresh.post("/api/admin/checks/stripe", json={}, headers=jordan).status_code == 403
    assert fake_run == []


def test_list_shows_every_check_with_its_setup_and_default_target(client, admin, monkeypatch):
    setup = {"email": (True, "smtp"), "sms": (False, "console"), "stripe": (True, "stripe"), "s3": (False, "local")}
    monkeypatch.setattr(admin_routes, "configured", lambda name: setup[name])
    response = client.get("/api/admin/checks", headers=admin)
    assert response.status_code == 200
    body = response.json()
    assert [c["name"] for c in body["checks"]] == ["email", "sms", "stripe", "s3"]
    by_name = {c["name"]: c for c in body["checks"]}
    assert {name: (c["configured"], c["backend"]) for name, c in by_name.items()} == setup
    assert by_name["email"]["default_target"] == ADMIN_EMAIL
    assert by_name["sms"]["default_target"] == "+17055550120"  # the seeded admin's 705-555-0120
    assert by_name["stripe"]["default_target"] is None and by_name["s3"]["default_target"] is None
    assert by_name["email"]["needs_target"] is True and by_name["stripe"]["needs_target"] is False
    assert by_name["email"]["label"] and by_name["email"]["description"]
    assert body["warnings"] == settings.warnings() and body["public_url"] == "http://testserver"


def test_unknown_check_is_404(client, admin, fake_run):
    response = client.post("/api/admin/checks/fax", json={}, headers=admin)
    assert response.status_code == 404 and response.json()["detail"] == "There's no launch check with that name."
    assert fake_run == []


def test_email_without_a_target_goes_to_the_admin(client, admin, fake_run):
    response = client.post("/api/admin/checks/email", json={"to": None}, headers=admin)
    assert response.status_code == 200, response.text
    body = response.json()
    assert fake_run == [("email", ADMIN_EMAIL)]
    assert {k: body[k] for k in ("name", "status", "detail", "data")} == {
        "name": "email",
        "status": "pass",
        "detail": "Fake email check passed.",
        "data": {"backend": "fake", "seconds": 0.01},
    }
    ran_at = datetime.fromisoformat(body["ran_at"].replace("Z", "+00:00"))
    assert ran_at.utcoffset().total_seconds() == 0
    assert abs((datetime.now(timezone.utc) - ran_at).total_seconds()) < 60

    assert client.post("/api/admin/checks/email", headers=admin).status_code == 200  # no body at all
    assert fake_run[-1] == ("email", ADMIN_EMAIL)


def test_targets_are_validated(client, admin, fake_run):
    for name, to, message in (
        ("email", "not-an-address", "Enter a valid email address."),
        ("sms", "12345", "Enter a Canadian or US mobile number, like 705-555-0123."),
        ("sms", "+44 20 7946 0958", "Enter a Canadian or US mobile number, like 705-555-0123."),
    ):
        response = client.post(f"/api/admin/checks/{name}", json={"to": to}, headers=admin)
        assert response.status_code == 422 and response.json()["detail"] == message, (name, to)
    assert client.post("/api/admin/checks/email", json={"to": "x", "cc": "y"}, headers=admin).status_code == 422
    assert fake_run == []

    assert client.post("/api/admin/checks/sms", json={"to": "(705) 555-0123"}, headers=admin).status_code == 200
    assert client.post("/api/admin/checks/sms", json={}, headers=admin).status_code == 200
    assert client.post("/api/admin/checks/stripe", json={"to": "ignored@homelynk.example"}, headers=admin).status_code == 200
    assert fake_run == [("sms", "+17055550123"), ("sms", "+17055550120"), ("stripe", None)]


def test_sms_needs_a_number_when_the_admin_has_none(client, admin, fake_run):
    email = f"ops-{uuid.uuid4().hex[:8]}@homelynk.example"
    created = client.post(
        "/api/admin/users",
        json={"email": email, "name": "Ops Admin", "role": "admin", "password": "a long staff password"},
        headers=admin,
    )
    assert created.status_code == 201
    other = token_for(client, email, "a long staff password")

    listed = {c["name"]: c for c in client.get("/api/admin/checks", headers=other).json()["checks"]}
    assert listed["sms"]["default_target"] is None and listed["email"]["default_target"] == email
    response = client.post("/api/admin/checks/sms", json={}, headers=other)
    assert response.status_code == 422
    assert response.json()["detail"] == "There's no mobile number on your account. Enter one to send the test text to."
    assert fake_run == []


def test_each_run_is_audited_with_the_target_masked(client, admin, fake_run):
    before = len(_audit(client, admin))
    assert client.post("/api/admin/checks/email", json={"to": "someone@homelynk.example"}, headers=admin).status_code == 200
    assert client.post("/api/admin/checks/sms", json={"to": "705-555-0177"}, headers=admin).status_code == 200
    entries = _audit(client, admin)
    assert len(entries) == before + 2
    sms, email = entries[0], entries[1]  # newest first
    assert email["actor_email"] == ADMIN_EMAIL and email["target_type"] == "check"
    assert email["details"] == {"check": "email", "status": "pass", "to": "s***@homelynk.example"}
    assert sms["details"] == {"check": "sms", "status": "pass", "to": "+1***0177"}
    assert "someone@" not in str(entries) and "7055550177" not in str(entries)


def test_runs_are_rate_limited_per_admin(client, admin, fake_run, monkeypatch):
    limiter.reset()
    monkeypatch.setattr(settings, "rate_limits_enabled", True)
    try:
        statuses = [client.post("/api/admin/checks/stripe", json={}, headers=admin).status_code for _ in range(21)]
        assert statuses[:20] == [200] * 20 and statuses[20] == 429
        blocked = client.post("/api/admin/checks/s3", json={}, headers=admin)
        assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
        assert client.get("/api/admin/checks", headers=admin).status_code == 200  # reading isn't limited
        assert len(fake_run) == 20
    finally:
        limiter.reset()


def test_cookie_sessions_need_the_csrf_header(fresh, fake_run):
    login = fresh.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "homelynk-demo"})
    assert login.status_code == 200
    assert fresh.get("/api/admin/checks").status_code == 200
    assert fresh.post("/api/admin/checks/stripe", json={}).status_code == 403
    assert fake_run == []
    ok = fresh.post("/api/admin/checks/stripe", json={}, headers={"X-CSRF-Token": login.json()["csrf_token"]})
    assert ok.status_code == 200 and fake_run == [("stripe", None)]


def test_real_engine_skips_services_left_on_their_defaults(client, admin):
    """End to end with ops/checks.py: tests run with console email, demo payments and local storage."""
    for name in ("stripe", "s3"):
        body = client.post(f"/api/admin/checks/{name}", json={}, headers=admin).json()
        assert body["name"] == name and body["status"] == "skipped" and body["detail"]
    listed = {c["name"]: c for c in client.get("/api/admin/checks", headers=admin).json()["checks"]}
    assert {name: (c["configured"], c["backend"]) for name, c in listed.items()} == {
        "email": (False, "console"),
        "sms": (False, "console"),
        "stripe": (False, "demo"),
        "s3": (False, "local"),
    }
