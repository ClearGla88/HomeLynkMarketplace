"""Admin console: verification, moderation, leads, payments, the outbox and launch checks.

Every change an admin makes is written to the audit log.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

import audit
import billing
from database import get_db
from models import AuditLog, Bid, CreditEntry, Lead, Notification, Payment, Project, User
from notifications import _normalize_phone, dispatch, dispatch_queued, notify_user, schedule
from ops.checks import CHECKS, configured, run_check
from pricing import TRADES
from ratelimit import limit_by_user
from schemas import (
    AdminPackageOut,
    AdminPaymentOut,
    AdminSummary,
    AdminUserOut,
    AdminUserUpdate,
    AuditOut,
    CheckList,
    CheckResult,
    CheckRun,
    CreditAdjustIn,
    LeadKind,
    LeadOut,
    NotificationOut,
    Role,
    StaffCreate,
)
from security import hash_password, require_role
from serializers import admin_user_out
from settings import settings

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require_role("admin")

BADGE_NAMES = {
    "business": "Verified Business",
    "insurance": "Verified Insurance",
    "licence": "Verified Licence",
    "wsib": "WSIB clearance",
    "reviews": "Customer Reviewed",
}


def _user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that account.")
    return user


# --------------------------------------------------------------------------- summary


@router.get("/summary", response_model=AdminSummary)
def summary(_: User = Depends(admin_only), db: Session = Depends(get_db)) -> dict:
    now = datetime.now(timezone.utc)
    by_role = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    unverified = 0
    for user in db.scalars(select(User).where(User.role == "contractor", User.is_active.is_(True))):
        if not {"business", "insurance"} <= set(user.active_badges()):
            unverified += 1
    revenue = db.scalar(
        select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(
            Payment.status == "paid", Payment.completed_at >= now - timedelta(days=30)
        )
    )
    return {
        "users": {role: int(by_role.get(role, 0)) for role in ("homeowner", "contractor", "supplier", "pm", "admin")},
        "open_projects": db.scalar(
            select(func.count()).select_from(Project).where(Project.kind == "homeowner", Project.status == "open")
        ),
        "open_packages": db.scalar(
            select(func.count()).select_from(Project).where(Project.kind == "trade_package", Project.status == "open")
        ),
        "held_packages": db.scalar(
            select(func.count()).select_from(Project).where(Project.kind == "trade_package", Project.status == "held")
        ),
        "leads_last_7_days": db.scalar(
            select(func.count()).select_from(Lead).where(Lead.created_at >= now - timedelta(days=7))
        ),
        "unverified_contractors": unverified,
        "failed_notifications": db.scalar(
            select(func.count()).select_from(Notification).where(Notification.status == "failed")
        ),
        "revenue_cents_30_days": int(revenue or 0),
    }


# ----------------------------------------------------------------------------- users


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    role: Role | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(User)
    if role:
        query = query.where(User.role == role)
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(
            or_(func.lower(User.email).like(like), func.lower(User.name).like(like), func.lower(User.company).like(like))
        )
    users = db.scalars(query.order_by(User.created_at.desc(), User.id.desc()).limit(limit).offset(offset)).all()
    return [admin_user_out(u) for u in users]


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_staff(body: StaffCreate, admin: User = Depends(admin_only), db: Session = Depends(get_db)) -> dict:
    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        name=body.name,
        role=body.role,
        company="HomeLynk",
        specialties=[],
        service_area=[],
        badges=[],
        plan="pay_per_bid",
        credit_balance=0,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists.") from None
    audit.record(db, admin, "staff.created", "user", user.id, role=user.role, email=user.email)
    db.commit()
    return admin_user_out(user)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    body: AdminUserUpdate,
    background: BackgroundTasks,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> dict:
    user = _user_or_404(db, user_id)
    data = body.model_dump(exclude_unset=True)
    changes: dict = {}
    queued = []

    if "is_active" in data and data["is_active"] is not None and data["is_active"] != user.is_active:
        if user.id == admin.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "You can't turn off your own account.")
        user.is_active = data["is_active"]
        user.session_version += 1  # signs the account out everywhere
        changes["is_active"] = user.is_active

    if "badges" in data and data["badges"] is not None:
        if user.role != "contractor":
            raise HTTPException(status.HTTP_409_CONFLICT, "Only contractors carry verification badges.")
        new = list(dict.fromkeys(data["badges"]))
        added = [b for b in new if b not in (user.badges or [])]
        removed = [b for b in (user.badges or []) if b not in new]
        for badge in added:
            field = {"insurance": "insurance_expires_on", "wsib": "wsib_expires_on", "licence": "licence_expires_on"}.get(badge)
            if field:
                expiry = data.get(field, getattr(user, field))
                if expiry is None or expiry < datetime.now(timezone.utc).date():
                    raise HTTPException(422, f"Enter a current expiry date before granting the {badge} badge.")
        user.badges = new
        changes["badges_added"] = added or None
        changes["badges_removed"] = removed or None
        if added:
            names = ", ".join(BADGE_NAMES[b] for b in added)
            queued += notify_user(
                db,
                user,
                event="verification.badge_added",
                subject="Your HomeLynk profile has a new badge",
                body=f"We checked your documents. Your profile now shows: {names}.",
                path="/app/contractor/plan",
            )

    for field in ("insurance_expires_on", "wsib_expires_on", "licence_expires_on"):
        if field in data:
            setattr(user, field, data[field])
            changes[field] = str(data[field]) if data[field] else "cleared"

    if changes:
        audit.record(db, admin, "user.updated", "user", user.id, **changes)
    db.commit()
    schedule(background, queued)
    return admin_user_out(user)


@router.post("/users/{user_id}/credits", response_model=AdminUserOut)
def adjust_credits(
    user_id: int,
    body: CreditAdjustIn,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> dict:
    user = _user_or_404(db, user_id)
    if user.role != "contractor":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only contractors have bid credit.")
    try:
        billing.apply_credit(db, user, "adjustment", body.amount, body.note, actor=admin)
    except billing.InsufficientCredit:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That would take the balance below zero.") from None
    audit.record(db, admin, "credits.adjusted", "user", user.id, amount=body.amount, note=body.note)
    db.commit()
    return admin_user_out(user)


# -------------------------------------------------------------------------- packages


def _package_out(project: Project) -> dict:
    return {
        "id": project.id,
        "title": project.title,
        "trade_label": TRADES.get(project.trade or ""),
        "town": project.town,
        "size_sqft": project.size_sqft,
        "price_low": project.price_low,
        "price_high": project.price_high,
        "status": project.status,
        "price_check": project.price_check,
        "price_check_note": project.price_check_note,
        "flag_count": len(project.flagged_by or []),
        "bid_count": len(project.bids),
        "owner_company": project.owner.company or project.owner.name,
        "owner_email": project.owner.email,
        "created_at": project.created_at,
    }


@router.get("/packages", response_model=list[AdminPackageOut])
def list_packages(
    status_filter: str = Query("held", alias="status", pattern="^(held|open|awarded|closed|all)$"),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = (
        select(Project)
        .where(Project.kind == "trade_package")
        .options(joinedload(Project.owner), selectinload(Project.bids))
        .order_by(Project.created_at.desc())
    )
    if status_filter != "all":
        query = query.where(Project.status == status_filter)
    return [_package_out(p) for p in db.scalars(query).unique().all()]


def _package_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.kind != "trade_package":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that package.")
    return project


@router.post("/packages/{project_id}/approve", response_model=AdminPackageOut)
def approve_package(
    project_id: int,
    background: BackgroundTasks,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _package_or_404(db, project_id)
    if project.status != "held":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only held packages can be approved.")
    project.status = "open"
    project.price_check = "passed"
    project.price_check_note = "Reviewed and approved by HomeLynk."
    project.flagged_by = []
    audit.record(db, admin, "package.approved", "project", project.id)
    queued = notify_user(
        db,
        project.owner,
        event="package.approved",
        subject=f"“{project.title}” is live on the bid board",
        body="We reviewed your trade package and it's back on the bid board for verified subs.",
        path="/app/contractor/packages",
    )
    db.commit()
    schedule(background, queued)
    return _package_out(project)


@router.post("/packages/{project_id}/confirm-low-price", response_model=AdminPackageOut)
def confirm_low_price(
    project_id: int,
    background: BackgroundTasks,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _package_or_404(db, project_id)
    if project.status != "held" or not project.flagged_by:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a flagged package held for review can be confirmed.")

    queued = []
    credited = 0
    fees = db.scalars(
        select(CreditEntry).where(
            CreditEntry.project_id == project.id,
            CreditEntry.kind == "bid_fee",
            CreditEntry.amount < 0,
        )
    ).all()
    refunded_ids = set(
        db.scalars(select(CreditEntry.refund_of_id).where(CreditEntry.refund_of_id.in_([entry.id for entry in fees]))).all()
    )
    ledger_bid_ids = {entry.bid_id for entry in fees if entry.bid_id is not None}
    refunds = []
    for entry in fees:
        bid = db.get(Bid, entry.bid_id) if entry.bid_id is not None else None
        if entry.id not in refunded_ids and (bid is None or not bid.fee_credited):
            bidder = db.get(User, entry.user_id)
            if bidder is None:
                raise RuntimeError(f"Bid fee {entry.id} has no associated contractor.")
            refunds.append((bidder, -entry.amount, bid, entry.id))
    for bid in project.bids:
        if bid.id not in ledger_bid_ids and bid.status == "submitted" and bid.fee > 0 and not bid.fee_credited:
            refunds.append((bid.bidder, bid.fee, bid, None))
    for bidder, amount, bid, fee_entry_id in refunds:
        billing.apply_credit(
            db, bidder, "refund", amount, f"Bid fee returned: “{project.title}” confirmed low",
            bid_id=bid.id if bid else None, project_id=project.id, refund_of_id=fee_entry_id,
        )
        if bid:
            bid.fee_credited = True
        credited += 1
        queued += notify_user(
            db,
            bidder,
            event="bid.fee_credited",
            subject=f"${amount} bid fee returned as credit",
            body=f"HomeLynk confirmed the price issue on “{project.title}”. Your ${amount} bid fee is back in your bid credit.",
            path="/app/contractor/plan",
        )
    project.price_check_note = "Low price confirmed by HomeLynk; eligible bid fees were credited."
    audit.record(db, admin, "package.low_price_confirmed", "project", project.id, bids_credited=credited)
    db.commit()
    schedule(background, queued)
    return _package_out(project)


@router.post("/packages/{project_id}/close", response_model=AdminPackageOut)
def close_package(project_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _package_or_404(db, project_id)
    if project.status == "awarded":
        raise HTTPException(status.HTTP_409_CONFLICT, "Awarded packages can't be closed.")
    project.status = "closed"
    audit.record(db, admin, "package.closed", "project", project.id)
    db.commit()
    return _package_out(project)


# ----------------------------------------------------------------------------- leads


@router.get("/leads", response_model=list[LeadOut])
def list_leads(
    kind: LeadKind | None = None,
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[Lead]:
    query = select(Lead).order_by(Lead.created_at.desc(), Lead.id.desc()).limit(limit)
    if kind:
        query = query.where(Lead.kind == kind)
    return list(db.scalars(query).all())


def _csv_safe(value) -> str:
    """Stop spreadsheet apps from running a cell as a formula (CSV injection)."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/leads.csv")
