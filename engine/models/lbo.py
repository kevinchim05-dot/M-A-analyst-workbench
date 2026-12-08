"""Leveraged buyout (LBO): what return does a private-equity sponsor earn,
and what is the most it could pay and still hit its target IRR?

Simplifications, stated so they can be explained in an interview:
- interest is charged on each year's opening debt balance (no circularity);
- all cash left after mandatory amortisation repays senior debt (cash sweep);
- subordinated debt is repaid in full at exit (bullet);
- no dividends or recapitalisations, so IRR = MOIC ^ (1 / years) - 1.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Field, FinanceModel, ModelInputError
from engine.registry import register


@dataclass
class LBOInputs:
    entry_ebitda: float = Field(250.0, label="Entry LTM EBITDA", unit="$m", min=0.0001)
    entry_multiple: float = Field(9.0, label="Entry EV / EBITDA", unit="x", min=1, max=30)
    fees_pct: float = Field(0.02, label="Transaction fees", unit="% of EV", min=0, max=0.1)
    senior_debt_multiple: float = Field(3.5, label="Senior debt", unit="x EBITDA", min=0, max=8)
    senior_rate: float = Field(0.08, label="Senior interest rate", unit="%", min=0, max=0.2)
    senior_amortisation: float = Field(0.05, label="Senior mandatory amortisation",
                                       unit="% of original / yr", min=0, max=0.5)
    sub_debt_multiple: float = Field(1.5, label="Subordinated debt", unit="x EBITDA", min=0,
                                     max=4)
    sub_rate: float = Field(0.11, label="Subordinated interest rate", unit="%", min=0, max=0.25)
    ebitda_growth: float = Field(0.06, label="EBITDA growth", unit="% / yr", min=-0.2, max=0.4)
    da_pct_ebitda: float = Field(0.15, label="D&A", unit="% of EBITDA", min=0, max=0.6)
    capex_pct_ebitda: float = Field(0.15, label="Capex", unit="% of EBITDA", min=0, max=0.8)
    nwc_pct_ebitda_increase: float = Field(0.10, label="Working capital build",
                                           unit="% of EBITDA increase", min=0, max=1)
    tax_rate: float = Field(0.25, label="Tax rate", unit="%", min=0, max=0.5)
    hold_years: int = Field(5, label="Holding period", unit="years", min=1, max=10)
    exit_multiple: float = Field(9.0, label="Exit EV / EBITDA", unit="x", min=1, max=30)
    target_irr: float = Field(0.20, label="Sponsor target IRR", unit="%", min=0.05, max=0.5)
    shares_outstanding: float | None = Field(
        100.0, label="Target diluted shares", unit="m",
        help="Optional: converts the maximum price into a price per share",
    )
    net_debt: float = Field(500.0, label="Target existing net debt", unit="$m",
                            help="Refinanced at entry; used for the per-share price")


def _project(i: LBOInputs, entry_multiple: float) -> dict:
    entry_ev = i.entry_ebitda * entry_multiple
    fees = entry_ev * i.fees_pct
    senior0 = i.entry_ebitda * i.senior_debt_multiple
    sub0 = i.entry_ebitda * i.sub_debt_multiple
    sponsor_equity = entry_ev + fees - senior0 - sub0
    if sponsor_equity <= 0:
        raise ModelInputError("Debt exceeds the purchase price: the sponsor would invest nothing")

    senior, sub, cash, ebitda = senior0, sub0, 0.0, i.entry_ebitda
    years = []
    cash_shortfall = False
    for t in range(1, i.hold_years + 1):
        prev = ebitda
        ebitda = prev * (1 + i.ebitda_growth)
        da = ebitda * i.da_pct_ebitda
        interest = senior * i.senior_rate + sub * i.sub_rate
        tax = max(0.0, (ebitda - da - interest) * i.tax_rate)
        capex = ebitda * i.capex_pct_ebitda
        delta_nwc = max(0.0, ebitda - prev) * i.nwc_pct_ebitda_increase
        fcf = ebitda - interest - tax - capex - delta_nwc

        mandatory = min(senior, senior0 * i.senior_amortisation)
        available = fcf - mandatory
        sweep = min(max(available, 0.0), senior - mandatory)
        cash += available - sweep
        if cash < 0:
            cash_shortfall = True  # would need a revolver: flag it rather than hide it
        senior -= mandatory + sweep
        years.append({
            "year": t, "ebitda": ebitda, "interest": interest, "tax": tax, "capex": capex,
            "delta_nwc": delta_nwc, "fcf": fcf, "mandatory_repayment": mandatory,
            "cash_sweep": sweep, "senior_debt": senior, "sub_debt": sub, "cash": cash,
            "net_debt": senior + sub - cash,
            "leverage": (senior + sub - cash) / ebitda if ebitda > 0 else None,
        })

    exit_ev = ebitda * i.exit_multiple
    exit_net_debt = senior + sub - cash
    exit_equity = exit_ev - exit_net_debt
    moic = exit_equity / sponsor_equity
    irr = moic ** (1 / i.hold_years) - 1 if moic > 0 else -1.0
    return {
        "sources_and_uses": {
            "uses": {"purchase_enterprise_value": entry_ev, "fees": fees},
            "sources": {"senior_debt": senior0, "subordinated_debt": sub0,
                        "sponsor_equity": sponsor_equity},
        },
        "years": years,
        "exit_enterprise_value": exit_ev,
        "exit_net_debt": exit_net_debt,
        "exit_equity_value": exit_equity,
        "moic": moic,
        "irr": irr,
        "cash_shortfall": cash_shortfall,
    }


def _max_entry_multiple(i: LBOInputs) -> float | None:
    """Highest entry multiple at which IRR still meets the target (bisection).

    IRR falls as the price rises, because the debt is sized on EBITDA and the
    sponsor funds every extra dollar of price with equity.
    """
    debt_multiple = i.senior_debt_multiple + i.sub_debt_multiple
    lo = debt_multiple / (1 + i.fees_pct) + 1e-6  # just above "zero equity"
    hi = 50.0
    if _project(i, hi)["irr"] >= i.target_irr:
        return hi
    try:
        if _project(i, lo)["irr"] < i.target_irr:
            return None  # even the cheapest possible price misses the target
    except ModelInputError:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if _project(i, mid)["irr"] >= i.target_irr:
            lo = mid
        else:
            hi = mid
    return lo


@register
class LBO(FinanceModel):
    key = "lbo"
    name = "Leveraged buyout"
    description = "Sponsor IRR and MOIC, and the maximum price at a target IRR."
    Inputs = LBOInputs

    def run(self, i: LBOInputs) -> dict:
        out = _project(i, i.entry_multiple)
        max_multiple = _max_entry_multiple(i)
        out["max_entry_multiple_at_target_irr"] = max_multiple
        out["max_enterprise_value_at_target_irr"] = (
            max_multiple * i.entry_ebitda if max_multiple is not None else None
        )
        if max_multiple is not None and i.shares_outstanding:
            equity = max_multiple * i.entry_ebitda - i.net_debt
            out["max_price_per_share_at_target_irr"] = equity / i.shares_outstanding
        return out
