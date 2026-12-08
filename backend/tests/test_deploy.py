"""Deploy support: the built frontend served from the API's origin, health checks, startup guards."""

from __future__ import annotations

import asyncio
import logging

import pytest
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import settings as settings_module
from settings import Settings, settings
from spa import IMMUTABLE, NO_CACHE, SHORT, file_in_dist, mount_frontend

INDEX_HTML = "<!doctype html><html><head><title>HomeLynk</title></head><body><div id=root></div></body></html>"
SECRET = "TOP-SECRET-CONTENTS"


@pytest.fixture
def dist(tmp_path):
    """A small stand-in for frontend/dist, with a file next to it that must never be served."""
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX_HTML)
    (root / "assets" / "app-abc123.js").write_text("console.log('homelynk');")
    (root / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    (tmp_path / "secret.txt").write_text(SECRET)
    (root / "assets" / "secret.txt").symlink_to(tmp_path / "secret.txt")
    return root


def _site(dist, tmp_path) -> FastAPI:
    """An app shaped like main.app: API routes, the /uploads mount, then the frontend."""
    app = FastAPI()

    @app.get("/api/ping")
    def ping() -> dict:
        return {"pong": True}

    @app.post("/api/things")
    def make_thing() -> dict:
        return {"made": True}

    (tmp_path / "uploads").mkdir(exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=tmp_path / "uploads"), name="uploads")
    assert mount_frontend(app, dist) is True
    return app


@pytest.fixture
def site(dist, tmp_path):
    return TestClient(_site(dist, tmp_path))