def export_leads(
    kind: LeadKind | None = None,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Response:
    query = select(Lead).order_by(Lead.created_at.desc(), Lead.id.desc())
    if kind:
        query = query.where(Lead.kind == kind)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "id", "created_at", "kind", "name", "email", "phone", "town", "consent", "marketing_opt_in",
        "marketing_consent_at", "marketing_consent_version", "marketing_unsubscribed_at", "details",
    ])
    count = 0
    for lead in db.scalars(query):
        details = "; ".join(f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in (lead.details or {}).items())
        writer.writerow(
            [
                lead.id,
                lead.created_at.isoformat(),
                lead.kind,
                _csv_safe(lead.name),
                _csv_safe(lead.email),
                _csv_safe(lead.phone),
                _csv_safe(lead.town),
                lead.consent,
                lead.marketing_opt_in,
                lead.marketing_consent_at.isoformat() if lead.marketing_consent_at else "",
                lead.marketing_consent_version or "",
                lead.marketing_unsubscribed_at.isoformat() if lead.marketing_unsubscribed_at else "",
                _csv_safe(details),
            ]
        )
        count += 1
    audit.record(db, admin, "leads.exported", "lead", None, kind=kind or "all", rows=count)
    db.commit()
    return Response(
        buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="homelynk-leads.csv"'},
    )


