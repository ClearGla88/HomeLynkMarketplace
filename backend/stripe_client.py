"""A small client for the Stripe REST API, plus webhook signature verification.

Only the calls HomeLynk needs: Checkout Sessions, subscription updates and the
billing portal. Requests are form-encoded with Stripe's bracket notation and sent
with an Idempotency-Key, so a retried request never creates a second checkout.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from typing import Any
from urllib.parse import urlencode

import httpx

API_BASE = "https://api.stripe.com/v1"
DEFAULT_TOLERANCE = 300  # seconds; Stripe's recommended webhook timestamp tolerance


class StripeError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class SignatureError(Exception):
    pass


def encode_form(params: dict[str, Any], prefix: str = "") -> list[tuple[str, str]]:
    """Flatten nested dicts and lists into Stripe's form keys: line_items[0][price_data][currency]."""
    pairs: list[tuple[str, str]] = []
    for key, value in params.items():
        name = f"{prefix}[{key}]" if prefix else str(key)
        if value is None:
            continue
        if isinstance(value, dict):
            pairs.extend(encode_form(value, name))
        elif isinstance(value, (list, tuple)):
            for index, item in enumerate(value):
                item_name = f"{name}[{index}]"
                if isinstance(item, dict):
                    pairs.extend(encode_form(item, item_name))
                else:
                    pairs.append((item_name, _scalar(item)))
        else:
            pairs.append((name, _scalar(value)))
    return pairs


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


class StripeClient:
    def __init__(self, secret_key: str, transport: httpx.BaseTransport | None = None, timeout: float = 30) -> None:
        if not secret_key:
            raise StripeError("Stripe is not configured: set HOMELYNK_STRIPE_SECRET_KEY.")
        self._headers = {"Authorization": f"Bearer {secret_key}"}
        self._transport = transport
        self._timeout = timeout

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        # A client per request, closed before returning: billing builds a StripeClient for every
        # call, so a client kept open left a connection to Stripe behind each time.
        with httpx.Client(
            base_url=API_BASE, headers=self._headers, timeout=self._timeout, transport=self._transport
        ) as client:
            return client.request(method, path, **kwargs)

    def _handle(self, response: httpx.Response) -> dict:
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code >= 400:
            message = (data.get("error") or {}).get("message") or f"Stripe request failed ({response.status_code})."
            raise StripeError(message, response.status_code)
        return data

    def post(self, path: str, params: dict[str, Any], idempotency_key: str | None = None) -> dict:
        headers = {
            "Idempotency-Key": idempotency_key or str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded",
        }
        try:
            response = self._request("POST", path, content=urlencode(encode_form(params)), headers=headers)
        except httpx.HTTPError as exc:
            raise StripeError(f"Couldn't reach Stripe: {exc}") from exc
        return self._handle(response)

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        """GET with optional query parameters, encoded like form bodies: lookup_keys[0]=..."""
        try:
            response = self._request("GET", path, params=encode_form(params) if params else None)
        except httpx.HTTPError as exc:
            raise StripeError(f"Couldn't reach Stripe: {exc}") from exc
        return self._handle(response)

    def create_checkout_session(self, params: dict[str, Any], idempotency_key: str) -> dict:
        return self.post("/checkout/sessions", params, idempotency_key)

    def retrieve_checkout_session(self, session_id: str) -> dict:
        return self.get(f"/checkout/sessions/{session_id}")

    def cancel_subscription_at_period_end(self, subscription_id: str) -> dict:
        return self.post(f"/subscriptions/{subscription_id}", {"cancel_at_period_end": True})

    def create_portal_session(self, customer_id: str, return_url: str) -> dict:
        return self.post("/billing_portal/sessions", {"customer": customer_id, "return_url": return_url})


def verify_webhook(
    payload: bytes,
    signature_header: str,
    secret: str,
    tolerance: int = DEFAULT_TOLERANCE,
    now: float | None = None,
) -> dict:
    """Check a Stripe-Signature header and return the parsed event.

    The header looks like ``t=1700000000,v1=<hex>,v1=<hex>``; the signature is
    HMAC-SHA256 of ``"{t}.{raw body}"`` keyed with the endpoint's signing secret.
    """
    if not secret:
        raise SignatureError("Webhook secret is not configured.")
    timestamp = None
    signatures: list[str] = []
    for part in (signature_header or "").split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)
    if not timestamp or not signatures:
        raise SignatureError("Missing timestamp or signature.")
    try:
        sent_at = int(timestamp)
    except ValueError as exc:
        raise SignatureError("Bad timestamp.") from exc
    current = time.time() if now is None else now
    if abs(current - sent_at) > tolerance:
        raise SignatureError("Timestamp outside the tolerance window.")
    expected = hmac.new(secret.encode("utf-8"), f"{sent_at}.".encode("utf-8") + payload, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, signature) for signature in signatures):
        raise SignatureError("Signature mismatch.")
    try:
        return json.loads(payload)
    except ValueError as exc:
        raise SignatureError("Body is not JSON.") from exc


def sign_payload(payload: bytes, secret: str, timestamp: int | None = None) -> str:
    """Build a Stripe-Signature header (tests and local webhook replays)."""
    timestamp = int(time.time()) if timestamp is None else timestamp
    signature = hmac.new(secret.encode("utf-8"), f"{timestamp}.".encode("utf-8") + payload, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={signature}"
