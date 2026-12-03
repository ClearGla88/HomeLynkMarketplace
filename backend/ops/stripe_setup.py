"""Set up Stripe billing for HomeLink with one command. Safe to run again.

    python manage.py stripe-setup --public-url https://homelynk.ca [--tax-rate] [--live] [--yes] [--dry-run]

Uses HOMELYNK_STRIPE_SECRET_KEY. Shows which Stripe account the key belongs to and
asks before changing anything. Then makes sure these exist, creating only what's
missing:

    product   homelynk_pro_bidder, "Pro Bidder"
    prices    homelynk_pro_monthly ($79 a month) and homelynk_pro_yearly ($790 a year), in CAD
    webhook   URL/api/billing/stripe/webhook, sending every event billing.py handles
    tax rate  13% Ontario HST (only with --tax-rate)

It never changes an existing price: if one differs from what HomeLink charges, it
stops before making any change and says what differs. It ends by printing the
environment variables to set. --dry-run only reads.

Tests swap ``_transport`` for an httpx.MockTransport, or call ``run_setup`` with a client.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, TextIO

if TYPE_CHECKING:
    import httpx

    from stripe_client import StripeClient

_transport: httpx.BaseTransport | None = None  # tests swap in a mock transport

PRODUCT_ID = "homelynk_pro_bidder"
PRODUCT_NAME = "Pro Bidder"
PRODUCT_DESCRIPTION = "HomeLink plan for sub-trades: no bid fee on packages up to $25,000 and lower fees above that."
APP_TAG = "homelynk"  # metadata[app] on everything this command creates
WEBHOOK_PATH = "/api/billing/stripe/webhook"
# Every event billing.handle_stripe_event acts on (tests fail if the two drift apart).
WEBHOOK_EVENTS = (
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
    "checkout.session.async_payment_failed",
    "checkout.session.expired",
    "customer.subscription.updated",
    "customer.subscription.deleted",
)
HST = {
    "display_name": "HST",
    "percentage": 13,
    "inclusive": False,
    "country": "CA",
    "state": "ON",  # ISO 3166-2 code without the country prefix
    "jurisdiction": "Ontario",
    "tax_type": "hst",  # an allowed tax_type value: https://docs.stripe.com/api/tax_rates/create
    "description": "Ontario HST, 13%",
    "metadata": {"app": APP_TAG},
}
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
PORTAL_SETTINGS = {
    "test": "https://dashboard.stripe.com/test/settings/billing/portal",
    "live": "https://dashboard.stripe.com/settings/billing/portal",
}
MAX_PAGES = 50  # 100 objects a page; a guard against a list that never ends
_KEY_PATTERN = re.compile(r"\b((?:sk|rk|pk)_(?:test|live)_)[A-Za-z0-9*]+")


class SetupError(Exception):
    """Stop with this plain-English message."""


@dataclass(frozen=True)
class PriceSpec:
    lookup_key: str
    interval: str  # "month" or "year"
    dollars: int
    nickname: str
    env: str


def price_specs() -> list[PriceSpec]:
    """The Pro Bidder prices the plan page shows, from pricing.py."""
    import pricing

    return [
        PriceSpec("homelynk_pro_monthly", "month", pricing.PRO_MONTHLY, "Pro Bidder monthly", "HOMELYNK_STRIPE_PRICE_PRO_MONTHLY"),
        PriceSpec("homelynk_pro_yearly", "year", pricing.PRO_YEARLY, "Pro Bidder yearly", "HOMELYNK_STRIPE_PRICE_PRO_YEARLY"),
    ]


# ------------------------------------------------------------------------- command


def register(commands) -> None:
    parser = commands.add_parser(
        "stripe-setup",
        help="create the Stripe product, prices, webhook and tax rate HomeLink needs (safe to rerun)",
        description=(
            "Set up HomeLink billing in the Stripe account that HOMELYNK_STRIPE_SECRET_KEY belongs to: "
            "the Pro Bidder product, its monthly and yearly CAD prices, the webhook endpoint and, with "
            "--tax-rate, a 13% Ontario HST tax rate. Creates only what's missing, never changes an "
            "existing price, and asks before changing anything."
        ),
    )
    parser.add_argument(
        "--public-url",
        required=True,
        metavar="URL",
        help="the site's public https address (normally HOMELYNK_PUBLIC_URL), e.g. https://homelynk.ca; "
        "the webhook goes to URL/api/billing/stripe/webhook",
    )
    parser.add_argument("--tax-rate", action="store_true", help="also create or reuse a 13%% Ontario HST tax rate")
    parser.add_argument("--live", action="store_true", help="allow a live key (sk_live_ or rk_live_), which takes real payments")
    parser.add_argument("--yes", action="store_true", help="don't ask before making changes")
    parser.add_argument("--dry-run", action="store_true", help="only read from Stripe and show what would change")
    parser.set_defaults(handler=_handle)


def _handle(args: argparse.Namespace) -> int:
    return run_setup(args)


def run_setup(
    args: argparse.Namespace,
    *,
    client: StripeClient | None = None,
    out: TextIO | None = None,
    confirm: Callable[[str], str] = input,
) -> int:
    """Run the setup. Returns the exit code: 0 when billing is set up (or a dry run finished)."""
    from settings import settings
    from stripe_client import StripeClient, StripeError

    key = settings.stripe_secret_key
    stream = out or sys.stdout

    def say(text: str = "") -> None:
        print(redact(text, key), file=stream)

    try:
        mode = key_mode(key, live=args.live)
        base_url, local = public_base(args.public_url, mode)
    except SetupError as exc:
        say(str(exc))
        return 1
    if args.live and mode == "test":
        say("Note: --live does nothing with a test key; setting up test mode.")

    done: list[str] = []
    try:
        stripe = client or StripeClient(key, transport=_transport)
        return _setup(stripe, args, mode=mode, key=key, base_url=base_url, local=local, say=say, confirm=confirm, done=done)
    except SetupError as exc:
        say(str(exc))
        return 1
    except StripeError as exc:
        status = f" (HTTP {exc.status})" if exc.status else ""
        say(f"Stripe refused a request{status}: {exc}")
        if done:
            say(f"Done before that: {'; '.join(done)}. Run this again to finish; it skips what already exists.")
        else:
            say("Nothing was changed.")
        return 1


def _setup(
    stripe: StripeClient,
    args: argparse.Namespace,
    *,
    mode: str,
    key: str,
    base_url: str,
    local: bool,
    say: Callable[[str], None],
    confirm: Callable[[str], str],
    done: list[str],
) -> int:
    # 1. Whose account is this? Shown before anything changes.
    account = stripe.get("/account")
    say(f"Stripe account {account.get('id')}: {account_name(account)}")
    say(f"Mode: {mode}{' (real payments)' if mode == 'live' else ''}. Key: {key[:8]}... from HOMELYNK_STRIPE_SECRET_KEY")
    if account.get("country") or account.get("default_currency"):
        say(f"Country {account.get('country') or '?'}, default currency {str(account.get('default_currency') or '?').upper()}.")

    # Read everything first, so a price that's wrong stops the run before any change.
    specs = price_specs()
    product = find_product(stripe)
    if product is not None and product.get("active") is False:
        raise SetupError(
            f"The product {PRODUCT_ID} is archived in Stripe. Nothing was changed. "
            "Unarchive it in the Stripe Dashboard, then run this again."
        )
    prices = find_prices(stripe, specs)
    for spec in specs:
        price = prices.get(spec.lookup_key)
        problems = price_problems(price, spec) if price is not None else []
        if problems:
            fix = (
                "Unarchive it in the Stripe Dashboard, or clear its lookup key, then run this again."
                if problems == ["is archived"]
                else "Stripe prices can't be edited: clear that price's lookup key in the Stripe Dashboard "
                "(and archive it if nothing uses it), then run this again to create the right one."
            )
            raise SetupError(
                f"The Stripe price {price.get('id')} (lookup key {spec.lookup_key}) {join(problems)}; "
                f"HomeLink charges {money(spec.dollars * 100)} CAD a {spec.interval}. Nothing was changed. {fix}"
            )

    webhook_url = f"{base_url}{WEBHOOK_PATH}"
    endpoint, missing_events = None, []
    if not local:
        matches = [e for e in list_all(stripe, "/webhook_endpoints") if e.get("url") == webhook_url]
        if matches:
            endpoint = min(matches, key=lambda e: len(endpoint_problems(e)))
            missing_events = [event for event in WEBHOOK_EVENTS if event not in _sent_events(endpoint)]
            if len(matches) > 1:
                say(
                    f"Note: {len(matches)} webhook endpoints send to {webhook_url}; using {endpoint.get('id')}. "
                    "Delete the others in the Stripe Dashboard."
                )
    endpoint_fixes = endpoint_problems(endpoint) if endpoint is not None else []
    tax_rate = find_tax_rate(stripe) if args.tax_rate else None

    # The plan.
    say()
    say("Plan:")
    say(f"  product {PRODUCT_ID} ({PRODUCT_NAME}): {'already there' if product else 'create'}")
    for spec in specs:
        price = prices.get(spec.lookup_key)
        state = f"{price.get('id')} already there" if price else "create"
        say(f"  price {spec.lookup_key}, {money(spec.dollars * 100)} CAD a {spec.interval}: {state}")
    if local:
        say(f"  webhook: skipped, Stripe can't reach {base_url}")
    elif endpoint is None:
        say(f"  webhook {webhook_url}: create, sending {len(WEBHOOK_EVENTS)} events")
    elif endpoint_fixes:
        say(f"  webhook {endpoint.get('id')} for {webhook_url}: update, it {join(endpoint_fixes)}")
    else:
        say(f"  webhook {endpoint.get('id')} for {webhook_url}: already there")
    if args.tax_rate:
        say(f"  tax rate HST 13% (Ontario): {tax_rate.get('id') + ' already there' if tax_rate else 'create'}")

    changes = (
        product is None
        or any(prices.get(spec.lookup_key) is None for spec in specs)
        or (not local and (endpoint is None or bool(endpoint_fixes)))
        or (args.tax_rate and tax_rate is None)
    )
    if args.dry_run:
        say()
        say("Dry run: only read from Stripe, nothing was changed." + (" Run without --dry-run to make these changes." if changes else ""))
        return 0
    if changes and not args.yes:
        say()
        try:
            answer = confirm("Set up HomeLink billing in this Stripe account? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            say("Nothing was changed.")
            return 1
    if not changes:
        say()
        say("Everything is already set up; nothing to change.")

    # 2. Product, with our own id (products accept a custom id: https://docs.stripe.com/api/products/create).
    if product is None:
        stripe.post(
            "/products",
            {"id": PRODUCT_ID, "name": PRODUCT_NAME, "description": PRODUCT_DESCRIPTION, "metadata": {"app": APP_TAG}},
        )
        done.append(f"created product {PRODUCT_ID}")
        say(f"Created product {PRODUCT_ID}.")

    # 3. Prices, found again next time by their lookup keys.
    price_ids: dict[str, str] = {}
    for spec in specs:
        price = prices.get(spec.lookup_key)
        if price is None:
            price = stripe.post(
                "/prices",
                {
                    "product": PRODUCT_ID,
                    "currency": "cad",
                    "unit_amount": spec.dollars * 100,
                    "recurring": {"interval": spec.interval},
                    "lookup_key": spec.lookup_key,
                    "nickname": spec.nickname,
                    "tax_behavior": "exclusive",
                    "metadata": {"app": APP_TAG},
                },
            )
            done.append(f"created price {price.get('id')}")
            say(f"Created price {price.get('id')} ({spec.lookup_key}).")
        price_ids[spec.env] = price.get("id")

    # 5. Tax rate (before the webhook, so nothing can fail after the one-time webhook secret arrives).
    if args.tax_rate and tax_rate is None:
        tax_rate = stripe.post("/tax_rates", HST)
        done.append(f"created tax rate {tax_rate.get('id')}")
        say(f"Created tax rate {tax_rate.get('id')} (HST 13%, Ontario).")

    # 4. Webhook endpoint, last.
    secret = None
    if not local and endpoint is None:
        created = stripe.post(
            "/webhook_endpoints",
            {
                "url": webhook_url,
                "enabled_events": list(WEBHOOK_EVENTS),
                "description": "HomeLink",
                "metadata": {"app": APP_TAG},
            },
        )
        # The signing secret comes back only now: https://docs.stripe.com/api/webhook_endpoints/object
        secret = created.get("secret")
        say(f"Created webhook endpoint {created.get('id')} for {webhook_url}.")
    elif endpoint is not None and endpoint_fixes:
        events = sorted(set(endpoint.get("enabled_events") or []) | set(WEBHOOK_EVENTS))
        if "*" in events:
            events = ["*"]
        # disabled=false turns a disabled endpoint back on: https://docs.stripe.com/api/webhook_endpoints/update
        stripe.post(f"/webhook_endpoints/{endpoint.get('id')}", {"enabled_events": events, "disabled": False})
        say(
            f"Updated webhook endpoint {endpoint.get('id')}: it now sends all {len(WEBHOOK_EVENTS)} events and is enabled. "
            "Its signing secret is unchanged."
        )

    # 6. What to set.
    say()
    if secret:
        say("Stripe shows the webhook signing secret only this once, below. Save it now.")
    say("Set these environment variables on the server, then restart it:")
    say("HOMELYNK_PAYMENTS_PROVIDER=stripe")
    for spec in specs:
        say(f"{spec.env}={price_ids[spec.env]}")
    if secret:
        say(f"HOMELYNK_STRIPE_WEBHOOK_SECRET={secret}")
    if tax_rate:
        say(f"HOMELYNK_STRIPE_TAX_RATE_ID={tax_rate.get('id')}")
    say(f"Keep HOMELYNK_STRIPE_SECRET_KEY set to the same {key[:8]} key.")
    if local:
        host = base_url.split("://", 1)[1]
        # Stripe only delivers to public https URLs; locally, the Stripe CLI forwards events:
        # https://docs.stripe.com/webhooks (test webhooks locally with the Stripe CLI).
        say(
            f"Stripe can't send webhooks to {host}. To test locally, run `stripe listen --forward-to "
            f"{host}{WEBHOOK_PATH}` and set HOMELYNK_STRIPE_WEBHOOK_SECRET to the signing secret it prints."
        )
    elif not secret:
        say(
            "HOMELYNK_STRIPE_WEBHOOK_SECRET stays as it is. Stripe returns it only when an endpoint is created; "
            "if you don't have it, reveal it on the endpoint's page in the Stripe Dashboard (Webhooks)."
        )
    say()
    # The portal needs its settings saved once per mode before sessions open:
    # https://docs.stripe.com/customer-management/integrate-customer-portal
    say("One step left, by hand: open the customer portal settings in the Stripe Dashboard and click Save:")
    say(f"  {PORTAL_SETTINGS[mode]}")
    say(
        "Until they're saved, Stripe won't open the billing portal that the plan page links to. "
        "Test mode and live mode are saved separately."
    )
    say("Then run `python manage.py check stripe` to confirm the setup.")
    return 0


# ------------------------------------------------------------------------- checks


def key_mode(key: str, *, live: bool) -> str:
    """"test" or "live" from the key's prefix. Raises SetupError for anything else."""
    if not key:
        raise SetupError("HOMELYNK_STRIPE_SECRET_KEY is empty. Set it to your Stripe secret key (sk_test_... to try things out).")
    if key.startswith(("sk_test_", "rk_test_")):
        return "test"
    if key.startswith(("sk_live_", "rk_live_")):
        if not live:
            raise SetupError(
                "HOMELYNK_STRIPE_SECRET_KEY is a live key, which takes real payments. "
                "Nothing was changed. Run this again with --live if that's what you want."
            )
        return "live"
    if key.startswith("pk_"):
        raise SetupError("HOMELYNK_STRIPE_SECRET_KEY holds a publishable key (pk_). Use the secret key (sk_) instead.")
    raise SetupError("HOMELYNK_STRIPE_SECRET_KEY doesn't look like a Stripe secret key (sk_test_, sk_live_, rk_test_ or rk_live_).")


