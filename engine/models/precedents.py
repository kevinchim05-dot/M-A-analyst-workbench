"""Precedent transactions: value the target at the multiples buyers paid in
similar past deals. These multiples already include a control premium, so
precedents usually value a company above trading comps."""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Field, FinanceModel
from engine.multiples import implied_per_share, quartiles, ratio, require_rows
from engine.registry import register

# Illustrative past deals in $m. The pipeline fills these from the deal database.
EXAMPLE_TRANSACTIONS = [
    {"name": "Deal 1", "year": 2023, "enterprise_value": 5200, "revenue": 1600, "ebitda": 420},
    {"name": "Deal 2", "year": 2024, "enterprise_value": 9800, "revenue": 2900, "ebitda": 760},
    {"name": "Deal 3", "year": 2024, "enterprise_value": 3100, "revenue": 1100, "ebitda": 260},
    {"name": "Deal 4", "year": 2025, "enterprise_value": 14500, "revenue": 4100, "ebitda": 1150},
]


@dataclass
class PrecedentsInputs:
    transactions: list = Field(
        EXAMPLE_TRANSACTIONS, label="Precedent transactions",
        item_fields=["name", "year", "enterprise_value", "revenue", "ebitda"],
        help="Transaction enterprise value and target LTM figures at announcement, $m",
    )
    target_revenue: float = Field(1000.0, label="Target revenue", unit="$m", min=0)
    target_ebitda: float = Field(250.0, label="Target EBITDA", unit="$m")
    net_debt: float = Field(500.0, label="Target net debt", unit="$m")
    shares_outstanding: float = Field(100.0, label="Target diluted shares", unit="m", min=0.0001)


@register
class PrecedentTransactions(FinanceModel):
    key = "precedents"
    name = "Precedent transactions"
    description = "Value implied by multiples paid in comparable past acquisitions."
    Inputs = PrecedentsInputs

    def run(self, i: PrecedentsInputs) -> dict:
        require_rows(i.transactions, "transaction")
        rows = [
            {
                "name": t["name"],
                "year": t.get("year"),
                "ev_revenue": ratio(t.get("enterprise_value"), t.get("revenue")),
                "ev_ebitda": ratio(t.get("enterprise_value"), t.get("ebitda")),
            }
            for t in i.transactions
        ]
        stats = {k: quartiles([r[k] for r in rows]) for k in ("ev_revenue", "ev_ebitda")}
        implied = {
            "ev_revenue": implied_per_share(stats["ev_revenue"], i.target_revenue, i.net_debt,
                                            i.shares_outstanding),
            "ev_ebitda": implied_per_share(stats["ev_ebitda"], i.target_ebitda, i.net_debt,
                                           i.shares_outstanding),
        }
        return {"transactions": rows, "multiples": stats, "implied_value_per_share": implied}
