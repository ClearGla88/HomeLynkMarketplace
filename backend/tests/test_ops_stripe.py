"""manage.py stripe-setup (ops/stripe_setup.py) against an in-memory stand-in for the Stripe API."""

import argparse
import inspect
import io
import re
from urllib.parse import parse_qsl

import httpx
import pytest

import billing
import manage
from ops import stripe_setup
from settings import settings

KEY = "sk_test_fake123"
SITE = "https://homelynk.example"
WEBHOOK_URL = f"{SITE}/api/billing/stripe/webhook"
QUESTION = "Set up HomeLynk billing in this Stripe account? [y/N] "


def _listed(params: dict, name: str) -> list[str]:
    """enabled_events[0], enabled_events[1]... back into a list."""
    values, index = [], 0
    while f"{name}[{index}]" in params:
        values.append(params[f"{name}[{index}]"])
        index += 1
    return values


def _metadata(params: dict) -> dict:
    return {key[len("metadata[") : -1]: value for key, value in params.items() if key.startswith("metadata[")}


def _error(status: int, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"type": "invalid_request_error", "message": message}})


def _page(items: list[dict], params: dict) -> httpx.Response:
    limit = int(params.get("limit", 10))
    start = 0
    if "starting_after" in params:
        start = next(i for i, item in enumerate(items) if item["id"] == params["starting_after"]) + 1
    return httpx.Response(
        200, json={"object": "list", "data": items[start : start + limit], "has_more": start + limit < len(items)}
    )


