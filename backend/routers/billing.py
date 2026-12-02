"""Bid credits, Pro Bidder subscriptions and the Stripe webhook."""

from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

import billing
from database import SessionLocal, get_db
from models import CreditEntry, Payment, User
from notifications import schedule
from ratelimit import limit_by_user
from schemas import BillingOut, CheckoutOut, PaymentOut, SubscribeIn, TopupIn, UrlOut
from security import require_role
from settings import settings
from stripe_client import SignatureError, StripeError, verify_webhook

router = APIRouter(prefix="/api/billing", tags=["billing"])
log = logging.getLogger("homelynk.billing")

contractor = require_role("contractor")


def _billing_out(db: Session, user: User) -> dict:
    entries = db.scalars(
        select(CreditEntry).where(CreditEntry.user_id == user.id).order_by(CreditEntry.id.desc()).limit(25)
    ).all()
    payments = db.scalars(
        select(Payment)
        .where(Payment.user_id == user.id, Payment.status != "pending")
        .order_by(Payment.id.desc())
        .limit(25)
    ).all()
    return {
        "provider": settings.payments_provider,
        "credit_balance": user.credit_balance,
        "plan": user.plan,
        "plan_ends_at": user.plan_ends_at,
        "credit_packs": list(billing.CREDIT_PACKS),
        "pro_prices": billing.PRO_PRICES,
        "can_manage_billing": settings.payments_provider == "stripe" and bool(user.stripe_customer_id),
        "entries": entries,
        "payments": payments,
    }


def _own_payment(db: Session, payment_id: int, user: User) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None or payment.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that payment.")
    return payment


def _bad_gateway(exc: StripeError) -> HTTPException:
    log.warning("Stripe error: %s", exc)
    return HTTPException(status.HTTP_502_BAD_GATEWAY, f"The payment service didn't respond as expected: {exc}")


@router.get("", response_model=BillingOut)
def billing_overview(user: User = Depends(contractor), db: Session = Depends(get_db)) -> dict:
    return _billing_out(db, user)


@router.post("/topup", response_model=CheckoutOut, dependencies=[limit_by_user("checkout", 20, 3600)])
def top_up(body: TopupIn, user: User = Depends(contractor), db: Session = Depends(get_db)) -> dict:
    try:
        payment, url = billing.start_topup(db, user, body.amount)
    except billing.BillingError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    except StripeError as exc:
        db.rollback()
        raise _bad_gateway(exc) from None
    db.commit()
    return {"payment_id": payment.id, "checkout_url": url}


@router.post("/subscribe", response_model=CheckoutOut, dependencies=[limit_by_user("checkout", 20, 3600)])
def subscribe(body: SubscribeIn, user: User = Depends(contractor), db: Session = Depends(get_db)) -> dict:
    try:
        payment, url = billing.start_subscription(db, user, body.interval)
    except billing.BillingError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    except StripeError as exc:
        db.rollback()
        raise _bad_gateway(exc) from None
    db.commit()
    return {"payment_id": payment.id, "checkout_url": url}


@router.post("/cancel", response_model=BillingOut)
def cancel(user: User = Depends(contractor), db: Session = Depends(get_db)) -> dict:
    try:
        billing.cancel_subscription(db, user)
    except billing.BillingError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    except StripeError as exc:
        db.rollback()
        raise _bad_gateway(exc) from None
    db.commit()
    return _billing_out(db, user)


@router.post("/portal", response_model=UrlOut)
def billing_portal(user: User = Depends(contractor)) -> dict:
    if settings.payments_provider != "stripe" or not user.stripe_customer_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "There's no card on file to manage yet.")
    try:
        session = billing.stripe_client().create_portal_session(
            user.stripe_customer_id, f"{settings.public_url}/app/contractor/plan"
        )
    except StripeError as exc:
        raise _bad_gateway(exc) from None
    return {"url": session["url"]}


@router.get("/payments/{payment_id}", response_model=PaymentOut)
def payment_status(
    payment_id: int,
    background: BackgroundTasks,
    user: User = Depends(contractor),
    db: Session = Depends(get_db),
) -> Payment:
    payment = _own_payment(db, payment_id, user)
    if payment.status == "pending" and payment.provider == "stripe":
        try:
            queued = billing.sync_from_stripe(db, payment)
        except StripeError as exc:
            log.warning("Couldn't sync payment %s from Stripe: %s", payment.id, exc)
            queued = []
        db.commit()
        schedule(background, queued)
    return payment


@router.post("/demo/{payment_id}/complete", response_model=PaymentOut)
def demo_complete(
    payment_id: int,
    background: BackgroundTasks,
    user: User = Depends(contractor),
    db: Session = Depends(get_db),
) -> Payment:
    payment = _own_payment(db, payment_id, user)
    if payment.provider != "demo" or settings.payments_provider != "demo":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that payment.")
    if payment.status not in ("pending", "paid"):
        raise HTTPException(status.HTTP_409_CONFLICT, "This checkout has already ended.")
    queued = billing.complete_payment(db, payment)
    db.commit()
    schedule(background, queued)
    return payment


@router.post("/demo/{payment_id}/cancel", response_model=PaymentOut)
def demo_cancel(payment_id: int, user: User = Depends(contractor), db: Session = Depends(get_db)) -> Payment:
    payment = _own_payment(db, payment_id, user)
    if payment.provider != "demo":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that payment.")
    if payment.status == "pending":
        payment.status = "expired"
        db.commit()
    return payment


def _process_event(payload: bytes, signature: str) -> None:
    event = verify_webhook(payload, signature, settings.stripe_webhook_secret)
    with SessionLocal() as db:
        queued = billing.handle_stripe_event(db, event)
        db.commit()
        if queued:
            from notifications import dispatch

            dispatch([n.id for n in queued])


@router.post("/stripe/webhook", include_in_schema=False)
async def stripe_webhook(request: Request) -> dict:
    """Stripe calls this. Configure the endpoint URL and its signing secret in the Stripe dashboard."""
    if settings.payments_provider != "stripe":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    payload = await request.body()
    try:
        await run_in_threadpool(_process_event, payload, request.headers.get("stripe-signature", ""))
    except SignatureError as exc:
        log.warning("Rejected Stripe webhook: %s", exc)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid signature.") from None
    return {"received": True}
