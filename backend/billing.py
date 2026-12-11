"""Bid credits and Pro Bidder billing.

Sub-trades pay per bid from prepaid credit. They top up through a checkout, and
each bid deducts its fee from the balance in the same transaction that creates
the bid. Pro Bidder is a Stripe subscription.

Providers (HOMELYNK_PAYMENTS_PROVIDER):
  demo:   checkouts complete on a HomeLynk page with no card. For development.
  stripe: Stripe Checkout, confirmed by a signed webhook.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

import audit
import pricing
from models import CreditEntry, Notification, Payment, User
from notifications import notify_user
from settings import settings
from stripe_client import StripeClient

log = logging.getLogger("homelynk.billing")

CREDIT_PACKS = (50, 100, 250)
PRO_PRICES = {"month": pricing.PRO_MONTHLY, "year": pricing.PRO_YEARLY}
ACTIVE_SUBSCRIPTION = ("active", "trialing", "past_due")
ENDED_SUBSCRIPTION = ("canceled", "unpaid", "incomplete_expired")

_stripe_transport: httpx.BaseTransport | None = None  # tests swap in a mock transport


class BillingError(Exception):
    pass


class InsufficientCredit(BillingError):
    pass


def stripe_client() -> StripeClient:
    return StripeClient(settings.stripe_secret_key, transport=_stripe_transport)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- credits


def apply_credit(
    db: Session,
    user: User,
    kind: str,
    amount: int,
    note: str,
    *,
    bid_id: int | None = None,
    project_id: int | None = None,
    refund_of_id: int | None = None,
    match_id: int | None = None,
    payment_id: int | None = None,
    actor: User | None = None,
) -> CreditEntry:
    """Change a balance with one atomic UPDATE and write the ledger row.

    A debit only succeeds if the balance covers it, so two bids placed at the same
    moment can never spend the same dollars.
    """
    if amount == 0:
        raise BillingError("Credit change can't be zero.")
    statement = update(User).where(User.id == user.id).values(credit_balance=User.credit_balance + amount)
    if amount < 0:
        statement = statement.where(User.credit_balance >= -amount)
    result = db.execute(statement.execution_options(synchronize_session=False))
    if result.rowcount == 0:
        raise InsufficientCredit(f"You need {abs(amount)} dollars of bid credit for this.")
    db.refresh(user, attribute_names=["credit_balance"])
    entry = CreditEntry(
        user_id=user.id,
        kind=kind,
        amount=amount,
        balance_after=user.credit_balance,
        bid_id=bid_id,
        project_id=project_id,
        refund_of_id=refund_of_id,
        match_id=match_id,
        payment_id=payment_id,
        actor_id=actor.id if actor else None,
        note=note[:200],
    )
    db.add(entry)
    return entry


# -------------------------------------------------------------------------- checkout


def _success_url(payment: Payment) -> str:
    return f"{settings.public_url}/billing/return?payment={payment.id}"


def _cancel_url() -> str:
    return f"{settings.public_url}/app/contractor/plan?checkout=cancelled"


def _customer_fields(user: User, payment_mode: bool) -> dict:
    if user.stripe_customer_id:
        return {"customer": user.stripe_customer_id}
    fields = {"customer_email": user.email}
    if payment_mode:
        fields["customer_creation"] = "always"  # so the billing portal works later
    return fields


def _tax_rates() -> dict:
    return {"tax_rates": [settings.stripe_tax_rate_id]} if settings.stripe_tax_rate_id else {}


def _new_payment(db: Session, user: User, **fields) -> Payment:
    payment = Payment(
        user_id=user.id,
        provider=settings.payments_provider if settings.payments_provider in ("demo", "stripe") else "demo",
        status="pending",
        currency="cad",
        tax_cents=0,
        **fields,
    )
    db.add(payment)
    db.flush()
    return payment


def start_topup(db: Session, user: User, amount: int) -> tuple[Payment, str]:
    if amount not in CREDIT_PACKS:
        raise BillingError(f"Choose one of: {', '.join(f'${a}' for a in CREDIT_PACKS)}.")
    payment = _new_payment(
        db,
        user,
        kind="credit_topup",
        description=f"${amount} of HomeLynk bid credit",
        amount_cents=amount * 100,
        credits=amount,
    )
    return payment, _checkout(payment, user)


def start_subscription(db: Session, user: User, interval: str) -> tuple[Payment, str]:
    if interval not in PRO_PRICES:
        raise BillingError("Choose monthly or yearly.")
    if user.plan == "pro" and user.plan_ends_at is None:
        raise BillingError("You're already on Pro Bidder.")
    if settings.payments_provider == "stripe":
        price_id = settings.stripe_price_pro_monthly if interval == "month" else settings.stripe_price_pro_yearly
        if not price_id:
            raise BillingError("Pro Bidder isn't set up for online payment yet. Contact HomeLynk.")
    payment = _new_payment(
        db,
        user,
        kind="subscription",
        description=f"Pro Bidder, billed {'monthly' if interval == 'month' else 'yearly'}",
        amount_cents=PRO_PRICES[interval] * 100,
        credits=0,
        plan_interval=interval,
    )
    return payment, _checkout(payment, user)


def _checkout(payment: Payment, user: User) -> str:
    if payment.provider == "demo":
        payment.provider_ref = f"demo_{payment.id}_{secrets.token_hex(6)}"
        return f"{settings.public_url}/billing/checkout?payment={payment.id}"

    metadata = {"payment_id": str(payment.id), "user_id": str(user.id)}
    if payment.kind == "credit_topup":
        params = {
            "mode": "payment",
            "line_items": [
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": "cad",
                        "unit_amount": payment.amount_cents,
                        "product_data": {"name": "HomeLynk bid credit", "description": payment.description},
                    },
                    **_tax_rates(),
                }
            ],
            "payment_intent_data": {"metadata": metadata},
            **_customer_fields(user, payment_mode=True),
        }
    else:
        price_id = settings.stripe_price_pro_monthly if payment.plan_interval == "month" else settings.stripe_price_pro_yearly
        params = {
            "mode": "subscription",
            "line_items": [{"price": price_id, "quantity": 1, **_tax_rates()}],
            "subscription_data": {"metadata": metadata},
            **_customer_fields(user, payment_mode=False),
        }
    params.update(
        {
            "success_url": _success_url(payment),
            "cancel_url": _cancel_url(),
            "client_reference_id": str(payment.id),
            "metadata": metadata,
        }
    )
    session = stripe_client().create_checkout_session(params, idempotency_key=f"homelynk-checkout-{payment.id}-{secrets.token_hex(4)}")
    payment.provider_ref = session["id"]
    return session["url"]


# ------------------------------------------------------------------------ completion


def complete_payment(
    db: Session,
    payment: Payment,
    *,
    tax_cents: int | None = None,
    customer_id: str | None = None,
    subscription_id: str | None = None,
) -> list[Notification]:
    """Mark a payment paid and grant what it bought. Safe to call twice, even at the same moment."""
    # The webhook and the return page's status check often arrive together, and either may hold
    # a copy of the payment loaded before the other marked it paid. One conditional UPDATE decides
    # which of them completes it (as apply_credit does for balances); the other grants nothing.
    claimed = db.execute(
        update(Payment)
        .where(Payment.id == payment.id, Payment.status != "paid")
        .values(status="paid", completed_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    db.refresh(payment)
    if claimed.rowcount == 0:
        return []
    if tax_cents is not None:
        payment.tax_cents = int(tax_cents)
    user = db.get(User, payment.user_id) if payment.user_id else None
    if user is None:
        return []
    if customer_id and not user.stripe_customer_id:
        user.stripe_customer_id = customer_id

    if payment.kind == "credit_topup":
        apply_credit(db, user, "topup", payment.credits, f"Bought ${payment.credits} of bid credit", payment_id=payment.id)
        subject = f"Your ${payment.credits} of bid credit is ready"
        body = f"We've added ${payment.credits} to your HomeLynk bid credit. Your balance is now ${user.credit_balance}."
    else:
        user.plan = "pro"
        user.plan_ends_at = None
        if subscription_id:
            user.stripe_subscription_id = subscription_id
        subject = "You're on Pro Bidder"
        body = (
            "Pro Bidder is active. Bids on packages up to $25,000 are included, and bigger jobs are half price. "
            "You can cancel any time from Plan & profile."
        )
    audit.record(db, None, "payment.completed", "payment", payment.id, kind=payment.kind, provider=payment.provider)
    # A receipt is transactional, so it is sent even when marketing-style emails are off.
    return notify_user(
        db, user, event="billing.paid", subject=subject, body=body, path="/app/contractor/plan", required=True
    )


def cancel_subscription(db: Session, user: User) -> None:
    if user.plan != "pro":
        raise BillingError("You're not on Pro Bidder.")
    if settings.payments_provider == "stripe" and user.stripe_subscription_id:
        subscription = stripe_client().cancel_subscription_at_period_end(user.stripe_subscription_id)
        user.plan_ends_at = period_end(subscription)
    else:
        user.plan = "pay_per_bid"
        user.plan_ends_at = None
        user.stripe_subscription_id = None
    audit.record(db, user, "subscription.cancelled", "user", user.id, ends_at=str(user.plan_ends_at or "now"))


def period_end(subscription: dict) -> datetime | None:
    """When a cancelled subscription stops. The field moved between Stripe API versions."""
    stamp = subscription.get("cancel_at") or subscription.get("current_period_end")
    if not stamp:
        items = (subscription.get("items") or {}).get("data") or []
        if items:
            stamp = items[0].get("current_period_end")
    return datetime.fromtimestamp(int(stamp), tz=timezone.utc) if stamp else None


def sync_from_stripe(db: Session, payment: Payment) -> list[Notification]:
    """If the webhook hasn't arrived yet, ask Stripe directly about a pending checkout."""
    if payment.provider != "stripe" or payment.status != "pending" or not payment.provider_ref:
        return []
    session = stripe_client().retrieve_checkout_session(payment.provider_ref)
    return _apply_session(db, payment, session)


