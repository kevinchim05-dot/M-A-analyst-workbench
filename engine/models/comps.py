"""Trading comparables: value the target at the multiples similar listed
companies trade on today (25th to 75th percentile range, median as midpoint)."""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Field, FinanceModel
from engine.multiples import implied_per_share, quartiles, ratio, require_rows
from engine.registry import register

# Illustrative peers in $m. The pipeline replaces these with real market data.
EXAMPLE_PEERS = [
    {"name": "Peer A", "enterprise_value": 12000, "market_cap": 10000,
     "revenue": 4000, "ebitda": 1000, "net_income": 600},
    {"name": "Peer B", "enterprise_value": 8000, "market_cap": 7000,
     "revenue": 3200, "ebitda": 700, "net_income": 420},
    {"name": "Peer C", "enterprise_value": 15000, "market_cap": 13500,
     "revenue": 5000, "ebitda": 1400, "net_income": 800},
    {"name": "Peer D", "enterprise_value": 6000, "market_cap": 4500,
     "revenue": 2500, "ebitda": 500, "net_income": 250},
]


@dataclass
class CompsInputs:
    peers: list = Field(
        EXAMPLE_PEERS, label="Peer companies",
        item_fields=["name", "enterprise_value", "market_cap", "revenue", "ebitda", "net_income"],
        help="Last-twelve-months figures in $m",
    )
    target_revenue: float = Field(1000.0, label="Target revenue", unit="$m", min=0)
    target_ebitda: float = Field(250.0, label="Target EBITDA", unit="$m")
    target_net_income: float = Field(140.0, label="Target net income", unit="$m")
    net_debt: float = Field(500.0, label="Target net debt", unit="$m")
    shares_outstanding: float = Field(100.0, label="Target diluted shares", unit="m", min=0.0001)


@register
class TradingComps(FinanceModel):
    key = "comps"
    name = "Trading comparables"
    description = "Value implied by the multiples of similar listed companies."
    Inputs = CompsInputs

    def run(self, i: CompsInputs) -> dict:
        require_rows(i.peers, "peer")
        rows = []
        for p in i.peers:
            rows.append({
                "name": p["name"],
                "ev_revenue": ratio(p.get("enterprise_value"), p.get("revenue")),
                "ev_ebitda": ratio(p.get("enterprise_value"), p.get("ebitda")),
                "pe": ratio(p.get("market_cap"), p.get("net_income")),
            })

        stats = {k: quartiles([r[k] for r in rows]) for k in ("ev_revenue", "ev_ebitda", "pe")}
        implied = {
            "ev_revenue": implied_per_share(stats["ev_revenue"], i.target_revenue, i.net_debt,
                                            i.shares_outstanding),
            "ev_ebitda": implied_per_share(stats["ev_ebitda"], i.target_ebitda, i.net_debt,
                                           i.shares_outstanding),
            "pe": implied_per_share(stats["pe"], i.target_net_income, i.net_debt,
                                    i.shares_outstanding, is_equity_multiple=True),
        }
        return {"peers": rows, "multiples": stats, "implied_value_per_share": implied}
