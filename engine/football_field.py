"""Football field: every valuation method's per-share range on one chart,
with the offer price drawn across them. This is the summary page of a
banker's valuation book."""

from __future__ import annotations

from typing import Any

from engine.models.comps import CompsInputs, TradingComps
from engine.models.dcf import DCF, DCFInputs
from engine.models.lbo import LBO, LBOInputs
from engine.models.precedents import PrecedentsInputs, PrecedentTransactions
from engine.sensitivity import around, grid_range, two_way


def build(
    bars: list[dict[str, Any]],
    offer_price: float | None = None,
    current_price: float | None = None,
) -> dict[str, Any]:
    """Tidy bars (label, low, high) into chart-ready data with a padded axis."""
    clean = []
    for bar in bars:
        if bar.get("low") is None or bar.get("high") is None:
            continue
        low, high = sorted((float(bar["low"]), float(bar["high"])))
        clean.append({"label": bar["label"], "low": low, "high": high,
                      "method": bar.get("method", "")})
    points = [v for b in clean for v in (b["low"], b["high"])]
    points += [p for p in (offer_price, current_price) if p is not None]
    if not points:
        return {"bars": [], "offer_price": offer_price, "current_price": current_price,
                "axis": None}
    lo, hi = min(points), max(points)
    pad = (hi - lo) * 0.1 or abs(hi) * 0.1 or 1.0
    return {
        "bars": clean,
        "offer_price": offer_price,
        "current_price": current_price,
        "axis": {"min": lo - pad, "max": hi + pad},
    }


def standard(
    dcf: DCFInputs,
    comps: CompsInputs,
    precedents: PrecedentsInputs,
    lbo: LBOInputs,
    week52_low: float | None = None,
    week52_high: float | None = None,
    offer_price: float | None = None,
    current_price: float | None = None,
) -> dict[str, Any]:
    """The usual banker football field built from the four models.

    - DCF: WACC +/- 1% and terminal growth +/- 0.5% around the base case.
    - Comps and precedents: 25th to 75th percentile EV/EBITDA.
    - LBO: price a sponsor could pay at a 25% (low) to 15% (high) IRR.
    - 52-week trading range, when given.
    """
    base_wacc = DCF.calculate(dcf)["wacc"]
    dcf_table = two_way(
        DCF, "wacc_override", around(base_wacc, 0.01, 3),
        "terminal_growth", around(dcf.terminal_growth, 0.005, 3),
        "value_per_share", base_inputs=dcf,
    )
    dcf_range = grid_range(dcf_table)

    comps_out = TradingComps().run(comps)["implied_value_per_share"]["ev_ebitda"]
    prec_out = PrecedentTransactions().run(precedents)["implied_value_per_share"]["ev_ebitda"]
    lbo_low = LBO.calculate(lbo, target_irr=0.25).get("max_price_per_share_at_target_irr")
    lbo_high = LBO.calculate(lbo, target_irr=0.15).get("max_price_per_share_at_target_irr")

    bars = [
        {"label": "52-week trading range", "method": "market", "low": week52_low,
         "high": week52_high},
        {"label": "Trading comps (EV/EBITDA)", "method": "comps",
         "low": comps_out and comps_out["low"], "high": comps_out and comps_out["high"]},
        {"label": "Precedent transactions (EV/EBITDA)", "method": "precedents",
         "low": prec_out and prec_out["low"], "high": prec_out and prec_out["high"]},
        {"label": "DCF (WACC ±1%, g ±0.5%)", "method": "dcf",
         "low": dcf_range and dcf_range[0], "high": dcf_range and dcf_range[1]},
        {"label": "LBO (15–25% IRR)", "method": "lbo", "low": lbo_low, "high": lbo_high},
    ]
    return build(bars, offer_price=offer_price, current_price=current_price)
