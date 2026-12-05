"""Pricing tables and calculators for HomeLynk.

All amounts are Canadian dollars.

Cost ranges are installed prices (labour and materials) before contingency
and HST. They are PLANNING PLACEHOLDERS chosen so the defaults reproduce the
figures in the approved design, for example:

    basement, 900 sq ft, mid-range  ->  $57,000-$83,000 with 15% contingency + 13% HST
    $30,000 financed at 7% for 10 years  ->  about $348/month
    $40,000 financed at 7% for 10 years  ->  about $464/month
    $60,000 construction cost  ->  $7,000 project-management fee

[verify] Replace every rate marked below with sourced, dated cost data
before showing estimates to real homeowners.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

HST_RATE = 0.13  # Ontario harmonized sales tax
DEFAULT_CONTINGENCY_PCT = 15  # Aric's spec: "Cushion for surprises (default 15%)"
DEFAULT_RATE_PCT = 7.0
DEFAULT_TERM_YEARS = 10
DEFAULT_BUDGET = 40_000

FINISHES: dict[str, str] = {
    "basic": "Basic",
    "mid": "Mid-range",
    "high": "High-end",
}


@dataclass(frozen=True)
class Extra:
    label: str
    low: int
    high: int


@dataclass(frozen=True)
class ProjectPricing:
    key: str
    label: str
    summary: str
    unit: str
    size_label: str
    default_size: int
    max_size: int
    # finish -> (low, high) cost per unit, installed, before contingency and HST
    rates: dict[str, tuple[int, int]]
    finish_notes: dict[str, str]
    extras: dict[str, Extra] = field(default_factory=dict)


# [verify] All rates and add-on amounts in this table are placeholders.
PROJECT_TYPES: dict[str, ProjectPricing] = {
    "kitchen": ProjectPricing(
        key="kitchen",
        label="Kitchen",
        summary="Cabinets, counters, flooring, lighting and installation.",
        unit="sq ft",
        size_label="Kitchen size (sq ft)",
        default_size=150,
        max_size=1_500,
        rates={"basic": (115, 172), "mid": (172, 340), "high": (340, 574)},
        finish_notes={
            "basic": "Stock cabinets, laminate counters, same layout",
            "mid": "Semi-custom cabinets, quartz counters, new lighting",
            "high": "Custom cabinetry, stone and premium appliances",
        },
        extras={
            "island": Extra("Add an island", 4_000, 9_000),
            "move_plumbing": Extra("Move the sink, range or a wall", 5_000, 15_000),
        },
    ),
    "bathroom": ProjectPricing(
        key="bathroom",
        label="Bathroom",
        summary="Fixtures, tile, vanity, lighting and ventilation.",
        unit="sq ft",
        size_label="Bathroom size (sq ft)",
        default_size=50,
        max_size=600,
        rates={"basic": (239, 383), "mid": (383, 622), "high": (622, 957)},
        finish_notes={
            "basic": "Fixture and tile refresh, same layout",
            "mid": "New tub or shower, tile surround and vanity",
            "high": "Curbless shower, custom tile, heated floors",
        },
        extras={
            "move_drains": Extra("Move the toilet or shower drain", 2_500, 6_000),
            "heated_floor": Extra("Add a heated floor", 1_200, 2_800),
        },
    ),
    "basement": ProjectPricing(
        key="basement",
        label="Basement",
        summary="Framing, insulation, drywall, flooring, electrical and trim.",
        unit="sq ft",
        size_label="Area to finish (sq ft)",
        default_size=900,
        max_size=5_000,
        rates={"basic": (33, 49), "mid": (49, 71), "high": (71, 115)},
        finish_notes={
            "basic": "Drywall, vinyl or carpet, basic lighting",
            "mid": "Better flooring and lighting, a bathroom or an office",
            "high": "Custom millwork, wet bar and premium finishes",
        },
        extras={
            "full_bathroom": Extra("Add a full bathroom", 15_000, 25_000),
            "rental_suite": Extra(
                "Make it a legal rental suite (fire separation, separate entrance)", 20_000, 40_000
            ),
        },
    ),
    "roofing": ProjectPricing(
        key="roofing",
        label="Roofing",
        summary="Tear-off, underlayment, shingles or metal, flashing and cleanup.",
        unit="sq ft",
        size_label="Roof area (sq ft)",
        default_size=1_800,
        max_size=10_000,
        rates={"basic": (5, 7), "mid": (7, 10), "high": (12, 19)},
        finish_notes={
            "basic": "Basic asphalt shingles",
            "mid": "Architectural shingles and new underlayment",
            "high": "Standing-seam metal roof",
        },
        extras={
            "second_layer": Extra("Tear off a second layer of old shingles", 1_500, 3_500),
            "skylight": Extra("Replace a skylight", 1_500, 3_500),
        },
    ),
    "deck": ProjectPricing(
        key="deck",
        label="Deck",
        summary="Footings, framing, decking, railings and stairs.",
        unit="sq ft",
        size_label="Deck size (sq ft)",
        default_size=300,
        max_size=3_000,
        rates={"basic": (38, 57), "mid": (57, 86), "high": (86, 134)},
        finish_notes={
            "basic": "Pressure-treated lumber, simple shape",
            "mid": "Composite decking and aluminum railings",
            "high": "Premium composite, glass rails and lighting",
        },
        extras={
            "glass_railing": Extra("Glass railings", 3_000, 7_000),
            "stairs": Extra("Stairs down to grade", 1_500, 3_500),
        },
    ),
    "windows_doors": ProjectPricing(
        key="windows_doors",
        label="Windows & doors",
        summary="Supply and install, trim and caulking.",
        unit="openings",
        size_label="Number of windows and doors",
        default_size=10,
        max_size=80,
        rates={"basic": (765, 1_148), "mid": (1_148, 1_817), "high": (1_817, 3_061)},
        finish_notes={
            "basic": "Vinyl double-pane, standard sizes",
            "mid": "Triple-pane or upgraded frames",
            "high": "Fibreglass or wood-clad, custom sizes",
        },
        extras={
            "patio_door": Extra("Include a patio door", 3_000, 6_500),
            "entry_door": Extra("Include a new front entry door", 2_500, 6_000),
        },
    ),
    "furnace_ac": ProjectPricing(
        key="furnace_ac",
        label="Furnace & A/C",
        summary="Equipment, installation and basic ductwork connections.",
        unit="sq ft",
        size_label="Home size (sq ft)",
        default_size=2_000,
        max_size=10_000,
        rates={"basic": (3, 5), "mid": (5, 8), "high": (8, 12)},
        finish_notes={
            "basic": "Mid-efficiency furnace and standard A/C",
            "mid": "High-efficiency furnace and A/C",
            "high": "Cold-climate heat pump with backup heat",
        },
        extras={
            "heat_pump": Extra("Cold-climate heat pump instead of A/C", 4_000, 9_000),
            "ductwork": Extra("Ductwork repairs or additions", 1_500, 5_000),
        },
    ),
    "addition": ProjectPricing(
        key="addition",
        label="Addition",
        summary="Foundation, framing, roof, exterior and interior finishes.",
        unit="sq ft",
        size_label="Addition size (sq ft)",
        default_size=400,
        max_size=3_000,
        rates={"basic": (239, 335), "mid": (335, 478), "high": (478, 717)},
        finish_notes={
            "basic": "Single storey, simple finishes",
            "mid": "Single storey, mid-range finishes",
            "high": "Custom design and premium finishes",
        },
        extras={
            "bathroom": Extra("Includes a bathroom", 20_000, 35_000),
            "kitchen": Extra("Includes a kitchen", 30_000, 60_000),
        },
    ),
}


@dataclass(frozen=True)
class Region:
    label: str
    multiplier: float


# [verify] Regional multipliers. Both are 1.0 until local pricing data says otherwise.
REGIONS: dict[str, Region] = {
    "barrie": Region("Barrie", 1.0),
    "simcoe-county": Region("Simcoe County", 1.0),
}

TRADES: dict[str, str] = {
    "electrical": "Electrical",
    "plumbing": "Plumbing",
    "hvac_gas": "HVAC & gas",
    "framing_carpentry": "Framing & carpentry",
    "drywall_taping": "Drywall & taping",
    "tile_flooring": "Tile & flooring",
    "painting": "Painting",
    "roofing": "Roofing",
    "concrete_excavation": "Concrete & excavation",
    "other": "Other",
}

# [verify] Lowest believable price per sq ft of area served, by trade. A posted
# range whose low end is under 80% of (size x floor) is held for review.
TRADE_FLOOR_PER_SQFT: dict[str, float] = {
    "electrical": 6.0,
    "plumbing": 5.0,
    "hvac_gas": 5.0,
    "framing_carpentry": 8.0,
    "drywall_taping": 2.5,
    "tile_flooring": 8.0,
    "painting": 1.5,
    "roofing": 4.0,
    "concrete_excavation": 8.0,
}
FAIR_PRICE_TOLERANCE = 0.8
MAX_RANGE_RATIO = 3.0

# [verify] Project-management fee: 15% of the first $20,000, 10% of the rest.
# The brief suggested 10% / 5% marked [verify]; the design screenshots show
# 15% / 10% and a $7,000 fee on $60,000, which only works with 15% / 10%.
PM_FIRST_BRACKET = 20_000
PM_FIRST_RATE = 0.15
PM_REST_RATE = 0.10
PM_MIN_PROJECT = 5_000

# Sub-trade bid fees by estimated contract value (midpoint of the posted range), from Aric's spec:
# $10 under $5,000, $25 for $5,000-$25,000, $49 for $25,000-$100,000 and $95 over $100,000.
# Pro Bidder: $79/month or $790/year, unlimited bids up to $25,000, then $25 and $48 per bid.
PAY_PER_BID_TIERS: list[tuple[str, int | None, int]] = [
    ("Under $5,000", 5_000, 10),
    ("$5,000–$25,000", 25_000, 25),
    ("$25,000–$100,000", 100_000, 49),
    ("Over $100,000", None, 95),
]
PRO_MONTHLY = 79
PRO_YEARLY = 790
PRO_FREE_UP_TO = 25_000
PRO_MID_FEE = 25  # $25,000–$100,000
PRO_TOP_FEE = 48  # over $100,000: half the $95 fee, rounded up


def round_to(value: float, step: int) -> int:
    """Round half up to the nearest step (Python's round() is banker's rounding)."""
    return int(math.floor(value / step + 0.5) * step)


def amortized_payment(principal: float, annual_rate_pct: float, years: int) -> float:
    """Fixed monthly payment for a loan compounded monthly."""
    months = years * 12
    if months <= 0:
        raise ValueError("Term must be at least one year.")
    if principal <= 0:
        return 0.0
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / months
    return principal * r / (1 - (1 + r) ** -months)


def financing(amount: float, rate_pct: float, years: int) -> dict:
    months = years * 12
    monthly = round(amortized_payment(amount, rate_pct, years), 2)
    total_cost = round(monthly * months, 2)
    return {
        "amount": round(amount, 2),
        "rate": rate_pct,
        "years": years,
        "months": months,
        "monthly": monthly,
        "total_cost": total_cost,
        "total_interest": round(max(total_cost - amount, 0.0), 2),
    }


def pm_fee(cost: float) -> dict:
    first = min(cost, PM_FIRST_BRACKET) * PM_FIRST_RATE
    rest = max(cost - PM_FIRST_BRACKET, 0) * PM_REST_RATE
    fee = round(first + rest, 2)
    return {
        "cost": round(cost, 2),
        "first_bracket": PM_FIRST_BRACKET,
        "first_rate": PM_FIRST_RATE,
        "rest_rate": PM_REST_RATE,
        "first_bracket_fee": round(first, 2),
        "rest_amount": round(max(cost - PM_FIRST_BRACKET, 0), 2),
        "rest_fee": round(rest, 2),
        "fee": fee,
        "effective_rate": round(fee / cost, 4) if cost > 0 else 0.0,
        "eligible": cost >= PM_MIN_PROJECT,
        "minimum_project": PM_MIN_PROJECT,
    }


def bid_fee(contract_value: float, plan: str = "pay_per_bid") -> int:
    if plan == "pro":
        if contract_value <= PRO_FREE_UP_TO:
            return 0
        if contract_value <= 100_000:
            return PRO_MID_FEE
        return PRO_TOP_FEE
    # One source of truth with the table the pages show: the first tier is "under" its limit,
    # the others run up to and including theirs.
    (_label, first_limit, first_fee), *rest = PAY_PER_BID_TIERS
    if contract_value < first_limit:
        return first_fee
    for _label, limit, fee in rest:
        if limit is None or contract_value <= limit:
            return fee
    raise AssertionError("PAY_PER_BID_TIERS must end with an open-ended tier")


def contract_value(low: int, high: int) -> float:
    return (low + high) / 2


def fair_price_check(trade: str, size_sqft: int | None, low: int, high: int) -> tuple[bool, str]:
    if high > low * MAX_RANGE_RATIO:
        return False, "The range is too wide to bid on. Keep the high end within three times the low end."
    floor = TRADE_FLOOR_PER_SQFT.get(trade)
    if floor and size_sqft:
        minimum = size_sqft * floor * FAIR_PRICE_TOLERANCE
        if low < minimum:
            return False, (
                "The low end is below typical local pricing for this trade and size "
                f"(about ${round_to(minimum, 100):,} or more). We'll contact you to adjust it before it goes live."
            )
    return True, "Range passed the fair-price check."


def estimate(
    project_type: str,
    sqft: int,
    finish: str,
    region: str = "barrie",
    extras: list[str] | None = None,
    contingency_pct: float = DEFAULT_CONTINGENCY_PCT,
    include_hst: bool = True,
    budget: float | None = None,
    rate: float = DEFAULT_RATE_PCT,
    years: int = DEFAULT_TERM_YEARS,
) -> dict:
    p = PROJECT_TYPES[project_type]
    multiplier = REGIONS[region].multiplier
    lo_rate, hi_rate = p.rates[finish]

    unit = "sq ft" if p.unit == "sq ft" else ("opening" if sqft == 1 else "openings")
    lines = [
        {
            "label": f"{FINISHES[finish]} finish, {sqft:,} {unit}",
            "low": round(sqft * lo_rate * multiplier),
            "high": round(sqft * hi_rate * multiplier),
        }
    ]
    for key in extras or []:
        extra = p.extras[key]
        lines.append(
            {
                "label": extra.label,
                "low": round(extra.low * multiplier),
                "high": round(extra.high * multiplier),
            }
        )

    subtotal_low = sum(line["low"] for line in lines)
    subtotal_high = sum(line["high"] for line in lines)
    contingency_low = subtotal_low * contingency_pct / 100
    contingency_high = subtotal_high * contingency_pct / 100
    hst_low = (subtotal_low + contingency_low) * HST_RATE if include_hst else 0.0
    hst_high = (subtotal_high + contingency_high) * HST_RATE if include_hst else 0.0

    low = round_to(subtotal_low + contingency_low + hst_low, 1_000)
    high = round_to(subtotal_high + contingency_high + hst_high, 1_000)
    midpoint = (low + high) / 2

    if budget is None:
        financed = midpoint
        status = None
        shortfall = None
    else:
        financed = max(midpoint - budget, 0)
        shortfall = max(low - budget, 0)
        # Aric's spec names the three states: covers, tight, short.
        status = "covered" if budget >= high else ("tight" if budget >= low else "short")

    monthly = round(amortized_payment(financed, rate, years), 2) if financed > 0 else 0.0

    breakdown = list(lines)
    breakdown.append(
        {
            "label": f"Contingency ({contingency_pct:g}%)",
            "low": round(contingency_low),
            "high": round(contingency_high),
        }
    )
    if include_hst:
        breakdown.append({"label": "HST (13%)", "low": round(hst_low), "high": round(hst_high)})

    fee_low = pm_fee(subtotal_low)["fee"]
    fee_high = pm_fee(subtotal_high)["fee"]

    return {
        "project_type": project_type,
        "project_label": p.label,
        "sqft": sqft,
        "unit": p.unit,
        "finish": finish,
        "finish_label": FINISHES[finish],
        "region": region,
        "low": low,
        "high": high,
        "midpoint": midpoint,
        "monthly": monthly,
        "financed_amount": round(financed, 2),
        "rate": rate,
        "years": years,
        "budget": budget,
        "budget_status": status,
        "shortfall": shortfall,
        "contingency_pct": contingency_pct,
        "include_hst": include_hst,
        "subtotal_low": subtotal_low,
        "subtotal_high": subtotal_high,
        "breakdown": breakdown,
        "pm_fee_low": round_to(fee_low, 100),
        "pm_fee_high": round_to(fee_high, 100),
        "pm_minimum_project": PM_MIN_PROJECT,
    }


def options() -> dict:
    """Everything the budget planner UI needs to render its inputs."""
    return {
        "project_types": [
            {
                "key": p.key,
                "label": p.label,
                "summary": p.summary,
                "unit": p.unit,
                "size_label": p.size_label,
                "default_size": p.default_size,
                "max_size": p.max_size,
                "finish_notes": p.finish_notes,
                "extras": [{"key": k, "label": e.label} for k, e in p.extras.items()],
            }
            for p in PROJECT_TYPES.values()
        ],
        "finishes": [{"key": k, "label": v} for k, v in FINISHES.items()],
        "regions": [{"key": k, "label": r.label} for k, r in REGIONS.items()],
        "defaults": {
            "project_type": "basement",
            "finish": "mid",
            "region": "barrie",
            "contingency_pct": DEFAULT_CONTINGENCY_PCT,
            "include_hst": True,
            "budget": DEFAULT_BUDGET,
            "rate": DEFAULT_RATE_PCT,
            "years": DEFAULT_TERM_YEARS,
        },
        "rates_table": [
            {
                "project_type": p.key,
                "label": p.label,
                "unit": p.unit,
                "rates": {k: list(v) for k, v in p.rates.items()},
            }
            for p in PROJECT_TYPES.values()
        ],
    }


def bid_pricing() -> dict:
    return {
        "pay_per_bid": [
            {"label": label, "up_to": up_to, "fee": fee} for label, up_to, fee in PAY_PER_BID_TIERS
        ],
        "pro": {
            "monthly": PRO_MONTHLY,
            "yearly": PRO_YEARLY,
            "free_up_to": PRO_FREE_UP_TO,
            "mid_fee": PRO_MID_FEE,
            "top_fee": PRO_TOP_FEE,
        },
    }
