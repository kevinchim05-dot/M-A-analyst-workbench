import pytest

from engine import ModelInputError
from engine.models.comps import TradingComps
from engine.models.precedents import PrecedentTransactions
from engine.multiples import quartiles, ratio

PEERS = [
    {"name": "A", "enterprise_value": 1000, "market_cap": 800, "revenue": 500, "ebitda": 100,
     "net_income": 50},   # 2.0x, 10x, 16x
    {"name": "B", "enterprise_value": 1200, "market_cap": 1000, "revenue": 400, "ebitda": 100,
     "net_income": 50},   # 3.0x, 12x, 20x
    {"name": "C", "enterprise_value": 1400, "market_cap": 1200, "revenue": 350, "ebitda": 100,
     "net_income": 50},   # 4.0x, 14x, 24x
]


def test_ratio_ignores_meaningless_multiples():
    assert ratio(100, 0) is None
    assert ratio(100, -5) is None
    assert ratio(None, 10) is None
    assert ratio(100, 50) == 2


def test_quartiles_skip_missing_values():
    stats = quartiles([10, None, 12, 14])
    assert stats == {"low": 11.0, "median": 12.0, "high": 13.0, "mean": 12.0, "count": 3}
    assert quartiles([None]) is None


def test_comps_implied_values():
    out = TradingComps.calculate(
        peers=PEERS, target_revenue=200, target_ebitda=50, target_net_income=30,
        net_debt=100, shares_outstanding=10,
    )
    ev_ebitda = out["multiples"]["ev_ebitda"]
    assert (ev_ebitda["low"], ev_ebitda["median"], ev_ebitda["high"]) == (11.0, 12.0, 13.0)
    # EV/EBITDA median: 12x x 50 = 600 EV - 100 net debt = 500 / 10 shares = $50
    assert out["implied_value_per_share"]["ev_ebitda"]["median"] == pytest.approx(50.0)
    # P/E median 20x x 30 = 600 equity (no net debt adjustment) / 10 = $60
    assert out["implied_value_per_share"]["pe"]["median"] == pytest.approx(60.0)


def test_comps_with_negative_target_ebitda_returns_no_ebitda_value():
    out = TradingComps.calculate(peers=PEERS, target_ebitda=-10)
    assert out["implied_value_per_share"]["ev_ebitda"] is None
    assert out["implied_value_per_share"]["ev_revenue"] is not None


def test_comps_needs_peers():
    with pytest.raises(ModelInputError, match="at least one peer"):
        TradingComps.calculate(peers=[])


def test_precedents_implied_values():
    deals = [
        {"name": "X", "enterprise_value": 900, "revenue": 300, "ebitda": 90},   # 3x, 10x
        {"name": "Y", "enterprise_value": 1500, "revenue": 300, "ebitda": 100},  # 5x, 15x
    ]
    out = PrecedentTransactions.calculate(
        transactions=deals, target_revenue=100, target_ebitda=40, net_debt=50,
        shares_outstanding=5,
    )
    # median EV/EBITDA 12.5x x 40 = 500 - 50 = 450 / 5 = $90
    assert out["implied_value_per_share"]["ev_ebitda"]["median"] == pytest.approx(90.0)
    assert out["multiples"]["ev_revenue"]["median"] == pytest.approx(4.0)


def test_default_example_data_runs():
    assert TradingComps.calculate()["implied_value_per_share"]["ev_ebitda"]["median"] > 0
    assert PrecedentTransactions.calculate()["multiples"]["ev_ebitda"]["count"] == 4
