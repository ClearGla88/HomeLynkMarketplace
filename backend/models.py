"""SQLAlchemy models.

Marketplace: User, Project, Match, Bid, Product, Lead.
Operations: Notification (email/SMS outbox), Payment, CreditEntry (bid-credit ledger), AuditLog.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


ROLES = ("homeowner", "contractor", "supplier", "pm", "admin")
BADGES = ("business", "insurance", "licence", "wsib", "reviews")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('homeowner', 'contractor', 'supplier', 'pm', 'admin')", name="ck_users_role"),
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
    badges: Mapped[list[str]] = mapped_column(JSON, default=list)  # granted by an admin after checking documents
    insurance_expires_on: Mapped[date | None] = mapped_column(Date)
    wsib_expires_on: Mapped[date | None] = mapped_column(Date)
    licence_expires_on: Mapped[date | None] = mapped_column(Date)

    # Billing
    plan: Mapped[str] = mapped_column(String(20), default="pay_per_bid")
    plan_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # set when Pro is cancelled
    credit_balance: Mapped[int] = mapped_column(Integer, default=0)  # whole dollars of prepaid bid credit
    stripe_customer_id: Mapped[str | None] = mapped_column(String(64))
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64))

    # Account
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    session_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    notify_email: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    marketing_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketing_consent_version: Mapped[str | None] = mapped_column(String(40))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    projects: Mapped[list[Project]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    products: Mapped[list[Product]] = relationship(back_populates="supplier", cascade="all, delete-orphan")

    @property
    def initials(self) -> str:
        source = self.company or self.name or "?"
        words = [w for w in source.replace("&", " ").split() if w[:1].isalnum()]
        return "".join(w[0] for w in words[:2]).upper() or "?"

    def active_badges(self, today: date | None = None) -> list[str]:
        """Only show document badges with a current, recorded expiry date."""
        today = today or datetime.now(timezone.utc).date()
        badges = list(self.badges or [])
        for badge, expiry in (
            ("insurance", self.insurance_expires_on),
            ("wsib", self.wsib_expires_on),
            ("licence", self.licence_expires_on),
        ):
            if badge in badges and (expiry is None or expiry < today):
                badges.remove(badge)
        return badges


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
    lead_fee: Mapped[int | None] = mapped_column(Integer)
    lead_fee_paid: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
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
    placements: Mapped[list[ProductProjectType]] = relationship(cascade="all, delete-orphan")


class ProductProjectType(Base):
    """Project types in which a supplier product may appear."""

    __tablename__ = "product_project_types"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    project_type: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)


LEAD_KINDS = (
    "early_access",
    "financing",
    "pm_consultation",
    "bidding_early_access",
    "supplier_inquiry",
    "contact",
)


class Lead(Base):
    """A form submission from a public page."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('early_access', 'financing', 'pm_consultation', 'bidding_early_access', 'supplier_inquiry', 'contact')",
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
    marketing_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketing_consent_version: Mapped[str | None] = mapped_column(String(40))
    marketing_unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


# --------------------------------------------------------------------------- operations


class Notification(Base):
    """An email or SMS, written in the same transaction as the change that caused it (outbox)."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("channel IN ('email', 'sms')", name="ck_notifications_channel"),
        CheckConstraint("status IN ('queued', 'sent', 'failed', 'skipped')", name="ck_notifications_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    channel: Mapped[str] = mapped_column(String(10))
    to_address: Mapped[str] = mapped_column(String(255))
    event: Mapped[str] = mapped_column(String(60), index=True)
    subject: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payment(Base):
    """A checkout for bid credits or a Pro Bidder subscription."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("kind IN ('credit_topup', 'subscription')", name="ck_payments_kind"),
        CheckConstraint("provider IN ('demo', 'stripe')", name="ck_payments_provider"),
        CheckConstraint("status IN ('pending', 'paid', 'failed', 'expired', 'refunded')", name="ck_payments_status"),
        CheckConstraint("amount_cents >= 0", name="ck_payments_amount_nonnegative"),
        UniqueConstraint("provider", "provider_ref", name="uq_payments_provider_ref"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(10))
    provider_ref: Mapped[str | None] = mapped_column(String(255))  # Stripe Checkout Session id
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    description: Mapped[str] = mapped_column(String(200), default="")
    amount_cents: Mapped[int] = mapped_column(Integer)  # before tax
    tax_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="cad")
    credits: Mapped[int] = mapped_column(Integer, default=0)  # dollars of bid credit granted when paid
    plan_interval: Mapped[str | None] = mapped_column(String(10))  # month | year, for subscriptions
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User | None] = relationship()


class CreditEntry(Base):
    """One movement of bid credit. The latest balance_after equals users.credit_balance."""

    __tablename__ = "credit_entries"
    __table_args__ = (
        CheckConstraint("kind IN ('topup', 'bid_fee', 'lead_fee', 'refund', 'adjustment')", name="ck_credit_entries_kind"),
        CheckConstraint("balance_after >= 0", name="ck_credit_entries_balance_nonnegative"),
        UniqueConstraint("match_id", name="uq_credit_entries_match_id"),
        UniqueConstraint("refund_of_id", name="uq_credit_entries_refund_of_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    amount: Mapped[int] = mapped_column(Integer)  # signed, whole dollars
    balance_after: Mapped[int] = mapped_column(Integer)
    bid_id: Mapped[int | None] = mapped_column(ForeignKey("bids.id", ondelete="SET NULL"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    refund_of_id: Mapped[int | None] = mapped_column(ForeignKey("credit_entries.id", ondelete="SET NULL"))
    match_id: Mapped[int | None] = mapped_column(ForeignKey("matches.id", ondelete="SET NULL"))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AuditLog(Base):
    """Who changed what. Written for every admin action and for billing state changes."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    actor: Mapped[User | None] = relationship()
