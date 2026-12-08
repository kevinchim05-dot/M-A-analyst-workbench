"""Shared maths for multiples-based valuation (trading comps, precedents)."""

from __future__ import annotations

from typing import Any

import numpy as np

from engine.base import ModelInputError


def ratio(numerator: float | None, denominator: float | None) -> float | None:
    """A multiple, or None when it is meaningless (missing or non-positive base)."""
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator


def quartiles(values: list[float | None]) -> dict[str, Any] | None:
    """25th percentile, median, 75th percentile, mean and count of valid values."""
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    arr = np.asarray(clean, dtype=float)
    return {
        "low": float(np.percentile(arr, 25)),
        "median": float(np.median(arr)),
        "high": float(np.percentile(arr, 75)),
        "mean": float(arr.mean()),
        "count": len(clean),
    }


def implied_per_share(
    stats: dict[str, Any] | None,
    target_metric: float | None,
    net_debt: float,
    shares: float,
    *,
    is_equity_multiple: bool = False,
) -> dict[str, float] | None:
    """Apply a multiple range to the target's metric and convert to value per share.

    EV multiples give enterprise value, so net debt is subtracted to reach equity.
    Equity multiples (P/E) give equity value directly.
    """
    if stats is None or target_metric is None or target_metric <= 0:
        return None
    if shares <= 0:
        raise ModelInputError("Shares outstanding must be positive")
    result = {}
    for point in ("low", "median", "high"):
        value = stats[point] * target_metric
        equity = value if is_equity_multiple else value - net_debt
        result[point] = equity / shares
    return result


def require_rows(rows: list[dict[str, Any]], what: str) -> None:
    if not rows:
        raise ModelInputError(f"Add at least one {what}")
    for n, row in enumerate(rows, start=1):
        if not row.get("name"):
            raise ModelInputError(f"{what.capitalize()} {n} needs a name")
