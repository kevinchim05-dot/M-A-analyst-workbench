"""Accretion / dilution checked against hand calculations."""

import pytest

from engine import ModelInputError
from engine.models.merger import Merger

# Hand-checkable deal: acquirer $50/share, 100m shares, NI $500m (EPS $5.00, P/E 10x).
# Target $20/share, 50m shares, NI $100m; 25% premium -> $25 offer, $1,250m equity.
BASE = {
    "acquirer_share_price": 50.0, "acquirer_shares": 100.0, "acquirer_net_income": 500.0,
    "target_share_price": 20.0, "target_shares": 50.0, "target_net_income": 100.0,
    "offer_premium": 0.25, "cost_of_debt": 0.08, "interest_on_cash": 0.04, "tax_rate": 0.25,
    "pre_tax_synergies": 0.0, "synergy_realisation": 1.0, "transaction_fees": 0.0,
    "new_intangible_amortisation": 0.0,
}


def test_all_stock_deal():
    out = Merger.calculate(**BASE, pct_stock=1.0, pct_debt=0.0)
    # $1,250m / $50 = 25m new shares; PF NI 600 / 125m shares = $4.80 -> 4% dilutive
    assert out["offer_price_per_share"] == pytest.approx(25.0)
    assert out["new_shares_issued"] == pytest.approx(25.0)
    assert out["exchange_ratio"] == pytest.approx(0.5)
    assert out["pro_forma_eps"] == pytest.approx(4.80)
    assert out["accretion_dilution"] == pytest.approx(-0.04)
    assert out["is_accretive"] is False
    # Classic rule: paying 12.5x target earnings with 10x acquirer paper dilutes.
    assert out["acquirer_pe"] == pytest.approx(10.0)
    assert out["purchase_pe"] == pytest.approx(12.5)
    assert out["target_holders_ownership"] == pytest.approx(0.20)


def test_all_debt_deal():
    out = Merger.calculate(**BASE, pct_stock=0.0, pct_debt=1.0)
    # Interest 1,250 x 8% = 100, after tax 75 -> PF NI = 525 on 100m shares = $5.25
    assert out["pro_forma_eps"] == pytest.approx(5.25)
    assert out["accretion_dilution"] == pytest.approx(0.05)
    assert out["is_accretive"] is True


def test_all_cash_deal_with_fees():
    out = Merger.calculate(**{**BASE, "transaction_fees": 50.0}, pct_stock=0.0, pct_debt=0.0)
    # Cash used 1,300 x 4% x 75% = 39 lost -> PF NI = 561 -> EPS $5.61
    assert out["cash_used"] == pytest.approx(1300.0)
    assert out["pro_forma_eps"] == pytest.approx(5.61)


def test_synergies_and_amortisation_flow_through_after_tax():
    out = Merger.calculate(
        **{**BASE, "pre_tax_synergies": 80.0, "synergy_realisation": 0.5,
           "new_intangible_amortisation": 20.0},
        pct_stock=1.0, pct_debt=0.0,
    )
    # +80 x 50% x 75% = +30, -20 x 75% = -15 -> PF NI 615 / 125 = $4.92
    assert out["pro_forma_eps"] == pytest.approx(4.92)


def test_breakeven_synergies_make_the_deal_eps_neutral():
    out = Merger.calculate(**BASE, pct_stock=1.0, pct_debt=0.0)
    # Need PF NI = $5 x 125m = 625 -> 25 after tax -> 33.33 pre-tax
    assert out["breakeven_pre_tax_synergies"] == pytest.approx(100 / 3)
    check = Merger.calculate(
        **{**BASE, "pre_tax_synergies": out["breakeven_pre_tax_synergies"]},
        pct_stock=1.0, pct_debt=0.0,
    )
    assert check["accretion_dilution"] == pytest.approx(0.0, abs=1e-12)


def test_bridge_adds_up_to_pro_forma_net_income():
    out = Merger.calculate()
    assert sum(out["bridge"].values()) == pytest.approx(out["pro_forma_net_income"])


def test_rejects_mix_over_100_percent():
    with pytest.raises(ModelInputError, match="cannot exceed 100%"):
        Merger.calculate(pct_stock=0.7, pct_debt=0.5)
