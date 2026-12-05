"""Pydantic request and response models."""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

import pricing

ProjectTypeKey = Literal["kitchen", "bathroom", "basement", "roofing", "deck", "windows_doors", "furnace_ac", "addition"]
TradeKey = Literal[
    "electrical",
    "plumbing",
    "hvac_gas",
    "framing_carpentry",
    "drywall_taping",
    "tile_flooring",
    "painting",
    "roofing",
    "concrete_excavation",
    "other",
]
ContractorTrade = Literal[
    "general",
    "electrical",
    "plumbing",
    "hvac_gas",
    "framing_carpentry",
    "drywall_taping",
    "tile_flooring",
    "painting",
    "roofing",
    "concrete_excavation",
    "other",
]
FinishKey = Literal["basic", "mid", "high"]
RegionKey = Literal["barrie", "simcoe-county"]
Role = Literal["homeowner", "contractor", "supplier", "pm", "admin"]
# Anyone can sign up as one of these. Project managers and admins are HomeLynk staff,
# created by an admin (or `python manage.py create-admin`).
SignupRole = Literal["homeowner", "contractor", "supplier"]
StaffRole = Literal["pm", "admin"]
Badge = Literal["business", "insurance", "licence", "wsib", "reviews"]
LeadKind = Literal["early_access", "financing", "pm_consultation", "bidding_early_access", "supplier_inquiry", "contact"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
OptText40 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)]
OptText80 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
OptText120 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Town = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]

_SAFE_URL = re.compile(r"^(https?://[^\s<>\"']+|/uploads/[A-Za-z0-9._-]+)$")


