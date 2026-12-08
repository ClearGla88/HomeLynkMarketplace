"""Homeowner projects, trade packages and contractor matching."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

import billing
import pricing
from database import get_db
from models import Match, Notification, Project, User
from notifications import notify_user, schedule
from ratelimit import limit_by_user
from schemas import InterestIn, MatchSummary, ProjectCreate, ProjectOut, ProjectUpdate, TradeKey
from security import get_current_user, require_role
from serializers import current_matches, match_summary, project_out
from settings import settings

router = APIRouter(prefix="/api/projects", tags=["projects"])

MAX_INVITES = 5
MAX_CHOSEN = 3

_LOAD = (
    joinedload(Project.owner),
    selectinload(Project.matches).joinedload(Match.contractor),
    selectinload(Project.bids),
)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that project.")


def _load(db: Session, project_id: int) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id).options(*_LOAD))
    if project is None:
        raise _not_found()
    return project


def _normalize_town(town: str) -> str:
    return town.split("(")[0].strip().lower()


def _can_view(project: Project, user: User) -> bool:
    if project.owner_id == user.id:
        return True
    if user.role != "contractor":
        return False
    if project.kind == "trade_package":
        if project.status == "open" and project.price_check == "passed":
            return True
        return any(b.bidder_id == user.id for b in project.bids)
    return any(m.contractor_id == user.id and m.status != "declined" for m in project.matches)


def _owned_homeowner_project(db: Session, project_id: int, user: User) -> Project:
    project = _load(db, project_id)
    if project.owner_id != user.id or project.kind != "homeowner":
        raise _not_found()
    return project


def _default_title(body: ProjectCreate) -> str:
    label = pricing.PROJECT_TYPES[body.project_type].label if body.project_type else "Project"
    if body.size_sqft and body.project_type != "windows_doors":
        return f"{label}, {body.size_sqft:,} sq ft"
    return label


def invite_contractors(db: Session, project: Project) -> list[User]:
    """Invite up to five verified general contractors who do this work in this town."""
    existing = {m.contractor_id for m in project.matches}
    slots = MAX_INVITES - len(current_matches(project.matches))
    if slots <= 0 or project.kind != "homeowner":
        return []
    town = _normalize_town(project.town)
    candidates = db.scalars(
        select(User).where(
            User.role == "contractor",
            User.trade == "general",
            User.is_active.is_(True),
            User.id != project.owner_id,
        )
    ).all()
    qualified = [
        c
        for c in candidates
        if c.id not in existing
        and {"business", "insurance"} <= set(c.active_badges())
        and project.project_type in (c.specialties or [])
        and any(_normalize_town(t) == town for t in (c.service_area or []))
    ]
    qualified.sort(key=lambda c: (-len(c.active_badges()), -(c.case_studies or 0), -(c.years_in_business or 0), c.id))
    chosen = qualified[:slots]
    for contractor in chosen:
        project.matches.append(Match(contractor=contractor, status="invited"))
    return chosen


def _money(value: int | None) -> str:
    return f"${value:,}" if value is not None else "open"


def _budget_text(project: Project) -> str:
    if project.budget_low is None and project.budget_high is None:
        return "budget not set"
    if project.budget_high is None:
        return f"budget over {_money(project.budget_low)}"
    return f"budget {_money(project.budget_low)}–{_money(project.budget_high)}"


def notify_invited(db: Session, project: Project, contractors: list[User]) -> list[Notification]:
    label = (pricing.PROJECT_TYPES[project.project_type].label if project.project_type else "renovation").lower()
    queued: list[Notification] = []
    for contractor in contractors:
        queued += notify_user(
            db,
            contractor,
            event="lead.invited",
            subject=f"New homeowner lead: {project.title} in {project.town}",
            body=(
                f"A homeowner in {project.town} posted a {label} project ({_budget_text(project)}). It matches your "
                "work and service area. Showing interest is free, and the homeowner picks up to three contractors to talk to."
            ),
            sms=f"New lead: {project.title} in {project.town}.",
            path="/app/contractor/leads",
        )
    return queued


def _apply_price_check(project: Project) -> None:
    if project.flagged_by:
        project.price_check = "held"
        project.price_check_note = "Held for review after a sub-trade flagged the price range."
        if project.status in ("open", "held"):
            project.status = "held"
        return
    passed, note = pricing.fair_price_check(project.trade or "other", project.size_sqft, project.price_low, project.price_high)
    project.price_check = "passed" if passed else "held"
    project.price_check_note = note
    if project.status in ("open", "held"):
        project.status = "open" if passed else "held"


@router.get("", response_model=list[ProjectOut])
def list_projects(
    scope: Literal["mine", "board", "leads"] = "mine",
    trade: TradeKey | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    if scope != "mine" and user.role != "contractor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only contractor accounts can see the bid board and leads.")

    query = select(Project).options(*_LOAD)
    if scope == "mine":
        query = query.where(Project.owner_id == user.id)
    elif scope == "board":
        query = query.where(
            Project.kind == "trade_package",
            Project.status == "open",
            Project.price_check == "passed",
            Project.owner_id != user.id,
        )
        if trade:
            query = query.where(Project.trade == trade)
    else:
        query = query.join(Match, Match.project_id == Project.id).where(
            Match.contractor_id == user.id,
            Match.status.in_(("invited", "interested", "chosen")),
            Project.kind == "homeowner",
            Project.status == "open",
        )
    projects = db.scalars(query.order_by(Project.created_at.desc(), Project.id.desc())).unique().all()
    return [project_out(p, user) for p in projects]


@router.post(
    "",
    response_model=ProjectOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_user("post-project", 30, 3600)],
)
def create_project(
    body: ProjectCreate,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if body.kind == "homeowner" and user.role != "homeowner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only homeowner accounts can post renovation projects.")
    if body.kind == "trade_package" and user.role != "contractor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only contractor accounts can post trade packages.")

    project = Project(
        owner=user,
        kind=body.kind,
        title=body.title or _default_title(body),
        project_type=body.project_type,
        trade=body.trade,
        size_sqft=body.size_sqft,
        town=body.town,
        description=body.description,
        budget_low=body.budget_low,
        budget_high=body.budget_high,
        price_low=body.price_low,
        price_high=body.price_high,
        timeline=body.timeline,
        status="open",
        flagged_by=[],
    )
    if project.kind == "trade_package":
        _apply_price_check(project)
    db.add(project)
    db.flush()
    queued: list[Notification] = []
    if project.kind == "homeowner":
        queued = notify_invited(db, project, invite_contractors(db, project))
    db.commit()
    schedule(background, queued)
    return project_out(_load(db, project.id), user)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    project = _load(db, project_id)
    if not _can_view(project, user):
        raise _not_found()
    return project_out(project, user)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    body: ProjectUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _load(db, project_id)
    if project.owner_id != user.id:
        if _can_view(project, user):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the person who posted this can change it.")
        raise _not_found()

    data = body.model_dump(exclude_unset=True)
    if project.kind == "homeowner" and {"price_low", "price_high"} & data.keys():
        raise HTTPException(422, "Homeowner projects use a budget, not a price range.")
    if project.kind == "trade_package" and {"budget_low", "budget_high"} & data.keys():
        raise HTTPException(422, "Trade packages use a price range, not a budget.")
    if project.kind == "trade_package" and any(field in data and data[field] is None for field in ("price_low", "price_high")):
        raise HTTPException(422, "Enter the price range you expect to pay.")
    if project.status == "awarded":
        raise HTTPException(status.HTTP_409_CONFLICT, "This package has been awarded and can't be changed.")

    new_status = data.pop("status", None)
    if project.kind == "trade_package" and project.flagged_by and project.status == "held" and new_status == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This flagged package must be reviewed before it can be closed.")
    for field, value in data.items():
        if value is None and field in ("title", "town", "description"):
            continue
        setattr(project, field, value)

    for low, high in (("budget_low", "budget_high"), ("price_low", "price_high")):
        lo, hi = getattr(project, low), getattr(project, high)
        if lo is not None and hi is not None and hi < lo:
            raise HTTPException(422, "The top of the range must be at least the bottom.")

    if new_status == "closed":
        project.status = "closed"
    elif new_status == "open":
        project.status = "open"
    if project.kind == "trade_package" and (new_status == "open" or {"price_low", "price_high", "size_sqft"} & data.keys()):
        _apply_price_check(project)

    db.commit()
    return project_out(_load(db, project.id), user)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _load(db, project_id)
    if project.owner_id != user.id:
        raise _not_found()
    if project.kind == "trade_package" and project.flagged_by and project.status == "held":
        raise HTTPException(status.HTTP_409_CONFLICT, "This flagged package must be reviewed before it can be removed.")
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------- matching


@router.get("/{project_id}/match", response_model=MatchSummary)
def get_matches(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return match_summary(_owned_homeowner_project(db, project_id, user))


@router.post("/{project_id}/match", response_model=MatchSummary)
def run_matching(
    project_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _owned_homeowner_project(db, project_id, user)
    if project.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Re-open the project to match more contractors.")
    queued = notify_invited(db, project, invite_contractors(db, project))
    db.commit()
    schedule(background, queued)
    return match_summary(_load(db, project.id))


@router.post("/{project_id}/match/interest", response_model=ProjectOut)
def show_interest(
    project_id: int,
    background: BackgroundTasks,
    body: InterestIn | None = Body(default=None),
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> dict:
    project = _load(db, project_id)
    match = next((m for m in project.matches if m.contractor_id == user.id), None)
    if project.kind != "homeowner" or match is None or match.status == "declined":
        raise _not_found()
    if not {"business", "insurance"} <= set(user.active_badges()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Current business and insurance verification is required to show interest.")
    if project.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This project isn't taking new interest.")
    if match.status == "invited":
        fee = settings.homeowner_lead_fee
        if fee is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Homeowner lead pricing isn't available yet. Please try again later.")
        expected = body.expected_fee if body else None
        if (fee > 0 and expected != fee) or (expected is not None and expected != fee):
            raise HTTPException(status.HTTP_409_CONFLICT, "The lead fee changed. Refresh the page and review it before showing interest.")
        match.status = "interested"
        match.message = body.message if body else None
        match.lead_fee = fee
        match.lead_fee_paid = False
        company = user.company or user.name
        queued = notify_user(
            db,
            project.owner,
            event="match.interested",
            subject=f"{company} is interested in your project",
            body=(
                f"{company} wants to talk about “{project.title}”. Review their profile and choose up to three "
                "contractors. Only the ones you choose get your contact details."
            ),
            path="/app/homeowner",
        )
        db.commit()
        schedule(background, queued)
    return project_out(_load(db, project.id), user)


def _charge_lead(db: Session, match: Match) -> None:
    if match.lead_fee_paid:
        return
    if match.lead_fee:
        billing.apply_credit(
            db, match.contractor, "lead_fee", -match.lead_fee,
            f"Homeowner lead: “{match.project.title}”", match_id=match.id,
        )
    match.lead_fee_paid = True


def _chosen_notice(db: Session, project: Project, match: Match) -> list[Notification]:
    if match.lead_fee and not match.lead_fee_paid:
        return notify_user(
            db,
            match.contractor,
            event="match.chosen",
            subject=f"You've been chosen for “{project.title}”",
            body=(
                f"The homeowner chose you for a project in {project.town}. "
                f"Add credit and pay the ${match.lead_fee} lead fee to see their contact details."
            ),
            path="/app/contractor/leads",
        )
    owner = project.owner
    contact = f"Phone: {owner.phone or 'not given'}\nEmail: {owner.email}"
    return notify_user(
        db,
        match.contractor,
        event="match.chosen",
        subject=f"You've been chosen for “{project.title}”",
        body=(
            f"{owner.name} chose you for their project in {project.town}. Here are their contact details:\n\n"
            f"{contact}\n\nGet in touch within a day if you can."
        ),
        sms=f"You've been chosen for {project.title} in {project.town}. Contact {owner.name}: {owner.phone or owner.email}.",
        path="/app/contractor/leads",
    )


@router.post("/{project_id}/match/{contractor_id}/choose", response_model=MatchSummary)
def choose_contractor(
    project_id: int,
    contractor_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    # Lock before loading matches so simultaneous choices and payments see the latest state.
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _owned_homeowner_project(db, project_id, user)
    match = next((m for m in project.matches if m.contractor_id == contractor_id), None)
    if match is None or match.status not in ("interested", "chosen"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That contractor hasn't shown interest in this project.")
    if match.status != "chosen":
        if not match.contractor.is_active or not {"business", "insurance"} <= set(match.contractor.active_badges()):
            raise HTTPException(status.HTTP_409_CONFLICT, "This contractor's verification is no longer current.")
        if sum(1 for m in project.matches if m.status == "chosen") >= MAX_CHOSEN:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "You've already chosen three contractors. Remove one to choose another."
            )
        match.status = "chosen"
        try:
            _charge_lead(db, match)
        except billing.InsufficientCredit:
            pass  # The contractor can top up and unlock the chosen lead later.
        queued = _chosen_notice(db, project, match)
        db.commit()
        schedule(background, queued)
    return match_summary(_load(db, project.id))


@router.delete("/{project_id}/match/{contractor_id}/choose", response_model=MatchSummary)
def unchoose_contractor(
    project_id: int, contractor_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _owned_homeowner_project(db, project_id, user)
    match = next((m for m in project.matches if m.contractor_id == contractor_id), None)
    if match is None or match.status not in ("interested", "chosen"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That contractor isn't on this project.")
    if match.status == "chosen":
        match.status = "interested"
        db.commit()
    return match_summary(_load(db, project.id))


@router.post("/{project_id}/match/pay", response_model=ProjectOut)
def pay_for_chosen_lead(
    project_id: int,
    background: BackgroundTasks,
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _load(db, project_id)
    match = next((m for m in project.matches if m.contractor_id == user.id), None)
    if project.kind != "homeowner" or match is None or match.status != "chosen":
        raise _not_found()
    if not match.lead_fee_paid:
        try:
            _charge_lead(db, match)
        except billing.InsufficientCredit:
            raise HTTPException(
                status.HTTP_402_PAYMENT_REQUIRED,
                f"Add credit to pay the ${match.lead_fee} lead fee and see the homeowner's contact details.",
            ) from None
        queued = _chosen_notice(db, project, match)
        db.commit()
        schedule(background, queued)
    return project_out(_load(db, project.id), user)


# ------------------------------------------------------------------ fair-price flag


@router.post("/{project_id}/flag", response_model=ProjectOut)
def flag_package(
    project_id: int,
    background: BackgroundTasks,
    user: User = Depends(require_role("contractor")),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
    project = _load(db, project_id)
    if project.kind != "trade_package" or not _can_view(project, user):
        raise _not_found()
    if project.owner_id == user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't flag your own package.")
    if project.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This package isn't open.")
    if user.id in (project.flagged_by or []):
        raise HTTPException(status.HTTP_409_CONFLICT, "You've already flagged this package.")

    project.flagged_by = [*(project.flagged_by or []), user.id]
    project.status = "held"
    project.price_check = "held"
    project.price_check_note = "Held for review after a sub-trade flagged the price range."
    queued = notify_user(
        db,
        project.owner,
        event="package.held",
        subject=f"“{project.title}” was pulled for review",
        body=(
            "A sub-trade flagged the price range, so the package is off the bid board while HomeLynk reviews it. "
            "You can update the range, but it stays on hold until the review is complete."
        ),
        path="/app/contractor/packages",
    )
    db.commit()
    schedule(background, queued)
    return project_out(_load(db, project.id), user)
