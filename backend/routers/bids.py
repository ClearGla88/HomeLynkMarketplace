"""Sub-trade bids on trade packages."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import billing
import pricing
from database import get_db
from models import Bid, Notification, Project, User
from notifications import notify_user, schedule
from ratelimit import limit_by_user
from schemas import BidCreate, BidFeeOut, BidOut
from security import require_role
from serializers import bid_out

router = APIRouter(prefix="/api/bids", tags=["bids"])


@router.get("/fee", response_model=BidFeeOut)
def quote_fee(
    value: float = Query(gt=0, le=100_000_000, description="Estimated contract value in CAD"),
    plan: Literal["pay_per_bid", "pro"] = "pay_per_bid",
) -> dict:
    return {"contract_value": value, "plan": plan, "fee": pricing.bid_fee(value, plan)}


@router.get("/pricing")
def bid_pricing() -> dict:
    return pricing.bid_pricing()


@router.get("", response_model=list[BidOut])
def list_bids(
    project_id: int | None = None,
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None or project.owner_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that package.")
        bids = db.scalars(
            select(Bid).where(Bid.project_id == project_id).options(joinedload(Bid.bidder)).order_by(Bid.amount, Bid.id)
        ).all()
        return [bid_out(b, include_bidder=True) for b in bids]

    bids = db.scalars(
        select(Bid)
        .where(Bid.bidder_id == user.id)
        .options(joinedload(Bid.project).joinedload(Project.owner))
        .order_by(Bid.created_at.desc(), Bid.id.desc())
    ).all()
    return [bid_out(b, include_project=True) for b in bids]


@router.post(
    "",
    response_model=BidOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_user("place-bid", 60, 3600)],
)
def place_bid(
    body: BidCreate,
    background: BackgroundTasks,
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> dict:
    project = db.scalar(select(Project).where(Project.id == body.project_id).with_for_update())
    if (
        project is None
        or project.kind != "trade_package"
        or project.status != "open"
        or project.price_check != "passed"
        or project.price_low is None
        or project.price_high is None
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That package isn't open for bids.")
    if project.owner_id == user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't bid on your own package.")
    if not {"business", "insurance"} <= set(user.active_badges()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Current business and insurance verification is required to bid.")
    if db.scalar(select(Bid.id).where(Bid.project_id == project.id, Bid.bidder_id == user.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You've already bid on this package.")

    fee = pricing.bid_fee(pricing.contract_value(project.price_low, project.price_high), user.plan)
    bid = Bid(project=project, bidder=user, amount=body.amount, message=body.message, fee=fee, status="submitted")
    db.add(bid)
    try:
        db.flush()
        if fee > 0:
            billing.apply_credit(
                db, user, "bid_fee", -fee, f"Bid fee: “{project.title}”", bid_id=bid.id, project_id=project.id
            )
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You've already bid on this package.") from None
    except billing.InsufficientCredit:
        db.rollback()
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            f"This bid costs ${fee} and your bid credit is ${user.credit_balance}. Top up in Plan & profile, or go Pro.",
        ) from None

    owner = project.owner
    bidder_name = user.company or user.name
    queued = notify_user(
        db,
        owner,
        event="bid.placed",
        subject=f"New bid on “{project.title}”",
        body=(
            f"{bidder_name} bid ${body.amount:,} on your {pricing.TRADES.get(project.trade or '', 'trade').lower()} "
            f"package. Compare bids side by side and award the job when you're ready."
        ),
        path="/app/contractor/packages",
    )
    db.commit()
    db.refresh(bid)
    schedule(background, queued)
    return bid_out(bid, include_project=True)


@router.post("/{bid_id}/award", response_model=BidOut)
def award_bid(
    bid_id: int,
    background: BackgroundTasks,
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> dict:
    project_id = db.scalar(select(Bid.project_id).where(Bid.id == bid_id))
    if project_id is not None:
        db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    bid = db.get(Bid, bid_id)
    if bid is None or bid.project.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that bid.")
    project = bid.project
    if project.status == "awarded":
        raise HTTPException(status.HTTP_409_CONFLICT, "This package has already been awarded.")
    if project.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Re-open the package before awarding it.")
    if bid.status != "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, "That bid can't be awarded.")

    bid.status = "awarded"
    queued: list[Notification] = []
    poster = user.company or user.name
    queued += notify_user(
        db,
        bid.bidder,
        event="bid.awarded",
        subject=f"You won “{project.title}”",
        body=(
            f"{poster} awarded you the job at ${bid.amount:,}. Their contact details:\n\n"
            f"Phone: {user.phone or 'not given'}\nEmail: {user.email}"
        ),
        sms=f"You won {project.title} at ${bid.amount:,}. Contact {poster}: {user.phone or user.email}.",
        path="/app/contractor/bids",
    )
    for other in project.bids:
        if other.id != bid.id and other.status == "submitted":
            other.status = "declined"
            queued += notify_user(
                db,
                other.bidder,
                event="bid.declined",
                subject=f"“{project.title}” went to another bid",
                body="Thanks for bidding. The contractor chose another sub-trade for this one. New packages show up on the bid board every week.",
                path="/app/contractor",
            )
    project.status = "awarded"
    db.commit()
    db.refresh(bid)
    schedule(background, queued)
    return bid_out(bid, include_bidder=True)


@router.delete("/{bid_id}", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_bid(bid_id: int, user: User = Depends(require_role("contractor")), db: Session = Depends(get_db)) -> Response:
    project_id = db.scalar(select(Bid.project_id).where(Bid.id == bid_id))
    if project_id is not None:
        db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    bid = db.get(Bid, bid_id)
    if bid is None or bid.bidder_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that bid.")
    if bid.status != "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only open bids can be withdrawn.")
    db.delete(bid)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