def _apply_session(db: Session, payment: Payment, session: dict) -> list[Notification]:
    if session.get("payment_status") in ("paid", "no_payment_required"):
        return complete_payment(
            db,
            payment,
            tax_cents=(session.get("total_details") or {}).get("amount_tax"),
            customer_id=session.get("customer"),
            subscription_id=session.get("subscription"),
        )
    if session.get("status") == "expired" and payment.status == "pending":
        payment.status = "expired"
    return []


# -------------------------------------------------------------------------- webhooks


def _buying_pro(db: Session, subscription: dict) -> User | None:
    """The contractor whose Pro checkout created this subscription, while that checkout is pending.

    A new subscription's update can arrive before checkout.session.completed puts it on file, and
    the checkout's metadata, which Stripe copies onto the subscription, names its payment. Any
    other subscription that isn't on file is one the contractor replaced or one that has ended.
    Stripe can deliver those events late and out of order, and acting on them would end the plan
    the contractor is paying for or give back one that has finished.
    """
    payment_id = str((subscription.get("metadata") or {}).get("payment_id") or "")
    payment = db.get(Payment, int(payment_id)) if payment_id.isdigit() else None
    if payment is None or payment.provider != "stripe" or payment.kind != "subscription" or payment.status != "pending":
        return None
    return db.get(User, payment.user_id) if payment.user_id else None


