"""Sample data for Barrie and Simcoe County.

Every business and person here is a sample (is_sample=True). Phone numbers use
the 555-01xx range reserved for fictional use. Log in to any account with the
demo password below.

[verify] Contractor business names come from the design screenshots. If any are
real companies, get permission before showing them with these sample stats, or
rename them.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import pricing
from models import Bid, CreditEntry, Match, Product, ProductProjectType, Project, User
from security import hash_password

DEMO_PASSWORD = "homelynk-demo"
DEMO_DOMAIN = "homelynk.example"  # .example is reserved (RFC 2606), so these can never be real inboxes

DEMO_LOGINS = {
    "homeowner": f"sam@{DEMO_DOMAIN}",
    "contractor": f"jordan@{DEMO_DOMAIN}",
    "supplier": f"alex@{DEMO_DOMAIN}",
    "pm": f"riley@{DEMO_DOMAIN}",
    "admin": f"admin@{DEMO_DOMAIN}",
}
DEMO_CREDIT = 100  # dollars of bid credit for the demo contractor

CORE_AREA = ["Barrie", "Innisfil", "Springwater", "Oro-Medonte", "Essa"]


def seed_if_empty(db: Session) -> bool:
    if db.scalar(select(func.count()).select_from(User)):
        return False
    seed(db)
    return True


def seed(db: Session) -> None:
    now = datetime.now(timezone.utc)
    password_hash = hash_password(DEMO_PASSWORD)  # one hash shared by every demo account

    def user(handle: str, **fields) -> User:
        defaults = {
            "email": f"{handle}@{DEMO_DOMAIN}",
            "password_hash": password_hash,
            "specialties": [],
            "service_area": [],
            "badges": [],
            "plan": "pay_per_bid",
            "credit_balance": 0,
            "is_sample": True,
        }
        defaults.update(fields)
        if defaults["role"] == "contractor":
            expiry = (now + timedelta(days=365)).date()
            for badge, field in (
                ("insurance", "insurance_expires_on"),
                ("wsib", "wsib_expires_on"),
                ("licence", "licence_expires_on"),
            ):
                if badge in defaults["badges"]:
                    defaults.setdefault(field, expiry)
        account = User(**defaults)
        db.add(account)
        return account

    # Homeowners
    sam = user("sam", name="Sam Taylor", role="homeowner", town="Barrie", phone="705-555-0142")
    priya = user("priya", name="Priya Shah", role="homeowner", town="Innisfil", phone="705-555-0177")

    # General contractors who take homeowner projects
    def gc(handle: str, name: str, company: str, years: int, cases: int, reply: str, badges, specialties, area, phone):
        return user(
            handle,
            name=name,
            role="contractor",
            company=company,
            town="Barrie",
            phone=phone,
            trade="general",
            years_in_business=years,
            case_studies=cases,
            reply_time=reply,
            badges=badges,
            specialties=specialties,
            service_area=area,
        )

    competitive = gc(
        "competitive", "Dan Moretti", "Competitive Renovations", 14, 32, "~2 hrs",
        ["business", "insurance", "wsib", "reviews"], ["basement", "kitchen", "bathroom", "addition"], CORE_AREA,
        "705-555-0101",
    )
    north_shore = gc(
        "northshore", "Kyle Brennan", "North Shore Basements", 8, 14, "~1 day",
        ["business", "insurance", "wsib"], ["basement", "bathroom"], ["Barrie", "Innisfil", "Oro-Medonte"],
        "705-555-0102",
    )
    allandale = gc(
        "allandale", "Luis Ortega", "Allandale Carpentry", 6, 11, "~4 hrs",
        ["business", "insurance"], ["deck", "kitchen", "basement", "windows_doors"], ["Barrie", "Essa", "Springwater"],
        "705-555-0103",
    )
    tollendal = gc(
        "tollendal", "Grace Kim", "Tollendal Build Co.", 11, 19, "~1 day",
        ["business", "insurance", "reviews"], ["addition", "kitchen", "basement", "roofing"], ["Barrie", "Innisfil"],
        "705-555-0104",
    )
    painswick = gc(
        "painswick", "Owen Clarke", "Painswick Home Services", 9, 15, "~3 hrs",
        ["business", "insurance", "wsib"], ["bathroom", "basement", "kitchen", "furnace_ac"], ["Barrie"],
        "705-555-0105",
    )
    jordan = gc(
        "jordan", "Jordan Reid", "Reid Renovations", 7, 12, "~2 hrs",
        ["business", "insurance", "wsib", "reviews"], ["bathroom", "kitchen", "basement"],
        ["Barrie", "Innisfil", "Springwater"], "705-555-0106",
    )
    keystone = gc(
        "keystone", "Ava Thompson", "Keystone Builds", 16, 27, "~1 day",
        ["business", "insurance", "wsib"], ["addition"], ["Barrie"], "705-555-0107",
    )
    lakeshore = gc(
        "lakeshore", "Noah Fraser", "Lakeshore Custom Homes", 12, 21, "~1 day",
        ["business", "insurance", "wsib"], ["addition"], ["Innisfil"], "705-555-0108",
    )
    simcoe_reno = gc(
        "simcoereno", "Ella Martin", "Simcoe Reno Group", 10, 18, "~4 hrs",
        ["business", "insurance", "wsib"], ["addition"], ["Orillia"], "705-555-0109",
    )

    # Sub-trades who bid on trade packages
    def sub(handle: str, name: str, company: str, trade: str, years: int, badges, phone):
        return user(
            handle,
            name=name,
            role="contractor",
            company=company,
            town="Barrie",
            phone=phone,
            trade=trade,
            years_in_business=years,
            case_studies=max(3, years),
            reply_time="~1 day",
            badges=badges,
            service_area=["Barrie", "Innisfil", "Springwater"],
        )

    dario = sub("dario", "Dario Russo", "Dario Tile & Stone", "tile_flooring", 10, ["business", "insurance", "wsib"], "705-555-0110")
    bayview = sub("bayview", "Mei Lin", "Bayview Flooring", "tile_flooring", 6, ["business", "insurance"], "705-555-0111")
    northline = sub("northline", "Ravi Patel", "Northline Electric", "electrical", 12, ["business", "insurance", "licence", "wsib"], "705-555-0112")
    brightwire = sub("brightwire", "Chris Doyle", "Brightwire Electrical", "electrical", 5, ["business", "insurance", "licence"], "705-555-0113")
    signal = sub("signal", "Hannah Wells", "Signal Electric", "electrical", 8, ["business", "insurance", "licence", "wsib"], "705-555-0114")
    clearline = sub("clearline", "Marcus Lee", "Clearline Drywall", "drywall_taping", 9, ["business", "insurance", "wsib"], "705-555-0115")
    truelevel = sub("truelevel", "Ian Ross", "True Level Drywall", "drywall_taping", 4, ["business", "insurance"], "705-555-0116")
    flowpoint = sub("flowpoint", "Zoe Grant", "Flowpoint Plumbing", "plumbing", 11, ["business", "insurance", "licence", "wsib"], "705-555-0117")

    # Supplier and project manager
    alex = user(
        "alex", name="Alex Morgan", role="supplier", company="Barrie Kitchen & Cabinet", town="Barrie", phone="705-555-0118"
    )
    user("riley", name="Riley Chen", role="pm", company="HomeLynk", town="Barrie", phone="705-555-0119")
    user("admin", name="Morgan Lee", role="admin", company="HomeLynk", town="Barrie", phone="705-555-0120")
    jordan.credit_balance = DEMO_CREDIT

    db.flush()
    db.add(
        CreditEntry(
            user_id=jordan.id,
            kind="adjustment",
            amount=DEMO_CREDIT,
            balance_after=DEMO_CREDIT,
            note="Demo bid credit",
        )
    )

    # Homeowner projects. The basement is older so the bathroom lists first, as in the design.
    basement = Project(
        owner=sam,
        kind="homeowner",
        title="Basement finishing, 850 sq ft",
        project_type="basement",
        size_sqft=850,
        town="Barrie",
        description=(
            "Unfinished basement, about 850 sq ft. Looking for a rec room, a small office and a three-piece "
            "bathroom. The bathroom rough-in is already there."
        ),
        budget_low=50_000,
        budget_high=75_000,
        timeline="Within 3 months",
        status="open",
        flagged_by=[],
        created_at=now - timedelta(days=6),
    )
    bathroom = Project(
        owner=sam,
        kind="homeowner",
        title="Bathroom, 120 sq ft",
        project_type="bathroom",
        size_sqft=120,
        town="Barrie",
        description=(
            "Main-floor bathroom, built in 1998. Replace the tub with a walk-in shower, new vanity, tile floor "
            "and an exhaust fan that actually works."
        ),
        budget_low=25_000,
        budget_high=50_000,
        timeline="Within 3 months",
        status="open",
        flagged_by=[],
        created_at=now - timedelta(days=1),
    )
    kitchen = Project(
        owner=priya,
        kind="homeowner",
        title="Kitchen, 180 sq ft",
        project_type="kitchen",
        size_sqft=180,
        town="Innisfil",
        description="Replace cabinets and counters and add an island. Keep the sink where it is.",
        budget_low=50_000,
        budget_high=75_000,
        timeline="3–6 months",
        status="open",
        flagged_by=[],
        created_at=now - timedelta(days=2),
    )
    db.add_all([basement, bathroom, kitchen])

    for offset, contractor in enumerate([competitive, north_shore, allandale, tollendal, painswick]):
        db.add(Match(project=basement, contractor=contractor, status="interested", created_at=now - timedelta(days=5) + timedelta(hours=offset)))
    for contractor in (jordan, north_shore, painswick):
        db.add(Match(project=bathroom, contractor=contractor, status="invited"))
    for contractor in (jordan, competitive, tollendal):
        db.add(Match(project=kitchen, contractor=contractor, status="invited"))

    # Trade packages
    def package(owner: User, trade: str, title: str, town: str, size: int, low: int, high: int, timeline: str, description: str, age_days: int) -> Project:
        passed, note = pricing.fair_price_check(trade, size, low, high)
        project = Project(
            owner=owner,
            kind="trade_package",
            title=title,
            trade=trade,
            size_sqft=size,
            town=town,
            description=description,
            price_low=low,
            price_high=high,
            timeline=timeline,
            status="open" if passed else "held",
            price_check="passed" if passed else "held",
            price_check_note=note,
            flagged_by=[],
            created_at=now - timedelta(days=age_days),
        )
        db.add(project)
        return project

    electrical = package(
        keystone, "electrical", "Basement rough-in and finish", "Barrie (Painswick)", 850, 9_000, 12_000,
        "Starts mid-January",
        "Rough-in and finish for an 850 sq ft basement: about 24 pot lights, 18 receptacles, a bathroom fan and a "
        "panel check. The electrical contractor files the ESA notification.",
        1,
    )
    drywall = package(
        lakeshore, "drywall_taping", "Board, tape and sand, main floor reno", "Innisfil (Alcona)", 1_400, 6_000, 8_000,
        "Starts early February",
        "Hang, tape and sand about 1,400 sq ft of main-floor walls and ceilings after a layout change. Level 4 "
        "finish, ready for paint.",
        2,
    )
    plumbing = package(
        simcoe_reno, "plumbing", "Rough-in for two bathrooms and a kitchen", "Barrie (Holly)", 1_800, 14_000, 18_000,
        "Starts late January",
        "Supply and rough-in for two full bathrooms and a kitchen in a gut renovation. New PEX supply lines, "
        "drains and venting. Licensed plumber required.",
        3,
    )
    tile = package(
        jordan, "tile_flooring", "Ensuite tile, floor and shower walls", "Barrie (Ardagh)", 120, 4_500, 6_500,
        "Starts mid-January",
        "Porcelain floor tile and a tiled shower surround with a linear drain in an ensuite. Waterproofing "
        "membrane included in the scope.",
        4,
    )

    def bid(project: Project, bidder: User, amount: int, message: str, hours_ago: int) -> None:
        fee = pricing.bid_fee(pricing.contract_value(project.price_low, project.price_high), bidder.plan)
        db.add(
            Bid(
                project=project,
                bidder=bidder,
                amount=amount,
                message=message,
                fee=fee,
                status="submitted",
                created_at=now - timedelta(hours=hours_ago),
            )
        )

    bid(electrical, northline, 10_400, "Can start Jan 15. ESA notification and pot lights included.", 20)
    bid(electrical, brightwire, 9_800, "Two-person crew, five working days.", 16)
    bid(electrical, signal, 11_200, "Includes a 100 A sub-panel if the main panel is full.", 6)
    bid(drywall, clearline, 6_900, "Level 4 finish, we haul our own scrap.", 30)
    bid(drywall, truelevel, 7_400, "Available the first week of February.", 12)
    bid(plumbing, flowpoint, 15_600, "Licensed, WSIB-cleared. PEX with home-run manifold.", 40)
    bid(tile, dario, 5_200, "Schluter system for the shower, 12x24 porcelain on the floor.", 50)
    bid(tile, bayview, 5_800, "Can start the week of Jan 18. Includes the linear drain install.", 26)

    # Supplier placements
    db.add_all(
        [
            Product(
                supplier=alex,
                name="Quartz countertop package",
                category="Countertops",
                project_type="kitchen",
                placements=[ProductProjectType(project_type="kitchen")],
                offer="Free templating on orders over 40 sq ft",
                status="showing",
                impressions=0,
                clicks=0,
                created_at=now - timedelta(days=9),
            ),
            Product(
                supplier=alex,
                name="Shaker cabinet collection",
                category="Cabinets",
                project_type="kitchen",
                placements=[ProductProjectType(project_type="kitchen")],
                offer="Free in-home design visit",
                status="showing",
                impressions=0,
                clicks=0,
                created_at=now - timedelta(days=8),
            ),
        ]
    )
    db.commit()


if __name__ == "__main__":
    from database import SessionLocal, migrate

    migrate()
    with SessionLocal() as session:
        created = seed_if_empty(session)
    print("Seeded sample data." if created else "Database already has data; nothing to do.")
