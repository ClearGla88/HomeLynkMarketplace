"""The calculators must reproduce the figures shown in the design."""

import pytest

import pricing


def test_round_to_rounds_half_up():
    assert pricing.round_to(56_500, 1_000) == 57_000
    assert pricing.round_to(57_499, 1_000) == 57_000


def test_basement_default_includes_fifteen_percent_contingency():
    result = pricing.estimate("basement", 900, "mid", budget=40_000)
    assert (result["low"], result["high"]) == (57_000, 83_000)
    assert result["budget_status"] == "short"
    assert result["shortfall"] == 17_000
    assert result["financed_amount"] == 30_000
    assert round(result["monthly"]) == 348


def test_kitchen_default_matches_supplier_mock():
    result = pricing.estimate("kitchen", 150, "mid")
    assert (result["low"], result["high"]) == (34_000, 66_000)


def test_estimate_without_hst_or_contingency_is_lower():
    full = pricing.estimate("deck", 300, "mid")
    bare = pricing.estimate("deck", 300, "mid", contingency_pct=0, include_hst=False)
    assert bare["high"] < full["high"]
    assert bare["low"] == pricing.round_to(300 * pricing.PROJECT_TYPES["deck"].rates["mid"][0], 1_000)


def test_extras_add_to_the_range():
    base = pricing.estimate("basement", 900, "mid")
    with_bath = pricing.estimate("basement", 900, "mid", extras=["full_bathroom"])
    assert with_bath["low"] > base["low"]
    assert any(line["label"] == "Add a full bathroom" for line in with_bath["breakdown"])


def test_budget_between_low_and_high_is_tight():
    result = pricing.estimate("basement", 900, "mid", budget=60_000)  # range $57,000-$83,000
    assert result["budget_status"] == "tight"


def test_budget_that_covers_the_range():
    result = pricing.estimate("basement", 900, "mid", budget=90_000)
    assert result["budget_status"] == "covered"
    assert result["monthly"] == 0


def test_budget_at_the_midpoint_covers_the_estimated_midpoint():
    result = pricing.estimate("basement", 900, "mid", budget=70_000)
    assert result["budget_status"] == "tight"
    assert result["financed_amount"] == 0
    assert result["monthly"] == 0


def test_financing_default_matches_design():
    result = pricing.financing(40_000, 7, 10)
    assert result["monthly"] == pytest.approx(464.43, abs=0.01)
    assert result["total_cost"] == pytest.approx(55_731.60, abs=0.01)
    assert result["total_interest"] == pytest.approx(15_731.60, abs=0.01)


def test_financing_at_zero_rate():
    result = pricing.financing(12_000, 0, 1)
    assert result["monthly"] == 1_000
    assert result["total_interest"] == 0


def test_pm_fee_matches_design():
    result = pricing.pm_fee(60_000)
    assert result["fee"] == 7_000
    assert result["first_bracket_fee"] == 3_000
    assert result["rest_fee"] == 4_000
    assert result["effective_rate"] == pytest.approx(0.1167, abs=0.0001)
    assert pricing.pm_fee(4_000)["eligible"] is False


def test_pm_minimum_is_available_to_the_budget_planner():
    assert pricing.pm_fee(4_999)["eligible"] is False
    assert pricing.pm_fee(5_000)["eligible"] is True
    estimate = pricing.estimate("kitchen", 10, "basic")
    assert estimate["subtotal_high"] < estimate["pm_minimum_project"] == 5_000


@pytest.mark.parametrize(
    ("value", "plan", "fee"),
    [
        (4_999, "pay_per_bid", 10),
        (5_000, "pay_per_bid", 25),
        (25_000, "pay_per_bid", 25),
        (25_001, "pay_per_bid", 49),
        (100_000, "pay_per_bid", 49),
        (100_001, "pay_per_bid", 95),
        (25_000, "pro", 0),
        (25_001, "pro", 25),
        (60_000, "pro", 25),
        (100_000, "pro", 25),
        (100_001, "pro", 48),
        (150_000, "pro", 48),
    ],
)
def test_bid_fee_tiers(value, plan, fee):
    assert pricing.bid_fee(value, plan) == fee


def test_bid_fees_follow_the_published_table():
    # The amount charged must match the table the pages show (Aric's spec: $10 / $25 / $49 / $95).
    assert [fee for _label, _limit, fee in pricing.PAY_PER_BID_TIERS] == [10, 25, 49, 95]
    for _label, limit, fee in pricing.PAY_PER_BID_TIERS:
        if limit is not None:
            assert pricing.bid_fee(limit - 1) == fee
    assert pricing.bid_fee(10_000_000) == pricing.PAY_PER_BID_TIERS[-1][2]


def test_default_cushion_is_15_percent_and_keeps_the_design_figures():
    assert pricing.DEFAULT_CONTINGENCY_PCT == 15
    result = pricing.estimate("basement", 900, "mid")
    assert any(line["label"].startswith("Contingency") and "15%" in line["label"] for line in result["breakdown"])
    assert (result["low"], result["high"]) == (57_000, 83_000)


def test_fair_price_check():
    assert pricing.fair_price_check("electrical", 850, 9_000, 12_000)[0] is True
    passed, note = pricing.fair_price_check("electrical", 850, 1_000, 2_000)
    assert passed is False and "below typical" in note
    assert pricing.fair_price_check("painting", None, 1_000, 5_000)[0] is False  # range too wide