class FakeStripe:
    """Just enough of the Stripe API for stripe-setup. Records every request."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str, dict]] = []
        self.account = {"id": "acct_stub", "business_profile": {"name": "HomeLynk Test"}, "country": "CA", "default_currency": "cad"}
        self.account_error: str | None = None
        self.fail_post: str | None = None
        self.products: dict[str, dict] = {}
        self.prices: list[dict] = []
        self.endpoints: list[dict] = []
        self.tax_rates: list[dict] = []
        self.secrets: list[str] = []
        self._count = 0

    @property
    def posts(self) -> list[tuple[str, str, dict]]:
        return [request for request in self.requests if request[0] == "POST"]

    def _id(self, prefix: str) -> str:
        self._count += 1
        return f"{prefix}_stub{self._count}"

    def handler(self, request: httpx.Request) -> httpx.Response:
        method, path = request.method, request.url.path.removeprefix("/v1")
        if method == "GET":
            params = dict(request.url.params.multi_items())
        else:
            params = dict(parse_qsl(request.content.decode(), keep_blank_values=True))
        self.requests.append((method, path, params))
        if method == "POST" and path == self.fail_post:
            return _error(400, "Stripe stand-in refused this on purpose.")

        if method == "GET" and path == "/account":
            return _error(401, self.account_error) if self.account_error else httpx.Response(200, json=self.account)
        if method == "GET" and path.startswith("/products/"):
            product = self.products.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=product) if product else _error(404, "No such product")
        if method == "POST" and path == "/products":
            product = {"id": params["id"], "name": params["name"], "active": True, "metadata": _metadata(params)}
            self.products[product["id"]] = product
            return httpx.Response(200, json=product)
        if method == "GET" and path == "/prices":
            keys = {value for key, value in params.items() if key.startswith("lookup_keys[")}
            active = params.get("active", "true") == "true"  # Stripe lists only active prices by default
            return _page([p for p in self.prices if p["lookup_key"] in keys and p["active"] == active], params)
        if method == "POST" and path == "/prices":
            if any(p["lookup_key"] == params["lookup_key"] for p in self.prices):
                return _error(400, "A price already uses that lookup key.")
            price = {
                "id": self._id("price"),
                "active": True,
                "product": params["product"],
                "currency": params["currency"],
                "unit_amount": int(params["unit_amount"]),
                "recurring": {"interval": params["recurring[interval]"], "interval_count": 1},
                "lookup_key": params["lookup_key"],
            }
            self.prices.append(price)
            return httpx.Response(200, json=price)
        if method == "GET" and path == "/webhook_endpoints":
            return _page(self.endpoints, params)
        if method == "POST" and path == "/webhook_endpoints":
            self.secrets.append(f"whsec_test_fake{len(self.secrets) + 1}")
            endpoint = {"id": self._id("we"), "url": params["url"], "status": "enabled", "enabled_events": _listed(params, "enabled_events")}
            self.endpoints.append(endpoint)
            return httpx.Response(200, json={**endpoint, "secret": self.secrets[-1]})  # only on create
        if method == "POST" and path.startswith("/webhook_endpoints/"):
            endpoint = next(e for e in self.endpoints if e["id"] == path.rsplit("/", 1)[1])
            endpoint["enabled_events"] = _listed(params, "enabled_events") or endpoint["enabled_events"]
            if "disabled" in params:
                endpoint["status"] = "disabled" if params["disabled"] == "true" else "enabled"
            return httpx.Response(200, json=endpoint)
        if method == "GET" and path == "/tax_rates":
            active = params.get("active")
            return _page([r for r in self.tax_rates if active is None or r["active"] == (active == "true")], params)
        if method == "POST" and path == "/tax_rates":
            rate = {
                "id": self._id("txr"),
                "active": True,
                "percentage": float(params["percentage"]),
                "inclusive": params["inclusive"] == "true",
                "country": params.get("country"),
                "state": params.get("state"),
                "metadata": _metadata(params),
            }
            self.tax_rates.append(rate)
            return httpx.Response(200, json=rate)
        return _error(404, "Unrecognized request URL.")


@pytest.fixture
def stripe_api(monkeypatch):
    fake = FakeStripe()
    monkeypatch.setattr(settings, "stripe_secret_key", KEY)
    monkeypatch.setattr(stripe_setup, "_transport", httpx.MockTransport(fake.handler))
    return fake


def _no_question(prompt: str) -> str:
    raise AssertionError(f"asked unexpectedly: {prompt}")


def run(*argv: str, confirm=_no_question) -> tuple[int, str]:
    parser = argparse.ArgumentParser()
    stripe_setup.register(parser.add_subparsers(dest="command"))
    out = io.StringIO()
    code = stripe_setup.run_setup(parser.parse_args(["stripe-setup", *argv]), out=out, confirm=confirm)
    text = out.getvalue()
    assert "fake123" not in text  # nothing of the key after its sk_test_ / sk_live_ prefix
    return code, text


def _paths(requests) -> list[str]:
    return [path for _, path, _ in requests]


def _existing_price(**changes) -> dict:
    price = {
        "id": "price_old",
        "active": True,
        "product": "homelynk_pro_bidder",
        "currency": "cad",
        "unit_amount": 7900,
        "recurring": {"interval": "month", "interval_count": 1},
        "lookup_key": "homelynk_pro_monthly",
    }
    return {**price, **changes}


# ---------------------------------------------------------------------------- tests


def test_fresh_account_gets_product_prices_tax_rate_and_webhook(stripe_api):
    code, out = run("--public-url", f"{SITE}/", "--tax-rate", "--yes")
    assert code == 0, out
    assert _paths(stripe_api.posts) == ["/products", "/prices", "/prices", "/tax_rates", "/webhook_endpoints"]
    product, monthly, yearly, tax, hook = (params for _, _, params in stripe_api.posts)

    assert (product["id"], product["name"], product["metadata[app]"]) == ("homelynk_pro_bidder", "Pro Bidder", "homelynk")
    assert product["description"]
    for form, amount, interval, lookup_key in (
        (monthly, "7900", "month", "homelynk_pro_monthly"),
        (yearly, "79000", "year", "homelynk_pro_yearly"),
    ):
        assert form["product"] == "homelynk_pro_bidder"
        assert form["currency"] == "cad"
        assert form["unit_amount"] == amount
        assert form["recurring[interval]"] == interval
        assert form["lookup_key"] == lookup_key
        assert form["tax_behavior"] == "exclusive" and form["nickname"]
    assert (tax["display_name"], tax["percentage"], tax["inclusive"]) == ("HST", "13", "false")
    assert (tax["country"], tax["state"], tax["jurisdiction"], tax["tax_type"]) == ("CA", "ON", "Ontario", "hst")
    assert tax["metadata[app]"] == "homelynk" and tax["description"]
    assert hook["url"] == WEBHOOK_URL  # the trailing slash on --public-url is dropped
    assert _listed(hook, "enabled_events") == list(stripe_setup.WEBHOOK_EVENTS)
    assert hook["description"] == "HomeLynk"

    lookup = next(params for method, path, params in stripe_api.requests if method == "GET" and path == "/prices")
    assert {lookup["lookup_keys[0]"], lookup["lookup_keys[1]"]} == {"homelynk_pro_monthly", "homelynk_pro_yearly"}

    assert "acct_stub" in out and "HomeLynk Test" in out and "Mode: test" in out
    assert "HOMELYNK_PAYMENTS_PROVIDER=stripe" in out
    assert f"HOMELYNK_STRIPE_PRICE_PRO_MONTHLY={stripe_api.prices[0]['id']}" in out
    assert f"HOMELYNK_STRIPE_PRICE_PRO_YEARLY={stripe_api.prices[1]['id']}" in out
    assert f"HOMELYNK_STRIPE_TAX_RATE_ID={stripe_api.tax_rates[0]['id']}" in out
    assert f"HOMELYNK_STRIPE_WEBHOOK_SECRET={stripe_api.secrets[0]}" in out
    assert out.count(stripe_api.secrets[0]) == 1  # printed exactly once
    assert "only this once" in out
    assert "https://dashboard.stripe.com/test/settings/billing/portal" in out


def test_second_run_changes_nothing(stripe_api):
    assert run("--public-url", SITE, "--tax-rate", "--yes")[0] == 0
    posts = len(stripe_api.posts)
    code, out = run("--public-url", SITE, "--tax-rate")  # nothing to change, so no question either
    assert code == 0, out
    assert len(stripe_api.posts) == posts
    assert "already set up" in out
    assert f"HOMELYNK_STRIPE_PRICE_PRO_MONTHLY={stripe_api.prices[0]['id']}" in out
    assert f"HOMELYNK_STRIPE_TAX_RATE_ID={stripe_api.tax_rates[0]['id']}" in out
    assert "HOMELYNK_STRIPE_WEBHOOK_SECRET=" not in out and stripe_api.secrets[0] not in out
    assert "stays as it is" in out


@pytest.mark.parametrize(
    "changes, words",
    [
        ({"unit_amount": 6900}, "is $69, not $79"),
        ({"currency": "usd"}, "is in USD, not CAD"),
        ({"recurring": {"interval": "year", "interval_count": 1}}, "bills every year, not every month"),
        ({"active": False}, "is archived"),
        ({"product": "prod_other"}, "belongs to product prod_other"),
    ],
)
def test_a_price_that_differs_stops_before_any_change(stripe_api, changes, words):
    stripe_api.prices.append(_existing_price(**changes))
    code, out = run("--public-url", SITE, "--tax-rate", "--yes")
    assert code == 1
    assert stripe_api.posts == []
    assert "price_old" in out and words in out and "Nothing was changed" in out


@pytest.mark.parametrize("key", ["sk_live_fake123", "rk_live_fake123"])
def test_a_live_key_needs_live(stripe_api, monkeypatch, key):
    monkeypatch.setattr(settings, "stripe_secret_key", key)
    code, out = run("--public-url", SITE, "--yes")
    assert code == 1 and "--live" in out
    assert stripe_api.requests == []

    code, out = run("--public-url", SITE, "--yes", "--live")
    assert code == 0, out
    assert "Mode: live (real payments)" in out
    assert "https://dashboard.stripe.com/settings/billing/portal" in out


@pytest.mark.parametrize(
    "key, words",
    [("", "is empty"), ("pk_test_fake123", "publishable key"), ("whsec_test_fake123", "doesn't look like a Stripe secret key")],
)
def test_other_keys_are_refused(stripe_api, monkeypatch, key, words):
    monkeypatch.setattr(settings, "stripe_secret_key", key)
    code, out = run("--public-url", SITE, "--yes")
    assert code == 1 and words in out
    assert stripe_api.requests == []


@pytest.mark.parametrize("url", ["http://homelynk.example", "homelynk.example", "https://homelynk.example/?x=1"])
def test_public_url_must_be_a_public_https_address(stripe_api, url):
    code, out = run("--public-url", url, "--yes")
    assert code == 1 and "--public-url" in out
    assert stripe_api.requests == []


def test_localhost_skips_the_webhook_and_points_to_the_stripe_cli(stripe_api):
    code, out = run("--public-url", "http://localhost:8000", "--yes")
    assert code == 0, out
    assert _paths(stripe_api.posts) == ["/products", "/prices", "/prices"]
    assert "/webhook_endpoints" not in _paths(stripe_api.requests)
    assert "stripe listen --forward-to localhost:8000/api/billing/stripe/webhook" in out


def test_live_mode_refuses_localhost(stripe_api, monkeypatch):
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_live_fake123")
    code, out = run("--public-url", "http://localhost:8000", "--yes", "--live")
    assert code == 1 and "localhost" in out
    assert stripe_api.requests == []


def test_dry_run_only_reads(stripe_api):
    code, out = run("--public-url", SITE, "--tax-rate", "--dry-run")
    assert code == 0, out
    assert {method for method, _, _ in stripe_api.requests} == {"GET"}
    assert "product homelynk_pro_bidder (Pro Bidder): create" in out
    assert f"webhook {WEBHOOK_URL}: create" in out
    assert "Dry run" in out


def test_an_endpoint_missing_events_is_updated_and_re_enabled(stripe_api):
    stripe_api.endpoints.append(
        {"id": "we_old", "url": WEBHOOK_URL, "status": "disabled", "enabled_events": ["checkout.session.completed", "invoice.paid"]}
    )
    code, out = run("--public-url", SITE, "--yes")
    assert code == 0, out
    [update] = [params for _, path, params in stripe_api.posts if path == "/webhook_endpoints/we_old"]
    events = _listed(update, "enabled_events")
    assert set(stripe_setup.WEBHOOK_EVENTS) <= set(events) and "invoice.paid" in events  # keeps what was there
    assert update["disabled"] == "false"
    assert "/webhook_endpoints" not in _paths(stripe_api.posts)  # no second endpoint
    assert "signing secret is unchanged" in out
    assert "HOMELYNK_STRIPE_WEBHOOK_SECRET=" not in out


def test_declining_the_question_changes_nothing(stripe_api):
    asked = []
    code, out = run("--public-url", SITE, confirm=lambda prompt: asked.append(prompt) or "n")
    assert code == 1 and stripe_api.posts == []
    assert asked == [QUESTION]
    assert "acct_stub" in out and "Nothing was changed" in out

    def closed_stdin(prompt: str) -> str:
        raise EOFError

    assert run("--public-url", SITE, confirm=closed_stdin)[0] == 1
    assert stripe_api.posts == []
    assert run("--public-url", SITE, confirm=lambda prompt: "y")[0] == 0
    assert stripe_api.posts


def test_stripe_errors_never_show_the_key(stripe_api):
    stripe_api.account_error = "Invalid API Key provided: sk_test_*******e123"
    code, out = run("--public-url", SITE, "--yes")
    assert code == 1
    assert "Invalid API Key provided: sk_test_..." in out and "e123" not in out
    assert "Nothing was changed" in out


def test_a_failure_part_way_says_what_was_done(stripe_api):
    stripe_api.fail_post = "/prices"
    code, out = run("--public-url", SITE, "--yes")
    assert code == 1
    assert "created product homelynk_pro_bidder" in out and "Run this again" in out


def test_an_existing_tax_rate_is_found_past_the_first_page(stripe_api):
    stripe_api.tax_rates.extend(
        {"id": f"txr_other{i}", "active": True, "percentage": 5.0, "inclusive": False, "state": None, "metadata": {}}
        for i in range(150)
    )
    stripe_api.tax_rates.append(
        {"id": "txr_hst", "active": True, "percentage": 13.0, "inclusive": False, "state": "ON", "metadata": {"app": "homelynk"}}
    )
    code, out = run("--public-url", SITE, "--tax-rate", "--yes")
    assert code == 0, out
    assert "/tax_rates" not in _paths(stripe_api.posts)
    assert "HOMELYNK_STRIPE_TAX_RATE_ID=txr_hst" in out
    pages = [params for method, path, params in stripe_api.requests if method == "GET" and path == "/tax_rates"]
    assert len(pages) == 2 and pages[1]["starting_after"] == "txr_other99"


def test_webhook_events_match_what_billing_handles():
    source = inspect.getsource(billing.handle_stripe_event)
    handled = set(re.findall(r'"((?:checkout\.session|customer\.subscription)\.[a-z_]+)"', source))
    assert handled == set(stripe_setup.WEBHOOK_EVENTS)


def test_manage_py_runs_stripe_setup(stripe_api, capsys):
    assert manage.main(["stripe-setup", "--public-url", SITE, "--yes"]) == 0
    out = capsys.readouterr().out
    assert "HOMELYNK_PAYMENTS_PROVIDER=stripe" in out and "fake123" not in out


def test_manage_help_lists_stripe_setup(capsys):
    with pytest.raises(SystemExit) as exit_info:
        manage.main(["--help"])
    assert exit_info.value.code == 0
    assert "stripe-setup" in capsys.readouterr().out
