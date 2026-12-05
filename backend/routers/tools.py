"""Calculators: renovation estimate, loan payment and project-management fee.

The budget planner (the estimate endpoints) is for members only, per Aric's spec; the loan and
project-management calculators on the public pages stay open.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

import pricing
from models import User
from schemas import EstimateIn, EstimateOut, FinancingIn, FinancingOut, PMFeeIn, PMFeeOut
from security import get_current_user

router = APIRouter(prefix="/api", tags=["tools"])


@router.get("/estimate/options")
def estimate_options(_user: User = Depends(get_current_user)) -> dict:
    """Project types, finish levels, add-ons, regions and defaults for the budget planner."""
    return pricing.options()


@router.post("/estimate", response_model=EstimateOut)
def estimate(body: EstimateIn, _user: User = Depends(get_current_user)) -> dict:
    return pricing.estimate(**body.model_dump())


@router.post("/financing/calc", response_model=FinancingOut)
def financing_calc(body: FinancingIn) -> dict:
    return pricing.financing(body.amount, body.rate, body.years)


@router.post("/pm/fee", response_model=PMFeeOut)
def pm_fee(body: PMFeeIn) -> dict:
    return pricing.pm_fee(body.cost)
