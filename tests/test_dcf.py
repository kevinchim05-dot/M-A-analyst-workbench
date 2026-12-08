"""DCF checked against numbers worked out by hand (see comments)."""

import pytest

from engine import ModelInputError
from engine.models.dcf import DCF, capm_cost_of_equity, wacc

# A deliberately simple case so every number can be checked on paper:
# revenue 100 growing 10%, EBITDA margin 30%, D&A 5%, capex 5%, NWC 10%, tax 25%,
# WACC fixed at 10% (rf 10%, beta 0, no debt), 3 years, year-end discounting.
SIMPLE = {
    "base_revenue": 100.0, "revenue_growth": 0.10, "ebitda_margin": 0.30, "da_pct_revenue": 0.05,
    "capex_pct_revenue": 0.05, "nwc_pct_revenue": 0.10, "tax_rate": 0.25, "risk_free_rate": 0.10,
    "beta": 0.0, "equity_risk_premium": 0.05, "pre_tax_cost_of_debt": 0.06, "debt_to_capital": 0.0,
    "projection_years": 3, "terminal_method": "gordon", "terminal_growth": 0.02,
    "mid_year_convention": False, "net_debt": 20.0, "shares_outstanding": 10.0,
}


def test_wacc_building_blocks():
    assert capm_cost_of_equity(0.04, 1.2, 0.05) == pytest.approx(0.10)
    # 75% x 10% + 25% x 6% x (1 - 25%) = 7.5% + 1.125%
    assert wacc(0.10, 0.06, 0.25, 0.25) == pytest.approx(0.08625)


def test_simple_case_matches_hand_calculation():
    out = DCF.calculate(**SIMPLE)
    y1, y2, y3 = out["years"]
    # Year 1: revenue 110, EBITDA 33, D&A 5.5, EBIT 27.5, NOPAT 20.625,
    # capex 5.5, dNWC 1.0 -> FCF = 20.625 + 5.5 - 5.5 - 1.0 = 19.625
    assert y1["revenue"] == pytest.approx(110.0)
    assert y1["fcf"] == pytest.approx(19.625)
    # Year 2: revenue 121, FCF = 121 x 0.25 x 0.75 - 1.1 = 22.6875 - 1.1 = 21.5875
    assert y2["fcf"] == pytest.approx(21.5875)
    # Year 3: revenue 133.1, FCF = 24.95625 - 1.21 = 23.74625
    assert y3["fcf"] == pytest.approx(23.74625)

    pv = 19.625 / 1.1 + 21.5875 / 1.1**2 + 23.74625 / 1.1**3
    tv = 23.74625 * 1.02 / (0.10 - 0.02)
    ev = pv + tv / 1.1**3
    assert out["wacc"] == pytest.approx(0.10)
    assert out["sum_pv_fcf"] == pytest.approx(pv)
    assert out["terminal_value"] == pytest.approx(tv)
    assert out["enterprise_value"] == pytest.approx(ev)
    assert out["equity_value"] == pytest.approx(ev - 20)
    assert out["value_per_share"] == pytest.approx((ev - 20) / 10)
    # The Gordon terminal value should imply back exactly the 2% growth used.
    assert out["implied_terminal_growth"] == pytest.approx(0.02)


def test_exit_multiple_method():
    out = DCF.calculate(**{**SIMPLE, "terminal_method": "exit_multiple", "exit_ev_ebitda": 8.0})
    assert out["terminal_value"] == pytest.approx(133.1 * 0.30 * 8.0)
    assert out["implied_exit_multiple"] == pytest.approx(8.0)


def test_mid_year_convention_raises_value_by_half_a_year_of_discounting():
    end = DCF.calculate(**SIMPLE)
    mid = DCF.calculate(**{**SIMPLE, "mid_year_convention": True})
    assert mid["sum_pv_fcf"] == pytest.approx(end["sum_pv_fcf"] * 1.1**0.5)
    assert mid["pv_terminal_value"] == pytest.approx(end["pv_terminal_value"])


def test_offer_premium_against_dcf_value():
    out = DCF.calculate(**SIMPLE, offer_price=50.0)
    assert out["offer_premium_to_dcf"] == pytest.approx(50.0 / out["value_per_share"] - 1)


def test_negative_cash_flows_still_value_without_error():
    out = DCF.calculate(**{**SIMPLE, "ebitda_margin": -0.10})
    assert out["years"][0]["fcf"] < 0
    assert out["enterprise_value"] < 0


def test_rejects_wacc_not_above_growth():
    with pytest.raises(ModelInputError, match="WACC must be above"):
        DCF.calculate(**{**SIMPLE, "terminal_growth": 0.10})


def test_defaults_run_and_are_sensible():
    out = DCF.calculate()
    assert 0.06 < out["wacc"] < 0.12
    assert out["value_per_share"] > 0
    assert 0.4 < out["terminal_value_pct_of_ev"] < 0.9


def test_custom_year_by_year_growth_and_margin():
    out = DCF.calculate(**SIMPLE, revenue_growth_by_year=[0.20, 0.10, 0.05],
                        ebitda_margin_by_year=[0.30, 0.32, 0.35])
    revenues = [y["revenue"] for y in out["years"]]
    assert revenues == pytest.approx([120.0, 132.0, 138.6])
    assert out["years"][2]["ebitda"] == pytest.approx(138.6 * 0.35)
    # Empty lists fall back to the single rate (the standard method).
    assert DCF.calculate(**SIMPLE, revenue_growth_by_year=[])["years"][0]["revenue"] == pytest.approx(110.0)


def test_custom_list_must_cover_every_year():
    with pytest.raises(ModelInputError, match="exactly 3 values"):
        DCF.calculate(**SIMPLE, revenue_growth_by_year=[0.1, 0.1])


def test_both_terminal_methods_reported_for_cross_check():
    out = DCF.calculate(**{**SIMPLE, "exit_ev_ebitda": 8.0})
    both = out["by_terminal_method"]
    assert out["terminal_method"] == "gordon"
    assert both["gordon"]["value_per_share"] == pytest.approx(out["value_per_share"])
    exit_only = DCF.calculate(**{**SIMPLE, "exit_ev_ebitda": 8.0,
                                 "terminal_method": "exit_multiple"})
    assert both["exit_multiple"]["value_per_share"] == pytest.approx(exit_only["value_per_share"])


def test_gordon_cross_check_is_blank_when_invalid_under_exit_method():
    out = DCF.calculate(**{**SIMPLE, "terminal_method": "exit_multiple",
                           "terminal_growth": 0.12})
    assert out["by_terminal_method"]["gordon"] is None
    assert out["by_terminal_method"]["exit_multiple"] is not None