def public_base(raw: str, mode: str) -> tuple[str, bool]:
    """The site's base URL without a trailing slash, and whether it's this computer."""
    from urllib.parse import urlsplit

    value = raw.strip().rstrip("/")
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        raise SetupError(f"--public-url needs a full address like https://homelynk.ca, not {raw!r}.")
    if parts.query or parts.fragment:
        raise SetupError("--public-url can't have a ?query or #fragment.")
    local = host in LOCAL_HOSTS
    # Only an endpoint on your own machine may use plain HTTP; a public one must use HTTPS
    # (https://docs.stripe.com/webhooks), and Stripe can't deliver to localhost at all.
    if local and mode == "live":
        raise SetupError("Live mode needs the site's public https address; Stripe can't reach localhost.")
    if parts.scheme != "https" and not local:
        raise SetupError("--public-url must start with https://. Stripe only sends webhooks to public https addresses.")
    return value, local


def price_problems(price: dict, spec: PriceSpec) -> list[str]:
    """How an existing price differs from what HomeLink charges, in plain words."""
    found = []
    if not price.get("active"):
        found.append("is archived")
    product = price.get("product")
    product_id = product.get("id") if isinstance(product, dict) else product
    if product_id != PRODUCT_ID:
        found.append(f"belongs to product {product_id}, not {PRODUCT_ID}")
    currency = str(price.get("currency") or "").lower()
    if currency != "cad":
        found.append(f"is in {currency.upper() or 'no currency'}, not CAD")
    amount = price.get("unit_amount")
    if amount != spec.dollars * 100:
        found.append(f"is {money(amount)}, not {money(spec.dollars * 100)}")
    recurring = price.get("recurring") or {}
    if not recurring:
        found.append(f"is a one-time price, not billed every {spec.interval}")
    elif recurring.get("interval") != spec.interval or (recurring.get("interval_count") or 1) != 1:
        count = recurring.get("interval_count") or 1
        every = recurring.get("interval") if count == 1 else f"{count} {recurring.get('interval')}s"
        found.append(f"bills every {every}, not every {spec.interval}")
    return found


