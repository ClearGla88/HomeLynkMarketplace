"""Which address the per-IP rate limits count."""

from starlette.requests import Request

import ratelimit
from settings import settings


def _request(headers: dict[str, str], client: str = "10.0.0.7") -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "client": (client, 50000),
    }
    return Request(scope)


def test_off_render_uses_the_connection_address(monkeypatch):
    monkeypatch.setattr(settings, "on_render", False)
    request = _request({"CF-Connecting-IP": "203.0.113.9"})
    assert ratelimit.client_ip(request) == "10.0.0.7"  # a header from the caller is ignored


def test_on_render_uses_cloudflares_header(monkeypatch):
    monkeypatch.setattr(settings, "on_render", True)
    request = _request({"CF-Connecting-IP": "198.51.100.23", "X-Forwarded-For": "203.0.113.9, 198.51.100.23"})
    assert ratelimit.client_ip(request) == "198.51.100.23"


def test_on_render_falls_back_without_a_valid_header(monkeypatch):
    monkeypatch.setattr(settings, "on_render", True)
    assert ratelimit.client_ip(_request({})) == "10.0.0.7"
    assert ratelimit.client_ip(_request({"CF-Connecting-IP": "not an address"})) == "10.0.0.7"


def test_ipv6_is_normalized(monkeypatch):
    monkeypatch.setattr(settings, "on_render", True)
    assert ratelimit.client_ip(_request({"CF-Connecting-IP": "2001:DB8::0001"})) == "2001:db8::1"
