"""Discounted cash flow (DCF) valuation of the target on a standalone basis.

Unlevered free cash flow each year:
    EBIT x (1 - tax) + D&A - capex - increase in net working capital
discounted at WACC, plus a terminal value (Gordon growth or exit multiple).
All money amounts are in the same unit as the inputs (USD millions on the site).
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Field, FinanceModel, ModelInputError
from engine.registry import register


def capm_cost_of_equity(risk_free_rate: float, beta: float, equity_risk_premium: float) -> float:
    return risk_free_rate + beta * equity_risk_premium


def wacc(
    cost_of_equity: float, pre_tax_cost_of_debt: float, tax_rate: float, debt_to_capital: float
) -> float:
    """Weighted average cost of capital with the interest tax shield."""
    if not 0 <= debt_to_capital < 1:
        raise ModelInputError("Debt / capital must be between 0% and 100%")
    return (1 - debt_to_capital) * cost_of_equity + debt_to_capital * pre_tax_cost_of_debt * (
        1 - tax_rate
    )


def per_year(custom: list, constant: float, years: int, what: str) -> list[float]:
    """Use a custom year-by-year list when given, otherwise repeat the single value."""
    if not custom:
        return [constant] * years
    if len(custom) != years:
        raise ModelInputError(
            f"Custom {what} needs exactly {years} values (one per year), got {len(custom)}"
        )
    return [float(v) for v in custom]


@dataclass
class DCFInputs:
    base_revenue: float = Field(1000.0, label="Last-twelve-months revenue", unit="$m", min=0)
    revenue_growth: float = Field(0.06, label="Annual revenue growth", unit="%", min=-0.2, max=0.5)
    ebitda_margin: float = Field(0.25, label="EBITDA margin", unit="%", min=-0.5, max=0.8)
    revenue_growth_by_year: list = Field(
        [], label="Custom revenue growth by year", unit="%",
        help="Optional: one rate per projection year, e.g. fading 8% to 4%. "
             "Leave empty to use the single growth rate",
    )
    ebitda_margin_by_year: list = Field(
        [], label="Custom EBITDA margin by year", unit="%",
        help="Optional: one margin per projection year. Leave empty to use the single margin",
    )
    da_pct_revenue: float = Field(0.04, label="D&A", unit="% of revenue", min=0, max=0.3)
    capex_pct_revenue: float = Field(0.05, label="Capex", unit="% of revenue", min=0, max=0.4)
    nwc_pct_revenue: float = Field(
        0.10, label="Net working capital", unit="% of revenue", min=-0.3, max=0.5,
        help="Cash flow falls by this % of each year's revenue increase",
    )
    tax_rate: float = Field(0.25, label="Tax rate", unit="%", min=0, max=0.5)
    risk_free_rate: float = Field(0.042, label="Risk-free rate", unit="%", min=0, max=0.1,
                                  help="10-year US Treasury yield (FRED)")
    beta: float = Field(1.1, label="Levered beta", min=0, max=3)
    equity_risk_premium: float = Field(0.05, label="Equity risk premium", unit="%", min=0.02,
                                       max=0.1, help="Damodaran implied ERP")
    pre_tax_cost_of_debt: float = Field(0.06, label="Pre-tax cost of debt", unit="%", min=0,
                                        max=0.2)
    debt_to_capital: float = Field(0.25, label="Target debt / capital", unit="%", min=0, max=0.9)
    wacc_override: float | None = Field(None, label="WACC override", unit="%", min=0.01,
                                        max=0.3, help="Leave blank to build WACC from CAPM")
    projection_years: int = Field(5, label="Projection years", min=3, max=10)
    terminal_method: str = Field("gordon", label="Terminal value method",
                                 choices=["gordon", "exit_multiple"])
    terminal_growth: float = Field(0.025, label="Terminal growth", unit="%", min=-0.02, max=0.05)
    exit_ev_ebitda: float = Field(10.0, label="Exit EV / EBITDA", unit="x", min=1, max=40)
    mid_year_convention: bool = Field(True, label="Mid-year discounting")
    net_debt: float = Field(500.0, label="Net debt", unit="$m",
                            help="Total debt minus cash; negative for net cash")
    shares_outstanding: float = Field(100.0, label="Diluted shares", unit="m", min=0.0001)
    offer_price: float | None = Field(None, label="Offer price per share", unit="$",
                                      help="Optional: compares the DCF value with the bid")


@register
class DCF(FinanceModel):
    key = "dcf"
    name = "Discounted cash flow"
    description = "Standalone intrinsic value from projected unlevered free cash flow."
    Inputs = DCFInputs

    def run(self, i: DCFInputs) -> dict:
        if i.terminal_method not in ("gordon", "exit_multiple"):
            raise ModelInputError(f"Unknown terminal method '{i.terminal_method}'")
        if i.shares_outstanding <= 0:
            raise ModelInputError("Shares outstanding must be positive")

        cost_of_equity = capm_cost_of_equity(i.risk_free_rate, i.beta, i.equity_risk_premium)
        if i.wacc_override is not None:
            rate = i.wacc_override
        else:
            rate = wacc(cost_of_equity, i.pre_tax_cost_of_debt, i.tax_rate, i.debt_to_capital)
        if i.terminal_method == "gordon" and rate <= i.terminal_growth:
            raise ModelInputError("WACC must be above terminal growth for the Gordon method")
        growth = per_year(i.revenue_growth_by_year, i.revenue_growth, i.projection_years,
                          "revenue growth")
        margin = per_year(i.ebitda_margin_by_year, i.ebitda_margin, i.projection_years,
                          "EBITDA margin")

        years = []
        prev_revenue = i.base_revenue
        pv_fcf_total = 0.0
        for t in range(1, i.projection_years + 1):
            revenue = prev_revenue * (1 + growth[t - 1])
            ebitda = revenue * margin[t - 1]
            da = revenue * i.da_pct_revenue
            ebit = ebitda - da
            nopat = ebit * (1 - i.tax_rate)
            capex = revenue * i.capex_pct_revenue
            delta_nwc = (revenue - prev_revenue) * i.nwc_pct_revenue
            fcf = nopat + da - capex - delta_nwc
            period = t - 0.5 if i.mid_year_convention else t
            discount_factor = (1 + rate) ** -period
            pv = fcf * discount_factor
            pv_fcf_total += pv
            years.append({
                "year": t, "revenue_growth": growth[t - 1], "ebitda_margin": margin[t - 1],
                "revenue": revenue, "ebitda": ebitda, "da": da, "ebit": ebit,
                "nopat": nopat, "capex": capex, "delta_nwc": delta_nwc, "fcf": fcf,
                "discount_factor": discount_factor, "pv_fcf": pv,
            })
            prev_revenue = revenue

        final = years[-1]
        discount_n = (1 + rate) ** -i.projection_years  # terminal value is a year-end amount

        def value_with(tv: float) -> dict:
            ev = pv_fcf_total + tv * discount_n
            return {"terminal_value": tv, "enterprise_value": ev,
                    "value_per_share": (ev - i.net_debt) / i.shares_outstanding}

        # Both methods are always computed so each can cross-check the other;
        # the chosen method drives the headline value.
        methods = {
            "gordon": (
                value_with(final["fcf"] * (1 + i.terminal_growth) / (rate - i.terminal_growth))
                if rate > i.terminal_growth else None
            ),
            "exit_multiple": value_with(final["ebitda"] * i.exit_ev_ebitda),
        }
        terminal_value = methods[i.terminal_method]["terminal_value"]
        pv_terminal = terminal_value * discount_n

        enterprise_value = pv_fcf_total + pv_terminal
        equity_value = enterprise_value - i.net_debt
        per_share = equity_value / i.shares_outstanding

        # Cross-checks bankers look at: what the terminal value implies.
        implied_exit_multiple = terminal_value / final["ebitda"] if final["ebitda"] else None
        implied_growth = (
            (terminal_value * rate - final["fcf"]) / (terminal_value + final["fcf"])
            if terminal_value + final["fcf"] else None
        )

        out = {
            "cost_of_equity": cost_of_equity,
            "wacc": rate,
            "years": years,
            "sum_pv_fcf": pv_fcf_total,
            "terminal_value": terminal_value,
            "pv_terminal_value": pv_terminal,
            "terminal_value_pct_of_ev": pv_terminal / enterprise_value if enterprise_value else None,
            "enterprise_value": enterprise_value,
            "equity_value": equity_value,
            "value_per_share": per_share,
            "implied_exit_multiple": implied_exit_multiple,
            "implied_terminal_growth": implied_growth,
            "terminal_method": i.terminal_method,
            "by_terminal_method": methods,
        }
        if i.offer_price:
            out["offer_premium_to_dcf"] = i.offer_price / per_share - 1 if per_share > 0 else None
        return out
