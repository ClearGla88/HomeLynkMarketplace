"""Form submissions from the public pages."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Lead, User
from notifications import notify_team, queue_email, schedule
from ratelimit import limit_by_ip
from schemas import LeadAck, LeadCreate, LeadOut
from security import require_role

router = APIRouter(prefix="/api/leads", tags=["leads"])

THANK_YOU = {
    "early_access": "We'll email you as soon as HomeLynk opens in your area.",
    "financing": "Thanks. A HomeLynk financing partner will contact you about your project.",
    "pm_consultation": "Thanks. We'll call you to talk through your project.",
    "bidding_early_access": "Thanks. We'll be in touch before bidding opens in your area.",
    "supplier_inquiry": "Thanks. We'll get back to you about placements.",
}


KIND_LABEL = {
    "early_access": "Early access",
    "financing": "Financing partner request",
    "pm_consultation": "Project management consultation",
    "bidding_early_access": "Sub-trade bidding early access",
    "supplier_inquiry": "Supplier placement inquiry",
}


@router.post(
    "",
    response_model=LeadAck,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_ip("leads", 10, 3600)],
)
def create_lead(body: LeadCreate, background: BackgroundTasks, db: Session = Depends(get_db)) -> LeadAck:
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
    db.flush()
    label = KIND_LABEL[body.kind]
    queued = [
        # They ticked the consent box asking us to contact them, so a receipt is expected.
        queue_email(
            db,
            to=lead.email,
            subject=f"HomeLynk: {label.lower()} received",
            body=f"Hi {lead.name.split()[0]},\n\n{THANK_YOU[body.kind]}\n\nIf you didn't fill in a HomeLynk form, you can ignore this email.",
            event=f"lead.{body.kind}.ack",
            reason="You're getting this because you filled in a form on HomeLynk.",
        )
    ]
    details = "\n".join(
        f"{key}: {', '.join(value) if isinstance(value, list) else value}" for key, value in (lead.details or {}).items()
    )
    queued += notify_team(
        db,
        event=f"lead.{body.kind}.team",
        subject=f"New lead: {label} from {lead.name}",
        body=f"{label}\n\nName: {lead.name}\nEmail: {lead.email}\nPhone: {lead.phone or '-'}\nTown: {lead.town or '-'}\n\n{details}",
    )
    db.commit()
    schedule(background, queued)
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