# --------------------------------------------------------------------------- payments


@router.get("/payments", response_model=list[AdminPaymentOut])
def list_payments(
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[dict]:
    payments = db.scalars(
        select(Payment).options(joinedload(Payment.user)).order_by(Payment.created_at.desc(), Payment.id.desc()).limit(limit)
    ).all()
    out = []
    for payment in payments:
        row = AdminPaymentOut.model_validate(
            {**{c: getattr(payment, c) for c in AdminPaymentOut.model_fields if c != "user_email"}, "user_email": payment.user.email if payment.user else None}
        )
        out.append(row.model_dump())
    return out


# ---------------------------------------------------------------------- notifications


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    status_filter: str = Query("all", alias="status", pattern="^(queued|sent|failed|skipped|all)$"),
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[Notification]:
    query = select(Notification).order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)
    if status_filter != "all":
        query = query.where(Notification.status == status_filter)
    return list(db.scalars(query).all())


@router.post("/notifications/{notification_id}/retry", response_model=NotificationOut)
def retry_notification(
    notification_id: int,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that message.")
    if notification.status == "sent":
        raise HTTPException(status.HTTP_409_CONFLICT, "That message was already sent.")
    notification.status = "queued"
    notification.error = None
    audit.record(db, admin, "notification.retried", "notification", notification.id)
    db.commit()
    dispatch([notification.id])  # send now, so the admin sees the result
    db.refresh(notification)
    return notification


@router.post("/notifications/send-queued")
def send_queued(admin: User = Depends(admin_only), db: Session = Depends(get_db)) -> dict:
    attempted = dispatch_queued()
    audit.record(db, admin, "notifications.flushed", "notification", None, attempted=attempted)
    db.commit()
    return {"attempted": attempted}


# ------------------------------------------------------------------------------ audit


@router.get("/audit", response_model=list[AuditOut])
def list_audit(
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[dict]:
    entries = db.scalars(
        select(AuditLog).options(joinedload(AuditLog.actor)).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    ).all()
    return [
        {
            "id": e.id,
            "actor_email": e.actor.email if e.actor else None,
            "action": e.action,
            "target_type": e.target_type,
            "target_id": e.target_id,
            "details": e.details or {},
            "created_at": e.created_at,
        }
        for e in entries
    ]


# ---------------------------------------------------------------------- launch checks

_EMAIL = TypeAdapter(EmailStr)


def _mobile(phone: str | None) -> str | None:
    """A Canadian or US number in +1 form, the kind HomeLynk texts, or None."""
    number = _normalize_phone(phone) if phone else None
    return number if number and number.startswith("+1") and len(number) == 12 else None


def _default_target(name: str, admin: User) -> str | None:
    if name == "email":
        return admin.email
    if name == "sms":
        return _mobile(admin.phone)
    return None


def _mask(target: str) -> str:
    """Enough of an address to recognise it in the audit log, not enough to use it."""
    if "@" in target:
        local, _, domain = target.partition("@")
        return f"{local[:1]}***@{domain}"
    return f"{target[:2]}***{target[-4:]}"


@router.get("/checks", response_model=CheckList)
def list_checks(admin: User = Depends(admin_only)) -> dict:
    checks = []
    for check in CHECKS:
        ready, backend = configured(check["name"])
        checks.append(
            {**check, "configured": ready, "backend": backend, "default_target": _default_target(check["name"], admin)}
        )
    return {"checks": checks, "warnings": settings.warnings(), "public_url": settings.public_url}


@router.post(
    "/checks/{name}", response_model=CheckResult, dependencies=[limit_by_user("launch-checks", 20, 3600)]
)
def run_launch_check(
    name: str,
    body: CheckRun | None = None,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> dict:
    """Run one check against the live service, now. Email and sms send a real message."""
    check = next((c for c in CHECKS if c["name"] == name), None)
    if check is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There's no launch check with that name.")

    target = None
    if check["needs_target"]:
        target = (body.to if body else None) or _default_target(name, admin)
        if name == "email":
            if not target:
                raise HTTPException(422, "Enter an email address to send the test email to.")
            try:
                _EMAIL.validate_python(target)
            except ValidationError:
                raise HTTPException(422, "Enter a valid email address.") from None
        elif name == "sms":
            if not target:
                raise HTTPException(422, "There's no mobile number on your account. Enter one to send the test text to.")
            target = _mobile(target)
            if target is None:
                raise HTTPException(422, "Enter a Canadian or US mobile number, like 705-555-0123.")

    ran_at = datetime.now(timezone.utc)
    try:
        result = run_check(name, to=target)
    except Exception as exc:  # noqa: BLE001 - run_check promises not to raise; keep the audit trail if it ever does
        result = {"name": name, "status": "fail", "detail": f"The check stopped with an error: {type(exc).__name__}.", "data": {}}
    audit.record(
        db, admin, "check.run", "check", None, check=name, status=result["status"], to=_mask(target) if target else None
    )
    db.commit()
    return {**result, "ran_at": ran_at}