def endpoint_problems(endpoint: dict) -> list[str]:
    found = []
    if endpoint.get("status") != "enabled":
        found.append(f"is {endpoint.get('status') or 'not enabled'}")
    missing = [event for event in WEBHOOK_EVENTS if event not in _sent_events(endpoint)]
    if missing:
        found.append(f"doesn't send {join(missing)}")
    return found


def _sent_events(endpoint: dict) -> set[str]:
    events = set(endpoint.get("enabled_events") or [])
    return set(WEBHOOK_EVENTS) if "*" in events else events


# --------------------------------------------------------------------------- reads


def find_product(stripe: StripeClient) -> dict | None:
    from stripe_client import StripeError

    try:
        return stripe.get(f"/products/{PRODUCT_ID}")
    except StripeError as exc:
        if exc.status == 404:
            return None
        raise


def find_prices(stripe: StripeClient, specs: list[PriceSpec]) -> dict[str, dict]:
    """Existing prices by lookup key, archived ones included."""
    keys = [spec.lookup_key for spec in specs]
    # lookup_keys filters the list (up to 10 keys): https://docs.stripe.com/api/prices/list
    found = {p.get("lookup_key"): p for p in list_all(stripe, "/prices", {"lookup_keys": keys})}
    missing = [key for key in keys if key not in found]
    if missing:
        # The list returns only active prices unless active=false (same page), and a lookup
        # key stays taken by an archived price, so look there too.
        for price in list_all(stripe, "/prices", {"lookup_keys": missing, "active": False}):
            found.setdefault(price.get("lookup_key"), price)
    return {key: found[key] for key in keys if key in found}


