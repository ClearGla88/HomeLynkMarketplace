"""Sub-trade bids on trade packages."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import pricing
from database import get_db
from models import Bid, Project, User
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


@router.post("", response_model=BidOut, status_code=status.HTTP_201_CREATED)
def place_bid(body: BidCreate, user: User = Depends(require_role("contractor")), db: Session = Depends(get_db)) -> dict:
    project = db.get(Project, body.project_id)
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
    if db.scalar(select(Bid.id).where(Bid.project_id == project.id, Bid.bidder_id == user.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You've already bid on this package.")

    fee = pricing.bid_fee(pricing.contract_value(project.price_low, project.price_high), user.plan)
    bid = Bid(project=project, bidder=user, amount=body.amount, message=body.message, fee=fee, status="submitted")
    db.add(bid)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You've already bid on this package.") from None
    db.refresh(bid)
    return bid_out(bid, include_project=True)


@router.post("/{bid_id}/award", response_model=BidOut)
def award_bid(bid_id: int, user: User = Depends(require_role("contractor")), db: Session = Depends(get_db)) -> dict:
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
    for other in project.bids:
        if other.id != bid.id and other.status == "submitted":
            other.status = "declined"
    project.status = "awarded"
    db.commit()
    db.refresh(bid)
    return bid_out(bid, include_bidder=True)


@router.delete("/{bid_id}", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_bid(bid_id: int, user: User = Depends(require_role("contractor")), db: Session = Depends(get_db)) -> Response:
    bid = db.get(Bid, bid_id)
    if bid is None or bid.bidder_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that bid.")
    if bid.status != "submitted":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only open bids can be withdrawn.")
    db.delete(bid)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
