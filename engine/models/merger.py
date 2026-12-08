"""Accretion / dilution (merger model): does the deal raise or lower the
buyer's earnings per share in the first full year?

Pro forma net income
    = acquirer NI + target NI
    + after-tax synergies
    - after-tax interest on new debt
    - after-tax interest no longer earned on cash spent
    - after-tax amortisation of new intangibles (from purchase price allocation)
Pro forma shares = acquirer shares + new shares issued to target holders.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Field, FinanceModel, ModelInputError
from engine.registry import register


@dataclass
class MergerInputs:
    acquirer_share_price: float = Field(100.0, label="Acquirer share price", unit="$", min=0.01)
    acquirer_shares: float = Field(500.0, label="Acquirer diluted shares", unit="m", min=0.0001)
    acquirer_net_income: float = Field(2500.0, label="Acquirer net income (next year)", unit="$m")
    target_share_price: float = Field(40.0, label="Target share price (undisturbed)", unit="$",
                                      min=0.01)
    target_shares: float = Field(100.0, label="Target diluted shares", unit="m", min=0.0001)
    target_net_income: float = Field(250.0, label="Target net income (next year)", unit="$m")
    offer_premium: float = Field(0.30, label="Offer premium", unit="%", min=0, max=2)
    pct_stock: float = Field(0.50, label="Paid in acquirer stock", unit="%", min=0, max=1)
    pct_debt: float = Field(0.30, label="Paid with new debt", unit="%", min=0, max=1,
                            help="The rest is paid from cash on hand")
    cost_of_debt: float = Field(0.06, label="Interest rate on new debt", unit="%", min=0, max=0.2)
    interest_on_cash: float = Field(0.04, label="Interest earned on cash", unit="%", min=0,
                                    max=0.1, help="Income given up on cash spent")
    tax_rate: float = Field(0.25, label="Tax rate", unit="%", min=0, max=0.5)
    pre_tax_synergies: float = Field(100.0, label="Run-rate pre-tax synergies", unit="$m", min=0)
    synergy_realisation: float = Field(0.50, label="Synergies achieved in year 1", unit="%",
                                       min=0, max=1)
    transaction_fees: float = Field(50.0, label="Transaction fees (paid in cash)", unit="$m",
                                    min=0)
    new_intangible_amortisation: float = Field(
        40.0, label="New intangibles amortisation", unit="$m / yr", min=0,
        help="Annual pre-tax amortisation from the purchase price allocation",
    )


@register
class Merger(FinanceModel):
    key = "merger"
    name = "Accretion / dilution"
    description = "Year-1 EPS impact on the acquirer, by cash, stock and debt mix."
    Inputs = MergerInputs

    def run(self, i: MergerInputs) -> dict:
        pct_cash = 1 - i.pct_stock - i.pct_debt
        if pct_cash < -1e-9:
            raise ModelInputError("Stock % plus debt % cannot exceed 100%")
        pct_cash = max(pct_cash, 0.0)

        offer_price = i.target_share_price * (1 + i.offer_premium)
        purchase_equity_value = offer_price * i.target_shares

        stock_consideration = purchase_equity_value * i.pct_stock
        debt_raised = purchase_equity_value * i.pct_debt
        cash_used = purchase_equity_value * pct_cash + i.transaction_fees
        new_shares = stock_consideration / i.acquirer_share_price
        exchange_ratio = offer_price * i.pct_stock / i.acquirer_share_price

        after_tax = 1 - i.tax_rate
        synergies_after_tax = i.pre_tax_synergies * i.synergy_realisation * after_tax
        debt_interest_after_tax = debt_raised * i.cost_of_debt * after_tax
        foregone_interest_after_tax = cash_used * i.interest_on_cash * after_tax
        amortisation_after_tax = i.new_intangible_amortisation * after_tax

        pro_forma_net_income = (
            i.acquirer_net_income + i.target_net_income + synergies_after_tax
            - debt_interest_after_tax - foregone_interest_after_tax - amortisation_after_tax
        )
        pro_forma_shares = i.acquirer_shares + new_shares
        standalone_eps = i.acquirer_net_income / i.acquirer_shares
        pro_forma_eps = pro_forma_net_income / pro_forma_shares
        accretion = pro_forma_eps / standalone_eps - 1 if standalone_eps else None

        # Pre-tax run-rate synergies at which year-1 EPS is exactly unchanged.
        income_without_synergies = pro_forma_net_income - synergies_after_tax
        needed_after_tax = standalone_eps * pro_forma_shares - income_without_synergies
        breakeven_synergies = (
            needed_after_tax / (after_tax * i.synergy_realisation)
            if after_tax > 0 and i.synergy_realisation > 0 else None
        )

        acquirer_pe = i.acquirer_share_price / standalone_eps if standalone_eps > 0 else None
        target_eps = i.target_net_income / i.target_shares
        purchase_pe = offer_price / target_eps if target_eps > 0 else None

        return {
            "offer_price_per_share": offer_price,
            "purchase_equity_value": purchase_equity_value,
            "pct_cash": pct_cash,
            "stock_consideration": stock_consideration,
            "debt_raised": debt_raised,
            "cash_used": cash_used,
            "new_shares_issued": new_shares,
            "exchange_ratio": exchange_ratio,
            "bridge": {
                "acquirer_net_income": i.acquirer_net_income,
                "target_net_income": i.target_net_income,
                "synergies_after_tax": synergies_after_tax,
                "new_debt_interest_after_tax": -debt_interest_after_tax,
                "foregone_interest_after_tax": -foregone_interest_after_tax,
                "intangible_amortisation_after_tax": -amortisation_after_tax,
            },
            "pro_forma_net_income": pro_forma_net_income,
            "pro_forma_shares": pro_forma_shares,
            "standalone_eps": standalone_eps,
            "pro_forma_eps": pro_forma_eps,
            "accretion_dilution": accretion,
            "is_accretive": bool(accretion is not None and accretion > 0),
            "breakeven_pre_tax_synergies": breakeven_synergies,
            "acquirer_pe": acquirer_pe,
            "purchase_pe": purchase_pe,
            "target_holders_ownership": new_shares / pro_forma_shares,
        }