def find_tax_rate(stripe: StripeClient) -> dict | None:
    """An active 13% Ontario HST rate this command made earlier."""
    for rate in list_all(stripe, "/tax_rates", {"active": True}):
        if (
            rate.get("active", True)
            and (rate.get("metadata") or {}).get("app") == APP_TAG
            and float(rate.get("percentage") or 0) == HST["percentage"]
            and rate.get("inclusive") is False
            and str(rate.get("state") or "").upper() == HST["state"]
        ):
            return rate
    return None


def list_all(stripe: StripeClient, path: str, params: dict | None = None) -> list[dict]:
    """Every object in a Stripe list, following has_more. Pages hold at most 100:
    https://docs.stripe.com/api/webhook_endpoints/list ("Limit can range between 1 and 100")."""
    query = {**(params or {}), "limit": 100}
    items: list[dict] = []
    for _ in range(MAX_PAGES):
        page = stripe.get(path, query)
        data = page.get("data") or []
        items.extend(data)
        if not page.get("has_more") or not data:
            break
        query["starting_after"] = data[-1].get("id")
    return items


# ------------------------------------------------------------------------- wording


def account_name(account: dict) -> str:
    profile = account.get("business_profile") or {}
    dashboard = (account.get("settings") or {}).get("dashboard") or {}
    return profile.get("name") or dashboard.get("display_name") or "no business name set"


def money(cents: object) -> str:
    if not isinstance(cents, int):
        return "no fixed amount"
    return f"${cents // 100:,}" if cents % 100 == 0 else f"${cents / 100:,.2f}"


def join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def redact(text: str, key: str) -> str:
    """Hide everything after a Stripe key's sk_test_/sk_live_ prefix (Stripe error messages echo key endings)."""
    if key:
        text = text.replace(key, f"{key[:8]}...")
    return _KEY_PATTERN.sub(r"\1...", text)
