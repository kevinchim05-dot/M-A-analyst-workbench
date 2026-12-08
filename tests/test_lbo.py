"""LBO checked against hand-worked debt schedules."""

import pytest

from engine import ModelInputError
from engine.models.lbo import LBO

# Strip everything out so the cash flows are easy to follow by hand.
PLAIN = {
    "entry_ebitda": 100.0, "fees_pct": 0.0, "senior_rate": 0.10, "senior_amortisation": 0.0,
    "sub_debt_multiple": 0.0, "sub_rate": 0.0, "ebitda_growth": 0.0, "da_pct_ebitda": 0.0,
    "capex_pct_ebitda": 0.0, "nwc_pct_ebitda_increase": 0.0, "tax_rate": 0.0, "hold_years": 5,
}


def test_no_debt_buyout_returns_cash_build():
    out = LBO.calculate(**PLAIN, entry_multiple=10.0, exit_multiple=10.0,
                        senior_debt_multiple=0.0)
    # Equity 1,000; FCF 100 a year piles up as cash -> exit equity 1,000 + 500
    assert out["sources_and_uses"]["sources"]["sponsor_equity"] == pytest.approx(1000.0)
    assert out["exit_equity_value"] == pytest.approx(1500.0)
    assert out["moic"] == pytest.approx(1.5)
    assert out["irr"] == pytest.approx(1.5 ** 0.2 - 1)


def test_cash_sweep_pays_down_senior_debt():
    out = LBO.calculate(**PLAIN, entry_multiple=8.0, exit_multiple=8.0,
                        senior_debt_multiple=3.0)
    # Equity 800 - 300 = 500. Debt 300 at 10%, every spare dollar repays it:
    # Y1 interest 30, FCF 70 -> debt 230; Y2 23, 77 -> 153; Y3 15.3, 84.7 -> 68.3
    # Y4 6.83, FCF 93.17 repays 68.3, 24.87 to cash; Y5 no interest, cash 124.87
    debt = [y["senior_debt"] for y in out["years"]]
    assert debt == pytest.approx([230.0, 153.0, 68.3, 0.0, 0.0])
    assert out["years"][-1]["cash"] == pytest.approx(124.87)
    assert out["exit_equity_value"] == pytest.approx(924.87)
    assert out["moic"] == pytest.approx(924.87 / 500)
    assert out["cash_shortfall"] is False


def test_taxes_are_charged_after_interest():
    out = LBO.calculate(**{**PLAIN, "tax_rate": 0.25, "hold_years": 1}, entry_multiple=8.0,
                        exit_multiple=8.0, senior_debt_multiple=3.0)
    # Taxable income 100 - 30 interest = 70 -> tax 17.5 -> FCF 52.5
    assert out["years"][0]["tax"] == pytest.approx(17.5)
    assert out["years"][0]["fcf"] == pytest.approx(52.5)


def test_max_entry_multiple_hits_target_irr():
    inputs = {"target_irr": 0.20}
    out = LBO.calculate(**inputs)
    m = out["max_entry_multiple_at_target_irr"]
    assert m is not None
    check = LBO.calculate(**inputs, entry_multiple=m)
    assert check["irr"] == pytest.approx(0.20, abs=1e-6)
    # Paying more than that multiple must earn less than the target
    assert LBO.calculate(**inputs, entry_multiple=m + 0.5)["irr"] < 0.20


def test_higher_price_means_lower_return():
    cheap = LBO.calculate(entry_multiple=8.0)["irr"]
    dear = LBO.calculate(entry_multiple=11.0)["irr"]
    assert cheap > dear


def test_rejects_debt_above_price():
    with pytest.raises(ModelInputError, match="Debt exceeds"):
        LBO.calculate(entry_multiple=4.0, senior_debt_multiple=4.0, sub_debt_multiple=1.0)


def test_cash_shortfall_is_flagged():
    out = LBO.calculate(**{**PLAIN, "capex_pct_ebitda": 0.9, "senior_amortisation": 0.2},
                        entry_multiple=10.0, exit_multiple=10.0, senior_debt_multiple=5.0)
    assert out["cash_shortfall"] is True
