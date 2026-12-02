"""SQLAlchemy models: User, Project, Match, Bid, Product, Lead."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


ROLES = ("homeowner", "contractor", "supplier", "pm")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('homeowner', 'contractor', 'supplier', 'pm')", name="ck_users_role"),
        CheckConstraint("plan IN ('pay_per_bid', 'pro')", name="ck_users_plan"),
        CheckConstraint("credit_balance >= 0", name="ck_users_credit_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20), index=True)
    company: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(40))
    town: Mapped[str | None] = mapped_column(String(80))

    # Contractor profile. "general" means a general contractor who takes homeowner jobs.
    trade: Mapped[str | None] = mapped_column(String(40))
    specialties: Mapped[list[str]] = mapped_column(JSON, default=list)  # project types
    service_area: Mapped[list[str]] = mapped_column(JSON, default=list)  # towns
    years_in_business: Mapped[int | None] = mapped_column(Integer)
    case_studies: Mapped[int | None] = mapped_column(Integer)
    reply_time: Mapped[str | None] = mapped_column(String(40))
    badges: Mapped[list[str]] = mapped_column(JSON, default=list)  # business, insurance, licence, wsib, reviews
    plan: Mapped[str] = mapped_column(String(20), default="pay_per_bid")
    credit_balance: Mapped[int] = mapped_column(Integer, default=0)

    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    projects: Mapped[list[Project]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    products: Mapped[list[Product]] = relationship(back_populates="supplier", cascade="all, delete-orphan")

    @property
    def initials(self) -> str:
        source = self.company or self.name or "?"
        words = [w for w in source.replace("&", " ").split() if w[:1].isalnum()]
        return "".join(w[0] for w in words[:2]).upper() or "?"


class Project(Base):
    """A homeowner renovation project, or a trade package posted by a contractor."""

    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("kind IN ('homeowner', 'trade_package')", name="ck_projects_kind"),
        CheckConstraint("status IN ('open', 'held', 'awarded', 'closed')", name="ck_projects_status"),
        CheckConstraint("budget_high IS NULL OR budget_low IS NULL OR budget_high >= budget_low", name="ck_projects_budget"),
        CheckConstraint("price_high IS NULL OR price_low IS NULL OR price_high >= price_low", name="ck_projects_price"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(160))
    project_type: Mapped[str | None] = mapped_column(String(40))
    trade: Mapped[str | None] = mapped_column(String(40))
    size_sqft: Mapped[int | None] = mapped_column(Integer)
    town: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    budget_low: Mapped[int | None] = mapped_column(Integer)
    budget_high: Mapped[int | None] = mapped_column(Integer)
    price_low: Mapped[int | None] = mapped_column(Integer)
    price_high: Mapped[int | None] = mapped_column(Integer)
    timeline: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    price_check: Mapped[str | None] = mapped_column(String(20))  # passed | held (trade packages)
    price_check_note: Mapped[str | None] = mapped_column(String(300))
    flagged_by: Mapped[list[int]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner: Mapped[User] = relationship(back_populates="projects")
    matches: Mapped[list[Match]] = relationship(back_populates="project", cascade="all, delete-orphan")
    bids: Mapped[list[Bid]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Match(Base):
    """A contractor matched to a homeowner project: invited -> interested -> chosen."""

    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("project_id", "contractor_id", name="uq_matches_project_contractor"),
        CheckConstraint("status IN ('invited', 'interested', 'chosen', 'declined')", name="ck_matches_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    contractor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="invited")
    message: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    project: Mapped[Project] = relationship(back_populates="matches")
    contractor: Mapped[User] = relationship()


class Bid(Base):
    __tablename__ = "bids"
    __table_args__ = (
        UniqueConstraint("project_id", "bidder_id", name="uq_bids_project_bidder"),
        CheckConstraint("status IN ('submitted', 'awarded', 'declined')", name="ck_bids_status"),
        CheckConstraint("amount > 0", name="ck_bids_amount_positive"),
        CheckConstraint("fee >= 0", name="ck_bids_fee_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    bidder_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text, default="")
    fee: Mapped[int] = mapped_column(Integer, default=0)
    fee_credited: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="submitted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped[Project] = relationship(back_populates="bids")
    bidder: Mapped[User] = relationship()


class Product(Base):
    """A supplier placement shown next to budget-planner estimates."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("status IN ('showing', 'paused')", name="ck_products_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60))
    project_type: Mapped[str] = mapped_column(String(40), index=True)
    offer: Mapped[str] = mapped_column(String(200), default="")
    link_url: Mapped[str | None] = mapped_column(String(500))
    photo_url: Mapped[str | None] = mapped_column(String(500))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="showing")
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    supplier: Mapped[User] = relationship(back_populates="products")


LEAD_KINDS = (
    "early_access",
    "financing",
    "pm_consultation",
    "bidding_early_access",
    "supplier_inquiry",
)


class Lead(Base):
    """A form submission from a public page."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('early_access', 'financing', 'pm_consultation', 'bidding_early_access', 'supplier_inquiry')",
            name="ck_leads_kind",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(40))
    town: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    consent: Mapped[bool] = mapped_column(Boolean)
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
