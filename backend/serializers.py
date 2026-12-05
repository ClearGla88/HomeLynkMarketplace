"""Convert ORM objects into response dictionaries, applying privacy rules.

Homeowner contact details are only revealed to contractors the homeowner
has chosen, and contractor contact details only to homeowners who chose them.
"""

from __future__ import annotations

import pricing
from models import Bid, Match, Product, Project, User
from settings import settings


def owner_summary(project: Project, viewer: User) -> dict:
    owner = project.owner
    if project.kind == "homeowner" and project.owner_id != viewer.id:
        # Contractors never see who the homeowner is until they are chosen.
        return {"id": 0, "name": "Homeowner", "company": None, "initials": "HO", "is_sample": owner.is_sample}
    return {
        "id": owner.id,
        "name": owner.name,
        "company": owner.company,
        "initials": owner.initials,
        "is_sample": owner.is_sample,
    }


def contractor_card(user: User, match_status: str | None = None, reveal_contact: bool = False) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "company": user.company,
        "initials": user.initials,
        "trade": user.trade,
        "town": user.town,
        "years_in_business": user.years_in_business,
        "case_studies": user.case_studies,
        "reply_time": user.reply_time,
        "badges": user.active_badges(),
        "is_sample": user.is_sample,
        "match_status": match_status,
        "phone": user.phone if reveal_contact else None,
        "email": user.email if reveal_contact else None,
    }


def bid_brief(bid: Bid | None) -> dict | None:
    if bid is None:
        return None
    return {
        "id": bid.id,
        "amount": bid.amount,
        "fee": bid.fee,
        "status": bid.status,
        "message": bid.message,
        "created_at": bid.created_at,
    }


def current_matches(matches: list[Match]) -> list[Match]:
    return [
        match for match in matches
        if match.status != "declined"
        and (
            match.status == "chosen"
            or (match.contractor.is_active and {"business", "insurance"} <= set(match.contractor.active_badges()))
        )
    ]


def project_out(project: Project, viewer: User) -> dict:
    matches: list[Match] = project.matches
    current = current_matches(matches)
    bids: list[Bid] = project.bids
    is_owner = project.owner_id == viewer.id
    my_match = next((m for m in matches if m.contractor_id == viewer.id), None)
    my_bid = next((b for b in bids if b.bidder_id == viewer.id), None)

    value = None
    fee = None
    if project.kind == "trade_package" and project.price_low is not None and project.price_high is not None:
        value = pricing.contract_value(project.price_low, project.price_high)
        if viewer.role == "contractor" and not is_owner:
            fee = pricing.bid_fee(value, viewer.plan)

    contact = None
    if (
        project.kind == "homeowner"
        and my_match is not None
        and my_match.status == "chosen"
        and (not my_match.lead_fee or my_match.lead_fee_paid)
    ):
        owner = project.owner
        contact = {"name": owner.name, "phone": owner.phone, "email": owner.email, "town": project.town}

    project_type_label = (
        pricing.PROJECT_TYPES[project.project_type].label if project.project_type in pricing.PROJECT_TYPES else None
    )
    return {
        "id": project.id,
        "kind": project.kind,
        "title": project.title,
        "project_type": project.project_type,
        "project_label": project_type_label,
        "trade": project.trade,
        "trade_label": pricing.TRADES.get(project.trade or ""),
        "size_sqft": project.size_sqft,
        "town": project.town,
        "description": project.description,
        "budget_low": project.budget_low,
        "budget_high": project.budget_high,
        "price_low": project.price_low,
        "price_high": project.price_high,
        "timeline": project.timeline,
        "status": project.status,
        "price_check": project.price_check,
        "price_check_note": project.price_check_note if is_owner else None,
        "created_at": project.created_at,
        "owner": owner_summary(project, viewer),
        "is_owner": is_owner,
        "invited_count": sum(1 for m in current if m.status == "invited"),
        "interested_count": sum(1 for m in current if m.status in ("interested", "chosen")),
        "chosen_count": sum(1 for m in current if m.status == "chosen"),
        "bid_count": len(bids),
        "flag_count": len(project.flagged_by or []),
        "contract_value": value,
        "bid_fee": fee,
        "my_match_status": my_match.status if my_match else None,
        "homeowner_lead_fee": (
            settings.homeowner_lead_fee if my_match and my_match.status == "invited"
            else my_match.lead_fee if my_match else None
        ),
        "homeowner_lead_fee_paid": my_match.lead_fee_paid if my_match and my_match.status == "chosen" else None,
        "my_bid": bid_brief(my_bid),
        "my_flagged": viewer.id in (project.flagged_by or []),
        "homeowner_contact": contact,
    }


