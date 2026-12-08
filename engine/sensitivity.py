"""Two-way sensitivity tables: flex two assumptions, read one output."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from engine.base import FinanceModel, ModelInputError


def around(center: float, step: float, n: int = 5) -> list[float]:
    """``n`` evenly spaced values centred on ``center`` (n odd keeps it in the middle)."""
    half = (n - 1) / 2
    return [center + (k - half) * step for k in range(n)]


def two_way(
    model: type[FinanceModel],
    row: str,
    row_values: Sequence[float],
    col: str,
    col_values: Sequence[float],
    output: str | Callable[[dict], Any],
    base_inputs: Any = None,
    **overrides: Any,
) -> dict[str, Any]:
    """Run ``model`` for every (row, column) pair and collect one output.

    A cell is None when that combination is invalid (e.g. WACC below growth),
    so one bad corner does not break the whole table.
    """
    read = output if callable(output) else (lambda out: out[output])
    grid = []
    for r in row_values:
        line = []
        for c in col_values:
            try:
                line.append(read(model.calculate(base_inputs, **overrides, **{row: r, col: c})))
            except ModelInputError:
                line.append(None)
        grid.append(line)
    return {
        "row_input": row,
        "row_values": list(row_values),
        "col_input": col,
        "col_values": list(col_values),
        "output": output if isinstance(output, str) else getattr(output, "__name__", "custom"),
        "values": grid,
    }


def grid_range(table: dict[str, Any]) -> tuple[float, float] | None:
    """Lowest and highest valid value in a sensitivity table."""
    cells = [v for line in table["values"] for v in line if v is not None]
    return (min(cells), max(cells)) if cells else None