def handle_stripe_event(db: Session, event: dict) -> list[Notification]:
    kind = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}

    if kind.startswith("checkout.session."):
        payment = db.scalar(select(Payment).where(Payment.provider == "stripe", Payment.provider_ref == obj.get("id")))
        if payment is None:
            log.warning("Stripe %s for unknown checkout session %s", kind, obj.get("id"))
            return []
        if kind in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            return _apply_session(db, payment, obj)
        if kind == "checkout.session.async_payment_failed" and payment.status == "pending":
            payment.status = "failed"
        elif kind == "checkout.session.expired" and payment.status == "pending":
            payment.status = "expired"
        return []

    if kind in ("customer.subscription.updated", "customer.subscription.deleted"):
        status = obj.get("status")
        user = db.scalar(select(User).where(User.stripe_subscription_id == obj.get("id")))
        if user is None and kind == "customer.subscription.updated" and status in ACTIVE_SUBSCRIPTION:
            user = _buying_pro(db, obj)
        if user is None:
            log.warning("Stripe %s for unknown subscription %s", kind, obj.get("id"))
            return []
        if kind == "customer.subscription.deleted" or status in ENDED_SUBSCRIPTION:
            user.plan = "pay_per_bid"
            user.plan_ends_at = None
            user.stripe_subscription_id = None
            audit.record(db, None, "subscription.ended", "user", user.id, stripe_status=status)
            return notify_user(
                db,
                user,
                event="billing.subscription_ended",
                subject="Your Pro Bidder plan has ended",
                body="You're back on pay per bid. You can rejoin Pro Bidder any time from Plan & profile.",
                path="/app/contractor/plan",
            )
        if status in ACTIVE_SUBSCRIPTION:
            user.plan = "pro"
            user.stripe_subscription_id = obj.get("id")
            user.plan_ends_at = period_end(obj) if obj.get("cancel_at_period_end") else None
        return []

    return []