def match_summary(project: Project) -> dict:
    order = {"chosen": 0, "interested": 1}
    current = current_matches(project.matches)
    visible = sorted(
        (m for m in current if m.status in order),
        key=lambda m: (order[m.status], m.created_at, m.id),
    )
    return {
        "project_id": project.id,
        "invited": sum(1 for m in current if m.status == "invited"),
        "interested": sum(1 for m in current if m.status in ("interested", "chosen")),
        "chosen": sum(1 for m in current if m.status == "chosen"),
        "max_chosen": 3,
        "contractors": [
            contractor_card(m.contractor, match_status=m.status, reveal_contact=m.status == "chosen") for m in visible
        ],
    }


def project_brief(project: Project) -> dict:
    return {
        "id": project.id,
        "title": project.title,
        "trade": project.trade,
        "trade_label": pricing.TRADES.get(project.trade or ""),
        "town": project.town,
        "price_low": project.price_low,
        "price_high": project.price_high,
        "status": project.status,
        "owner_company": project.owner.company or project.owner.name,
        "owner_is_sample": project.owner.is_sample,
    }


def bid_out(bid: Bid, include_bidder: bool = False, include_project: bool = False) -> dict:
    data = {
        "id": bid.id,
        "project_id": bid.project_id,
        "amount": bid.amount,
        "message": bid.message,
        "fee": bid.fee,
        "status": bid.status,
        "created_at": bid.created_at,
        "bidder": None,
        "project": None,
    }
    if include_bidder:
        data["bidder"] = contractor_card(bid.bidder, reveal_contact=bid.status == "awarded")
    if include_project:
        data["project"] = project_brief(bid.project)
    return data


def product_out(product: Product, include_stats: bool = False) -> dict:
    supplier = product.supplier
    return {
        "id": product.id,
        "name": product.name,
        "category": product.category,
        "project_type": product.project_type,
        "project_types": [placement.project_type for placement in product.placements] or [product.project_type],
        "offer": product.offer,
        "link_url": product.link_url,
        "photo_url": product.photo_url,
        "logo_url": product.logo_url,
        "status": product.status,
        "impressions": product.impressions if include_stats else None,
        "clicks": product.clicks if include_stats else None,
        "created_at": product.created_at,
        "supplier": {
            "id": supplier.id,
            "company": supplier.company,
            "name": supplier.name,
            "initials": supplier.initials,
            "is_sample": supplier.is_sample,
        },
    }


def user_out(user: User) -> dict:
    """The signed-in user's own profile. Badges whose documents lapsed are left out."""
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "company": user.company,
        "phone": user.phone,
        "town": user.town,
        "trade": user.trade,
        "specialties": list(user.specialties or []),
        "service_area": list(user.service_area or []),
        "years_in_business": user.years_in_business,
        "case_studies": user.case_studies,
        "reply_time": user.reply_time,
        "badges": user.active_badges(),
        "insurance_expires_on": user.insurance_expires_on,
        "wsib_expires_on": user.wsib_expires_on,
        "licence_expires_on": user.licence_expires_on,
        "plan": user.plan,
        "plan_ends_at": user.plan_ends_at,
        "credit_balance": user.credit_balance,
        "notify_email": user.notify_email,
        "notify_sms": user.notify_sms,
        "marketing_opt_in": user.marketing_opt_in,
        "marketing_consent_at": user.marketing_consent_at,
        "is_sample": user.is_sample,
        "initials": user.initials,
    }


def admin_user_out(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "company": user.company,
        "town": user.town,
        "trade": user.trade,
        "badges": list(user.badges or []),
        "active_badges": user.active_badges(),
        "insurance_expires_on": user.insurance_expires_on,
        "wsib_expires_on": user.wsib_expires_on,
        "licence_expires_on": user.licence_expires_on,
        "is_active": user.is_active,
        "plan": user.plan,
        "credit_balance": user.credit_balance,
        "is_sample": user.is_sample,
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
    }