def _raw_get(app: FastAPI, path: str) -> tuple[int, bytes]:
    """Send a path exactly as given (no client-side ../ cleanup), the way curl --path-as-is does."""
    messages = []
    request_sent = False
    response_done = asyncio.Event()

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await response_done.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)
        if message["type"] == "http.response.body" and not message.get("more_body", False):
            response_done.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"testserver")],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    asyncio.run(app(scope, receive, send))
    status = next(m["status"] for m in messages if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return status, body


# ---- Serving the frontend ----


@pytest.mark.parametrize("path", ["/", "/login", "/app/contractor/plan", "/index.html", "/no/such/page"])
def test_pages_get_index_html_without_caching(site, path):
    response = site.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == NO_CACHE
    assert response.text == INDEX_HTML


def test_index_html_revalidates_with_304(site):
    first = site.get("/login")
    again = site.get("/login", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["cache-control"] == NO_CACHE


def test_head_request_for_a_page(site):
    response = site.head("/app/admin")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.content == b""


def test_hashed_assets_are_cached_for_a_year(site):
    response = site.get("/assets/app-abc123.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["cache-control"] == IMMUTABLE
    assert "homelynk" in response.text


def test_missing_asset_is_a_404_not_the_page(site):
    response = site.get("/assets/app-old999.js")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_root_files_are_served_with_a_short_cache(site):
    response = site.get("/favicon.svg")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert response.headers["cache-control"] == SHORT


@pytest.mark.parametrize("path", ["/api/does-not-exist", "/api", "/uploads/missing.png", "/docs/nope", "/redoc/x"])
def test_reserved_paths_keep_the_json_404(site, path):
    response = site.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_api_routes_and_method_checks_are_unchanged(site):
    assert site.get("/api/ping").json() == {"pong": True}
    assert site.post("/api/things").json() == {"made": True}
    assert site.get("/api/things").status_code == 405  # wrong method, as without the frontend
    assert site.post("/api/does-not-exist").json() == {"detail": "Not Found"}
    assert site.post("/login").status_code == 404  # only GET and HEAD get the page
    assert site.get("/openapi.json").json()["openapi"]


@pytest.mark.parametrize(
    "path",
    [
        "/..%2fsecret.txt",
        "/%2e%2e/secret.txt",
        "/assets/..%2f..%2fsecret.txt",
        "/assets/../../secret.txt",
        "/assets/secret.txt",  # a symlink inside assets/ that points outside dist
        "/..%2f..%2fetc/passwd",
    ],
)
def test_path_traversal_never_leaves_dist(site, path):
    response = site.get(path)
    assert SECRET not in response.text
    assert "root:" not in response.text


@pytest.mark.parametrize(
    "path", ["/../secret.txt", "/assets/../../secret.txt", "/assets/../secret.txt", "/../../../../etc/passwd"]
)
def test_path_traversal_with_raw_dot_segments(dist, tmp_path, path):
    status, body = _raw_get(_site(dist, tmp_path), path)
    assert SECRET.encode() not in body
    assert b"root:" not in body
    assert status in (200, 404)  # the app page or a 404, never the file


def test_file_in_dist_stays_inside(dist):
    assert file_in_dist(dist.resolve(), "/favicon.svg") == (dist / "favicon.svg").resolve()
    for path in ("/../secret.txt", "/assets/../../secret.txt", "/assets/secret.txt", "/", "", "/assets", "/x\x00y"):
        assert file_in_dist(dist.resolve(), path) is None, path


def test_dist_without_index_html_mounts_nothing(tmp_path, caplog):
    empty = tmp_path / "empty-dist"
    empty.mkdir()
    app = FastAPI()
    with caplog.at_level(logging.WARNING, logger="homelynk"):
        assert mount_frontend(app, empty) is False
    assert "no index.html" in caplog.text
    response = TestClient(app).get("/")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_main_app_serves_no_pages_when_frontend_dist_is_unset(client):
    if settings.frontend_dist is not None:
        pytest.skip("HOMELYNK_FRONTEND_DIST is set in this environment")
    response = client.get("/")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


# ---- Health check ----


def test_health_checks_the_database(client, monkeypatch):
    monkeypatch.setattr(settings, "git_commit", "")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_the_deployed_commit(client, monkeypatch):
    monkeypatch.setattr(settings, "git_commit", "1a2b3c4")
    assert client.get("/api/health").json() == {"status": "ok", "database": "ok", "commit": "1a2b3c4"}


class _UnreachableEngine:
    def connect(self):
        raise OperationalError("SELECT 1", {}, ConnectionRefusedError("connection refused"))


def test_health_is_503_when_the_database_is_unreachable(client, monkeypatch, caplog):
    import main

    monkeypatch.setattr(main, "engine", _UnreachableEngine())
    with caplog.at_level(logging.WARNING, logger="homelynk"):
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}
    assert "database unreachable" in caplog.text


# ---- Settings and startup guards ----


@pytest.fixture
def clean_env(monkeypatch):
    """Remove the deploy-related variables so each test sets exactly what it needs."""
    for name in (
        "HOMELYNK_DATABASE_URL",
        "HOMELYNK_SECRET_KEY",
        "HOMELYNK_PUBLIC_URL",
        "HOMELYNK_SEED",
        "HOMELYNK_STORAGE_BACKEND",
        "HOMELYNK_FRONTEND_DIST",
        "HOMELYNK_EMAIL_FROM",
        "HOMELYNK_TEAM_EMAIL",
        "RENDER",
        "RENDER_EXTERNAL_URL",
        "RENDER_GIT_COMMIT",
    ):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


POSTGRES_URL = "postgresql://homelynk:homelynk@db.internal:5432/homelynk"


def test_startup_refuses_the_dev_secret_on_postgres(clean_env):
    clean_env.setenv("HOMELYNK_DATABASE_URL", POSTGRES_URL)
    errors = Settings().startup_errors()
    assert len(errors) == 1
    assert "HOMELYNK_SECRET_KEY" in errors[0]
    assert "python manage.py generate-secret" in errors[0]


def test_startup_allows_sqlite_or_a_real_secret(clean_env):
    assert Settings().startup_errors() == []  # SQLite, development key: local use
    clean_env.setenv("HOMELYNK_DATABASE_URL", POSTGRES_URL)
    clean_env.setenv("HOMELYNK_SECRET_KEY", "a-real-secret-for-this-test-only-0123456789")
    assert Settings().startup_errors() == []


def test_lifespan_stops_before_touching_the_database(monkeypatch):
    import main

    monkeypatch.setattr(main.settings, "secret_key", settings_module._DEV_SECRET)
    monkeypatch.setattr(main.settings, "database_url", "postgresql+psycopg://u:p@db.invalid:5432/homelynk")
    monkeypatch.setattr(main, "migrate", lambda: pytest.fail("migrations ran"))
    monkeypatch.setattr(main, "SessionLocal", lambda: pytest.fail("the database was opened"))

    async def start() -> None:
        async with main.lifespan(main.app):
            pass

    with pytest.raises(RuntimeError, match="HOMELYNK_SECRET_KEY"):
        asyncio.run(start())


def test_public_url_falls_back_to_render_external_url(clean_env):
    assert Settings().public_url == "http://localhost:5173"
    clean_env.setenv("RENDER_EXTERNAL_URL", "https://homelynk.onrender.com/")
    on_render = Settings()
    assert on_render.public_url == "https://homelynk.onrender.com"
    assert on_render.cookie_secure is True
    clean_env.setenv("HOMELYNK_PUBLIC_URL", "https://homelynk.ca")
    assert Settings().public_url == "https://homelynk.ca"


def test_deploy_settings(clean_env, tmp_path):
    assert Settings().frontend_dist is None
    clean_env.setenv("HOMELYNK_FRONTEND_DIST", "")
    assert Settings().frontend_dist is None
    clean_env.setenv("HOMELYNK_FRONTEND_DIST", str(tmp_path))
    clean_env.setenv("RENDER_GIT_COMMIT", "0123456789abcdef0123456789abcdef01234567")
    configured = Settings()
    assert configured.frontend_dist == tmp_path
    assert configured.git_commit == "0123456"


def test_blank_sender_from_a_dashboard_keeps_the_default(clean_env):
    clean_env.setenv("HOMELYNK_EMAIL_FROM", "")  # a sync: false variable left empty on Render
    assert Settings().email_from == "HomeLynk <no-reply@homelynk.example>"
    clean_env.setenv("HOMELYNK_EMAIL_FROM", "HomeLynk <hello@homelynk.ca>")
    assert Settings().email_from == "HomeLynk <hello@homelynk.ca>"


def test_warnings_for_demo_seed_and_local_uploads_on_render(clean_env):
    assert not any("homelynk-demo" in w or "uploads are lost" in w for w in Settings().warnings())
    clean_env.setenv("HOMELYNK_DATABASE_URL", POSTGRES_URL)
    clean_env.setenv("HOMELYNK_SEED", "1")
    clean_env.setenv("RENDER", "true")
    warnings = " ".join(Settings().warnings())
    assert "homelynk-demo" in warnings
    assert "uploads are lost" in warnings
    clean_env.setenv("HOMELYNK_SEED", "0")
    clean_env.setenv("HOMELYNK_STORAGE_BACKEND", "s3")
    warnings = " ".join(Settings().warnings())
    assert "homelynk-demo" not in warnings
    assert "uploads are lost" not in warnings


def test_warns_on_render_when_no_one_gets_form_submissions(clean_env):
    assert not any("HOMELYNK_TEAM_EMAIL" in w for w in Settings().warnings())  # quiet in development
    clean_env.setenv("RENDER", "true")
    assert any("HOMELYNK_TEAM_EMAIL is empty" in w for w in Settings().warnings())
    clean_env.setenv("HOMELYNK_TEAM_EMAIL", "team@example.com")
    assert not any("HOMELYNK_TEAM_EMAIL" in w for w in Settings().warnings())


def test_form_warnings_match_what_the_forms_do(clean_env):
    # routers/leads.py answers 503 and stores nothing unless SMTP and a team inbox are both set,
    # so the warnings must say the public forms are off, not that submissions are saved.
    clean_env.setenv("RENDER", "true")
    clean_env.setenv("HOMELYNK_EMAIL_BACKEND", "console")
    warnings = Settings().warnings()
    team = next(w for w in warnings if "HOMELYNK_TEAM_EMAIL is empty" in w)
    console = next(w for w in warnings if "HOMELYNK_EMAIL_BACKEND=console on Render" in w)
    assert "forms are turned off" in team and "submissions are saved" not in team
    assert "forms are turned off" in console


def test_console_email_hides_links_on_render(clean_env):
    local = Settings()
    assert local.console_hides_links is False
    assert not any("HOMELYNK_EMAIL_BACKEND=console" in w for w in local.warnings())

    clean_env.setenv("RENDER", "true")
    on_render = Settings()
    assert on_render.console_hides_links is True
    [warning] = [w for w in on_render.warnings() if "HOMELYNK_EMAIL_BACKEND=console" in w]
    assert "links in them hidden" in warning and "SMTP" in warning

    clean_env.setenv("HOMELYNK_CONSOLE_HIDE_LINKS", "0")
    assert Settings().console_hides_links is False


def test_console_email_hides_tokens_in_the_log(monkeypatch, caplog):
    import notifications

    body = "Reset: https://x.onrender.com/reset-password?token=abc.DEF-123_x&next=1\nOff: /unsubscribe?token=zz9"
    monkeypatch.setattr(settings, "console_hides_links", True)
    with caplog.at_level(logging.INFO, logger="homelynk"):
        notifications.ConsoleEmail().send("pat@example.com", "Reset", body)
    logged = caplog.text
    assert "token=[hidden]&next=1" in logged and "unsubscribe?token=[hidden]" in logged
    assert "abc.DEF-123_x" not in logged and "zz9" not in logged

    caplog.clear()
    monkeypatch.setattr(settings, "console_hides_links", False)
    with caplog.at_level(logging.INFO, logger="homelynk"):
        notifications.ConsoleEmail().send("pat@example.com", "Reset", body)
    assert "token=abc.DEF-123_x" in caplog.text  # local development keeps working links
