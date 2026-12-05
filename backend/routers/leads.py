"""Form submissions from the public pages."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Lead, User
from notifications import link, notify_team, queue_email, schedule, send_one
from ratelimit import limit_by_ip
from schemas import LeadAck, LeadCreate, LeadOut
from security import create_lead_unsubscribe_token, require_role
from settings import settings

router = APIRouter(prefix="/api/leads", tags=["leads"])

THANK_YOU = {
    "early_access": "We'll email you as soon as HomeLynk opens in your area.",
    "financing": "Thanks. We'll review your request and follow up about connecting you with a financing partner.",
    "pm_consultation": "Thanks. We'll call you to talk through your project.",
    "bidding_early_access": "Thanks. We'll be in touch before bidding opens in your area.",
    "supplier_inquiry": "Thanks. We'll get back to you about placements.",
    "contact": "Thanks. We'll get back to you about your request.",
}


KIND_LABEL = {
    "early_access": "Early access",
    "financing": "Financing partner request",
    "pm_consultation": "Project management consultation",
    "bidding_early_access": "Sub-trade bidding early access",
    "supplier_inquiry": "Supplier placement inquiry",
    "contact": "Contact request",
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
    if settings.email_backend != "smtp" or not settings.smtp_host or not settings.team_email:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "We can't send your request right now. Please try again later.",
        )
    email_signup = body.kind in ("early_access", "bidding_early_access")
    if (body.marketing_opt_in or email_signup) and not settings.mailing_address.strip():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Email updates aren't available yet.")
    lead = Lead(
        kind=body.kind,
        name=body.name,
        email=body.email.lower(),
        phone=body.phone or None,
        town=body.town or None,
        details=body.details,
        consent=body.consent,
        marketing_opt_in=body.marketing_opt_in or email_signup,
        marketing_consent_at=datetime.now(timezone.utc) if body.marketing_opt_in or email_signup else None,
        marketing_consent_version=(f"{body.kind}-2026-12" if email_signup else "form-updates-2026-12") if body.marketing_opt_in or email_signup else None,
    )
    db.add(lead)
    db.flush()
    label = KIND_LABEL[body.kind]
    details = "\n".join(
        f"{key}: {', '.join(value) if isinstance(value, list) else value}" for key, value in (lead.details or {}).items()
    )
    team = notify_team(
        db,
        event=f"lead.{body.kind}.team",
        subject=f"New lead: {label} from {lead.name}",
        body=f"{label}\n\nName: {lead.name}\nEmail: {lead.email}\nPhone: {lead.phone or '-'}\nTown: {lead.town or '-'}\n\n{details}",
    )
    db.commit()
    send_one(db, team[0])
    if team[0].status != "sent":
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Your request was saved, but we couldn't email it to our team. Please try again later.",
        )
    receipt = queue_email(
        db,
        to=lead.email,
        subject=f"HomeLynk: {label.lower()} received",
        body=f"Hi {lead.name.split()[0]},\n\n{THANK_YOU[body.kind]}\n\nIf you didn't fill in a HomeLynk form, you can ignore this email.",
        event=f"lead.{body.kind}.ack",
        reason="You're getting this because you filled in a form on HomeLynk.",
        unsubscribe=link(f"/api/notifications/unsubscribe-lead?token={create_lead_unsubscribe_token(lead.id)}")
        if body.marketing_opt_in or email_signup else None,
    )
    db.commit()
    schedule(background, [receipt])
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