def _check_url(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if len(value) > 500 or not _SAFE_URL.match(value):
        raise ValueError("Use a full web address starting with http:// or https://.")
    return value


SafeUrl = Annotated[str | None, AfterValidator(_check_url)]


# --------------------------------------------------------------------------- auth


class SignupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: Name
    role: SignupRole
    company: OptText120 | None = None
    phone: OptText40 | None = None
    town: OptText80 | None = None
    trade: ContractorTrade | None = None
    marketing_opt_in: bool = False


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: str
    company: str | None
    phone: str | None
    town: str | None
    trade: str | None
    specialties: list[str]
    service_area: list[str]
    years_in_business: int | None
    case_studies: int | None
    reply_time: str | None
    badges: list[str]
    insurance_expires_on: date | None
    wsib_expires_on: date | None
    licence_expires_on: date | None
    plan: str
    plan_ends_at: datetime | None
    credit_balance: int
    notify_email: bool
    notify_sms: bool
    marketing_opt_in: bool
    marketing_consent_at: datetime | None
    is_sample: bool
    initials: str


class SessionOut(BaseModel):
    """Browser login: the session lives in an httpOnly cookie; echo csrf_token in X-CSRF-Token."""

    user: UserOut
    csrf_token: str


class TokenOut(BaseModel):
    """API-client login: send access_token as `Authorization: Bearer <token>`."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CurrentSessionOut(BaseModel):
    """Who is signed in, if anyone. Answers 200 either way so the page load stays quiet."""

    user: UserOut | None


class CsrfOut(BaseModel):
    csrf_token: str


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10, max_length=2000)
    password: str = Field(min_length=8, max_length=128)


class MessageOut(BaseModel):
    message: str


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    company: OptText120 | None = None
    phone: OptText40 | None = None
    town: OptText80 | None = None
    notify_email: bool | None = None
    notify_sms: bool | None = None
    marketing_opt_in: bool | None = None
    specialties: list[ProjectTypeKey] | None = Field(default=None, max_length=8)
    service_area: list[OptText80] | None = Field(default=None, max_length=25)
    years_in_business: int | None = Field(default=None, ge=0, le=100)
    reply_time: OptText40 | None = None


# ----------------------------------------------------------------------- projects


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["homeowner", "trade_package"] = "homeowner"
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    project_type: ProjectTypeKey | None = None
    trade: TradeKey | None = None
    size_sqft: int | None = Field(default=None, ge=1, le=100_000)
    town: Town
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    budget_low: int | None = Field(default=None, ge=0, le=10_000_000)
    budget_high: int | None = Field(default=None, ge=0, le=10_000_000)
    price_low: int | None = Field(default=None, ge=1, le=10_000_000)
    price_high: int | None = Field(default=None, ge=1, le=10_000_000)
    timeline: OptText80 | None = None

    @model_validator(mode="after")
    def _check_kind(self) -> ProjectCreate:
        if self.kind == "homeowner":
            if not self.project_type:
                raise ValueError("Choose what kind of project this is.")
            self.trade = None
            self.price_low = self.price_high = None
        else:
            if not self.trade:
                raise ValueError("Choose the trade for this package.")
            if self.price_low is None or self.price_high is None:
                raise ValueError("Enter the price range you expect to pay.")
            if not self.title:
                raise ValueError("Give the package a short title.")
            self.budget_low = self.budget_high = None
        if self.budget_low is not None and self.budget_high is not None and self.budget_high < self.budget_low:
            raise ValueError("The top of the budget must be at least the bottom.")
        if self.price_low is not None and self.price_high is not None and self.price_high < self.price_low:
            raise ValueError("The high end of the range must be at least the low end.")
        return self


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=160)] | None = None
    size_sqft: int | None = Field(default=None, ge=1, le=100_000)
    town: Town | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = None
    budget_low: int | None = Field(default=None, ge=0, le=10_000_000)
    budget_high: int | None = Field(default=None, ge=0, le=10_000_000)
    price_low: int | None = Field(default=None, ge=1, le=10_000_000)
    price_high: int | None = Field(default=None, ge=1, le=10_000_000)
    timeline: OptText80 | None = None
    status: Literal["open", "closed"] | None = None


class OwnerSummary(BaseModel):
    id: int
    name: str
    company: str | None
    initials: str
    is_sample: bool


class ContractorCard(BaseModel):
    id: int
    name: str
    company: str | None
    initials: str
    trade: str | None
    town: str | None
    years_in_business: int | None
    case_studies: int | None
    reply_time: str | None
    badges: list[str]
    is_sample: bool
    match_status: str | None = None
    phone: str | None = None
    email: str | None = None


class ContactInfo(BaseModel):
    name: str
    phone: str | None
    email: str
    town: str | None


class BidBrief(BaseModel):
    id: int
    amount: int
    fee: int
    status: str
    message: str
    created_at: datetime


class ProjectOut(BaseModel):
    id: int
    kind: str
    title: str
    project_type: str | None
    project_label: str | None
    trade: str | None
    trade_label: str | None
    size_sqft: int | None
    town: str
    description: str
    budget_low: int | None
    budget_high: int | None
    price_low: int | None
    price_high: int | None
    timeline: str | None
    status: str
    price_check: str | None
    price_check_note: str | None
    created_at: datetime
    owner: OwnerSummary
    is_owner: bool
    invited_count: int
    interested_count: int
    chosen_count: int
    bid_count: int
    flag_count: int
    contract_value: float | None
    bid_fee: int | None
    my_match_status: str | None
    homeowner_lead_fee: int | None
    homeowner_lead_fee_paid: bool | None
    my_bid: BidBrief | None
    my_flagged: bool
    homeowner_contact: ContactInfo | None


class MatchSummary(BaseModel):
    project_id: int
    invited: int
    interested: int
    chosen: int
    max_chosen: int
    contractors: list[ContractorCard]


class InterestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    expected_fee: int | None = Field(default=None, ge=0, le=10_000)


# --------------------------------------------------------------------------- bids


class BidCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: int
    amount: int = Field(ge=1, le=10_000_000)
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class ProjectBrief(BaseModel):
    id: int
    title: str
    trade: str | None
    trade_label: str | None
    town: str
    price_low: int | None
    price_high: int | None
    status: str
    owner_company: str | None
    owner_is_sample: bool


class BidOut(BaseModel):
    id: int
    project_id: int
    amount: int
    message: str
    fee: int
    status: str
    created_at: datetime
    bidder: ContractorCard | None = None
    project: ProjectBrief | None = None


class BidFeeOut(BaseModel):
    contract_value: float
    plan: str
    fee: int


# ----------------------------------------------------------------------- products


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    project_type: ProjectTypeKey | None = None
    project_types: list[ProjectTypeKey] = Field(default_factory=list, max_length=8)
    offer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    link_url: SafeUrl = None
    photo_url: SafeUrl = None
    logo_url: SafeUrl = None

    @model_validator(mode="after")
    def _project_types(self) -> ProductCreate:
        self.project_types = list(dict.fromkeys(self.project_types))
        if not self.project_types and self.project_type:
            self.project_types = [self.project_type]
        if not self.project_types:
            raise ValueError("Choose at least one project type.")
        if self.project_type and self.project_type not in self.project_types:
            raise ValueError("The primary project type must be among the selected types.")
        self.project_type = self.project_types[0]
        return self


class ProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)] | None = None
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)] | None = None
    offer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    link_url: SafeUrl = None
    photo_url: SafeUrl = None
    logo_url: SafeUrl = None
    status: Literal["showing", "paused"] | None = None
    project_types: list[ProjectTypeKey] | None = Field(default=None, min_length=1, max_length=8)


class SupplierSummary(BaseModel):
    id: int
    company: str | None
    name: str
    initials: str
    is_sample: bool


class ProductOut(BaseModel):
    id: int
    name: str
    category: str
    project_type: str
    project_types: list[str]
    offer: str
    link_url: str | None
    photo_url: str | None
    logo_url: str | None
    status: str
    impressions: int | None = None
    clicks: int | None = None
    created_at: datetime
    supplier: SupplierSummary


# -------------------------------------------------------------------------- leads


class LeadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: LeadKind
    name: Name
    email: EmailStr
    phone: OptText40 | None = None
    town: OptText80 | None = None
    details: dict[str, str | int | float | bool | list[str] | None] = Field(default_factory=dict)
    consent: bool
    marketing_opt_in: bool = False
    website: str | None = None  # honeypot: real visitors never see or fill this field

    @field_validator("consent")
    @classmethod
    def _must_consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Please tick the box so we can contact you.")
        return value

    @field_validator("details")
    @classmethod
    def _limit_details(cls, value: dict) -> dict:
        if len(value) > 30 or len(json.dumps(value)) > 6000:
            raise ValueError("That's more detail than this form accepts.")
        return value


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    name: str
    email: str
    phone: str | None
    town: str | None
    details: dict
    consent: bool
    marketing_opt_in: bool
    marketing_consent_at: datetime | None
    marketing_consent_version: str | None
    marketing_unsubscribed_at: datetime | None
    created_at: datetime


class LeadAck(BaseModel):
    ok: bool = True
    message: str


# -------------------------------------------------------------------------- tools


class EstimateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_type: ProjectTypeKey
    sqft: int = Field(ge=1, le=100_000)
    finish: FinishKey
    region: RegionKey = "barrie"
    extras: list[str] = Field(default_factory=list, max_length=10)
    contingency_pct: float = Field(default=pricing.DEFAULT_CONTINGENCY_PCT, ge=0, le=30)
    include_hst: bool = True
    budget: float | None = Field(default=None, ge=0, le=100_000_000)
    rate: float = Field(default=pricing.DEFAULT_RATE_PCT, ge=0, le=30)
    years: int = Field(default=pricing.DEFAULT_TERM_YEARS, ge=1, le=30)

    @model_validator(mode="after")
    def _check(self) -> EstimateIn:
        p = pricing.PROJECT_TYPES[self.project_type]
        if self.sqft > p.max_size:
            raise ValueError(f"{p.size_label} can be at most {p.max_size:,}.")
        unknown = [e for e in self.extras if e not in p.extras]
        if unknown:
            raise ValueError(f"Unknown option for {p.label.lower()}: {', '.join(unknown)}.")
        self.extras = list(dict.fromkeys(self.extras))
        return self


class EstimateLine(BaseModel):
    label: str
    low: int
    high: int


class EstimateOut(BaseModel):
    project_type: str
    project_label: str
    sqft: int
    unit: str
    finish: str
    finish_label: str
    region: str
    low: int
    high: int
    midpoint: float
    monthly: float
    financed_amount: float
    rate: float
    years: int
    budget: float | None
    budget_status: str | None
    shortfall: float | None
    contingency_pct: float
    include_hst: bool
    subtotal_low: int
    subtotal_high: int
    breakdown: list[EstimateLine]
    pm_fee_low: int
    pm_fee_high: int
    pm_minimum_project: int


class FinancingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: float = Field(gt=0, le=10_000_000)
    rate: float = Field(ge=0, le=30)
    years: int = Field(ge=1, le=40)


class FinancingOut(BaseModel):
    amount: float
    rate: float
    years: int
    months: int
    monthly: float
    total_cost: float
    total_interest: float


class PMFeeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cost: float = Field(ge=0, le=100_000_000)


class PMFeeOut(BaseModel):
    cost: float
    first_bracket: int
    first_rate: float
    rest_rate: float
    first_bracket_fee: float
    rest_amount: float
    rest_fee: float
    fee: float
    effective_rate: float
    eligible: bool
    minimum_project: int


class UploadOut(BaseModel):
    url: str


# ------------------------------------------------------------------------ billing


class TopupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Literal[50, 100, 250]


class SubscribeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interval: Literal["month", "year"]


class CheckoutOut(BaseModel):
    payment_id: int
    checkout_url: str


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    provider: str
    status: str
    description: str
    amount_cents: int
    tax_cents: int
    currency: str
    credits: int
    plan_interval: str | None
    created_at: datetime
    completed_at: datetime | None


class CreditEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    amount: int
    balance_after: int
    note: str
    created_at: datetime


class BillingOut(BaseModel):
    provider: str
    credit_balance: int
    plan: str
    plan_ends_at: datetime | None
    credit_packs: list[int]
    pro_prices: dict[str, int]
    can_manage_billing: bool
    entries: list[CreditEntryOut]
    payments: list[PaymentOut]


class UrlOut(BaseModel):
    url: str


# -------------------------------------------------------------------------- admin


class AdminSummary(BaseModel):
    users: dict[str, int]
    open_projects: int
    open_packages: int
    held_packages: int
    leads_last_7_days: int
    unverified_contractors: int
    failed_notifications: int
    revenue_cents_30_days: int


class AdminUserOut(BaseModel):
    id: int
    email: str
    name: str
    role: str
    company: str | None
    town: str | None
    trade: str | None
    badges: list[str]
    active_badges: list[str]
    insurance_expires_on: date | None
    wsib_expires_on: date | None
    licence_expires_on: date | None
    is_active: bool
    plan: str
    credit_balance: int
    is_sample: bool
    created_at: datetime
    last_login_at: datetime | None


class AdminUserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool | None = None
    badges: list[Badge] | None = Field(default=None, max_length=5)
    insurance_expires_on: date | None = None
    wsib_expires_on: date | None = None
    licence_expires_on: date | None = None


class StaffCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    name: Name
    role: StaffRole
    password: str = Field(min_length=12, max_length=128)


class CreditAdjustIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: int = Field(ge=-10_000, le=10_000)
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]

    @field_validator("amount")
    @classmethod
    def _non_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Enter an amount other than zero.")
        return value


class AdminPackageOut(BaseModel):
    id: int
    title: str
    trade_label: str | None
    town: str
    size_sqft: int | None
    price_low: int | None
    price_high: int | None
    status: str
    price_check: str | None
    price_check_note: str | None
    flag_count: int
    bid_count: int
    owner_company: str | None
    owner_email: str
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    channel: str
    to_address: str
    event: str
    subject: str
    status: str
    attempts: int
    error: str | None
    created_at: datetime
    sent_at: datetime | None


class AdminPaymentOut(PaymentOut):
    user_email: str | None


class AuditOut(BaseModel):
    id: int
    actor_email: str | None
    action: str
    target_type: str
    target_id: int | None
    details: dict
    created_at: datetime


# ------------------------------------------------------------------ launch checks


class CheckInfo(BaseModel):
    """One launch check (ops/checks.py) and whether its live service is set up."""

    name: str
    label: str
    description: str
    needs_target: bool
    configured: bool
    backend: str
    default_target: str | None


class CheckList(BaseModel):
    checks: list[CheckInfo]
    warnings: list[str]
    public_url: str


class CheckRun(BaseModel):
    """Where email and sms send their test. Leave it out to use your own address or phone."""

    model_config = ConfigDict(extra="forbid")

    to: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)] | None = None


class CheckResult(BaseModel):
    name: str
    status: Literal["pass", "fail", "skipped"]
    detail: str
    data: dict[str, Any]
    ran_at: datetime
