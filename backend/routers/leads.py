"""Form submissions from the public pages."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Lead, User
from schemas import LeadAck, LeadCreate, LeadOut
from security import require_role

router = APIRouter(prefix="/api/leads", tags=["leads"])

THANK_YOU = {
    "early_access": "We'll email you as soon as HomeLink opens in your area.",
    "financing": "Thanks. A HomeLink financing partner will contact you about your project.",
    "pm_consultation": "Thanks. We'll call you to talk through your project.",
    "bidding_early_access": "Thanks. We'll be in touch before bidding opens in your area.",
    "supplier_inquiry": "Thanks. We'll get back to you about placements.",
}


@router.post("", response_model=LeadAck, status_code=status.HTTP_201_CREATED)
def create_lead(body: LeadCreate, db: Session = Depends(get_db)) -> LeadAck:
    if body.website:
        # Honeypot filled in: almost certainly a bot. Answer normally, store nothing.
        return LeadAck(message=THANK_YOU[body.kind])
    lead = Lead(
        kind=body.kind,
        name=body.name,
        email=body.email.lower(),
        phone=body.phone or None,
        town=body.town or None,
        details=body.details,
        consent=body.consent,
        marketing_opt_in=body.marketing_opt_in,
    )
    db.add(lead)
    db.commit()
    return LeadAck(message=THANK_YOU[body.kind])


@router.get("", response_model=list[LeadOut])
def list_consultation_requests(
    limit: int = Query(100, ge=1, le=500),
    user: User = Depends(require_role("pm")),
    db: Session = Depends(get_db),
) -> list[Lead]:
    """Project managers see consultation requests only."""
    return list(
        db.scalars(
            select(Lead)
            .where(Lead.kind == "pm_consultation")
            .order_by(Lead.created_at.desc(), Lead.id.desc())
            .limit(limit)
        ).all()
    )
