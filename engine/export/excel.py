"""Excel export. The DCF and merger sheets use live formulas, so a reviewer
can audit every number and change any input. Banking colour convention:
blue = hard-coded input, black = formula.

openpyxl is pure Python, so this also runs in the browser through Pyodide.
"""

from __future__ import annotations

import dataclasses
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from engine.models.comps import CompsInputs, TradingComps
from engine.models.dcf import DCFInputs
from engine.models.lbo import LBO, LBOInputs
from engine.models.merger import MergerInputs
from engine.models.precedents import PrecedentsInputs, PrecedentTransactions

INPUT_FONT = Font(color="0000FF")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
PCT = "0.0%"
NUM = "#,##0.0;(#,##0.0)"
PRICE = "$#,##0.00"
MULT = '0.0"x"'


class _Sheet:
    """Writes label/value rows down column A/B and remembers each cell by name."""

    def __init__(self, ws: Worksheet, start_row: int = 3):
        self.ws = ws
        self.row = start_row
        self.cells: dict[str, str] = {}
        ws.column_dimensions["A"].width = 38
        ws.column_dimensions["B"].width = 14

    def section(self, title: str) -> None:
        self.row += 1
        self.ws.cell(self.row, 1, title).font = BOLD
        self.row += 1

    def put(self, name: str, label: str, value: Any, fmt: str = NUM, *, is_input: bool = False):
        self.ws.cell(self.row, 1, label)
        cell = self.ws.cell(self.row, 2, value)
        cell.number_format = fmt
        if is_input:
            cell.font = INPUT_FONT
        self.cells[name] = f"$B${self.row}"
        self.row += 1
        return self.cells[name]

    def ref(self, name: str) -> str:
        return self.cells[name]


def _title(ws: Worksheet, text: str) -> None:
    ws.cell(1, 1, text).font = TITLE


def write_dcf(wb: Workbook, i: DCFInputs) -> Worksheet:
    ws = wb.create_sheet("DCF")
    _title(ws, "Discounted cash flow")
    s = _Sheet(ws)
    s.section("Inputs")
    s.put("rev0", "LTM revenue ($m)", i.base_revenue, is_input=True)
    s.put("g", "Annual revenue growth (all years)", i.revenue_growth, PCT, is_input=True)
    s.put("margin", "EBITDA margin (all years)", i.ebitda_margin, PCT, is_input=True)
    s.put("da", "D&A (% of revenue)", i.da_pct_revenue, PCT, is_input=True)
    s.put("capex", "Capex (% of revenue)", i.capex_pct_revenue, PCT, is_input=True)
    s.put("nwc", "Net working capital (% of revenue)", i.nwc_pct_revenue, PCT, is_input=True)
    s.put("tax", "Tax rate", i.tax_rate, PCT, is_input=True)
    s.put("rf", "Risk-free rate", i.risk_free_rate, PCT, is_input=True)
    s.put("beta", "Levered beta", i.beta, "0.00", is_input=True)
    s.put("erp", "Equity risk premium", i.equity_risk_premium, PCT, is_input=True)
    s.put("kd", "Pre-tax cost of debt", i.pre_tax_cost_of_debt, PCT, is_input=True)
    s.put("dc", "Target debt / capital", i.debt_to_capital, PCT, is_input=True)
    s.put("override", "WACC override (blank = use CAPM)", i.wacc_override, PCT, is_input=True)
    s.put("tg", "Terminal growth", i.terminal_growth, PCT, is_input=True)
    s.put("exit", "Exit EV / EBITDA", i.exit_ev_ebitda, MULT, is_input=True)
    s.put("method", 'Terminal method ("gordon" or "exit_multiple")', i.terminal_method, "@",
          is_input=True)
    s.put("mid", "Mid-year discounting (1 = yes)", 1 if i.mid_year_convention else 0, "0",
          is_input=True)
    s.put("netdebt", "Net debt ($m)", i.net_debt, is_input=True)
    s.put("shares", "Diluted shares (m)", i.shares_outstanding, is_input=True)

    s.section("Discount rate")
    ke = s.put("ke", "Cost of equity (CAPM)", f"={s.ref('rf')}+{s.ref('beta')}*{s.ref('erp')}",
               PCT)
    s.put(
        "wacc", "WACC",
        f"=IF(ISBLANK({s.ref('override')}),(1-{s.ref('dc')})*{ke}"
        f"+{s.ref('dc')}*{s.ref('kd')}*(1-{s.ref('tax')}),{s.ref('override')})",
        PCT,
    )

    # Projection table: column C is the LTM base year, D onwards are forecast years.
    s.row += 1
    top = s.row
    lines = ["Year", "Revenue growth", "EBITDA margin", "Revenue", "EBITDA", "D&A", "EBIT",
             "NOPAT", "Capex",
             "Increase in NWC", "Unlevered free cash flow", "Discount period",
             "Discount factor", "PV of free cash flow"]
    r = {name: top + k for k, name in enumerate(lines)}
    for name, row in r.items():
        ws.cell(row, 1, name).font = BOLD if name in ("Year", "Unlevered free cash flow") else Font()
    n = i.projection_years
    ws.cell(r["Year"], 3, "LTM").fill = HEADER_FILL
    ws.cell(r["Revenue"], 3, f"={s.ref('rev0')}").number_format = NUM
    for t in range(1, n + 1):
        col = get_column_letter(3 + t)
        prev = get_column_letter(2 + t)
        ws.column_dimensions[col].width = 12
        ws.cell(r["Year"], 3 + t, t).fill = HEADER_FILL
        # Each year's growth and margin follow the single input above unless the
        # model was given custom year-by-year values, which are written as inputs.
        for line, custom, single in (
            ("Revenue growth", i.revenue_growth_by_year, "g"),
            ("EBITDA margin", i.ebitda_margin_by_year, "margin"),
        ):
            cell = ws.cell(r[line], 3 + t, custom[t - 1] if custom else f"={s.ref(single)}")
            cell.number_format = PCT
            if custom:
                cell.font = INPUT_FONT
        formulas = {
            "Revenue": f"={prev}{r['Revenue']}*(1+{col}{r['Revenue growth']})",
            "EBITDA": f"={col}{r['Revenue']}*{col}{r['EBITDA margin']}",
            "D&A": f"={col}{r['Revenue']}*{s.ref('da')}",
            "EBIT": f"={col}{r['EBITDA']}-{col}{r['D&A']}",
            "NOPAT": f"={col}{r['EBIT']}*(1-{s.ref('tax')})",
            "Capex": f"={col}{r['Revenue']}*{s.ref('capex')}",
            "Increase in NWC": f"=({col}{r['Revenue']}-{prev}{r['Revenue']})*{s.ref('nwc')}",
            "Unlevered free cash flow": (
                f"={col}{r['NOPAT']}+{col}{r['D&A']}-{col}{r['Capex']}"
                f"-{col}{r['Increase in NWC']}"
            ),
            "Discount period": f"=IF({s.ref('mid')}=1,{col}{r['Year']}-0.5,{col}{r['Year']})",
            "Discount factor": f"=1/(1+{s.ref('wacc')})^{col}{r['Discount period']}",
            "PV of free cash flow": (
                f"={col}{r['Unlevered free cash flow']}*{col}{r['Discount factor']}"
            ),
        }
        for name, formula in formulas.items():
            cell = ws.cell(r[name], 3 + t, formula)
            cell.number_format = "0.0000" if name == "Discount factor" else NUM
    s.row = top + len(lines) + 1

    last = get_column_letter(3 + n)
    first = get_column_letter(4)
    s.section("Valuation")
    s.put("sum_pv", "Sum of PV of free cash flows",
          f"=SUM({first}{r['PV of free cash flow']}:{last}{r['PV of free cash flow']})")
    s.put(
        "tv", "Terminal value",
        f'=IF({s.ref("method")}="gordon",'
        f"{last}{r['Unlevered free cash flow']}*(1+{s.ref('tg')})/({s.ref('wacc')}-{s.ref('tg')}),"
        f"{last}{r['EBITDA']}*{s.ref('exit')})",
    )
    s.put("pv_tv", "PV of terminal value", f"={s.ref('tv')}/(1+{s.ref('wacc')})^{n}")
    s.put("ev", "Enterprise value", f"={s.ref('sum_pv')}+{s.ref('pv_tv')}")
    s.put("equity", "Equity value", f"={s.ref('ev')}-{s.ref('netdebt')}")
    s.put("per_share", "Value per share", f"={s.ref('equity')}/{s.ref('shares')}", PRICE)
    s.put("tv_pct", "Terminal value as % of EV", f"={s.ref('pv_tv')}/{s.ref('ev')}", PCT)
    ws.cells_map = s.cells  # type: ignore[attr-defined]  (used by tests)
    return ws


def write_merger(wb: Workbook, i: MergerInputs) -> Worksheet:
    ws = wb.create_sheet("Accretion-Dilution")
    _title(ws, "Accretion / dilution")
    s = _Sheet(ws)
    s.section("Inputs")
    s.put("ap", "Acquirer share price ($)", i.acquirer_share_price, PRICE, is_input=True)
    s.put("as", "Acquirer diluted shares (m)", i.acquirer_shares, is_input=True)
    s.put("ani", "Acquirer net income ($m)", i.acquirer_net_income, is_input=True)
    s.put("tp", "Target share price ($)", i.target_share_price, PRICE, is_input=True)
    s.put("ts", "Target diluted shares (m)", i.target_shares, is_input=True)
    s.put("tni", "Target net income ($m)", i.target_net_income, is_input=True)
    s.put("prem", "Offer premium", i.offer_premium, PCT, is_input=True)
    s.put("pstock", "Paid in acquirer stock", i.pct_stock, PCT, is_input=True)
    s.put("pdebt", "Paid with new debt", i.pct_debt, PCT, is_input=True)
    s.put("kd", "Interest rate on new debt", i.cost_of_debt, PCT, is_input=True)
    s.put("ic", "Interest earned on cash", i.interest_on_cash, PCT, is_input=True)
    s.put("tax", "Tax rate", i.tax_rate, PCT, is_input=True)
    s.put("syn", "Run-rate pre-tax synergies ($m)", i.pre_tax_synergies, is_input=True)
    s.put("real", "Synergies achieved in year 1", i.synergy_realisation, PCT, is_input=True)
    s.put("fees", "Transaction fees ($m)", i.transaction_fees, is_input=True)
    s.put("amort", "New intangibles amortisation ($m)", i.new_intangible_amortisation,
          is_input=True)

    c = s.ref
    s.section("Purchase price and funding")
    s.put("pcash", "Paid from cash on hand", f"=1-{c('pstock')}-{c('pdebt')}", PCT)
    s.put("offer", "Offer price per share", f"={c('tp')}*(1+{c('prem')})", PRICE)
    s.put("equity", "Purchase equity value ($m)", f"={c('offer')}*{c('ts')}")
    s.put("stock", "Stock consideration ($m)", f"={c('equity')}*{c('pstock')}")
    s.put("debt", "New debt raised ($m)", f"={c('equity')}*{c('pdebt')}")
    s.put("cash", "Cash used incl. fees ($m)", f"={c('equity')}*{c('pcash')}+{c('fees')}")
    s.put("newsh", "New shares issued (m)", f"={c('stock')}/{c('ap')}")

    s.section("Pro forma net income ($m)")
    s.put("b_syn", "After-tax synergies", f"={c('syn')}*{c('real')}*(1-{c('tax')})")
    s.put("b_int", "After-tax interest on new debt", f"=-{c('debt')}*{c('kd')}*(1-{c('tax')})")
    s.put("b_cash", "After-tax interest lost on cash", f"=-{c('cash')}*{c('ic')}*(1-{c('tax')})")
    s.put("b_amort", "After-tax intangibles amortisation", f"=-{c('amort')}*(1-{c('tax')})")
    s.put("pfni", "Pro forma net income",
          f"={c('ani')}+{c('tni')}+{c('b_syn')}+{c('b_int')}+{c('b_cash')}+{c('b_amort')}")

    s.section("Earnings per share")
    s.put("pfsh", "Pro forma shares (m)", f"={c('as')}+{c('newsh')}")
    s.put("eps0", "Standalone EPS", f"={c('ani')}/{c('as')}", PRICE)
    s.put("eps1", "Pro forma EPS", f"={c('pfni')}/{c('pfsh')}", PRICE)
    s.put("acc", "Accretion / (dilution)", f"={c('eps1')}/{c('eps0')}-1", PCT)
    ws.cells_map = s.cells  # type: ignore[attr-defined]
    return ws


def _write_table(ws: Worksheet, top: int, headers: list[str], rows: list[list[Any]]) -> int:
    for k, h in enumerate(headers, start=1):
        cell = ws.cell(top, k, h)
        cell.font = BOLD
        cell.fill = HEADER_FILL
        ws.column_dimensions[get_column_letter(k)].width = max(14, len(h) + 2)
    for r, values in enumerate(rows, start=top + 1):
        for k, v in enumerate(values, start=1):
            cell = ws.cell(r, k, v)
            if isinstance(v, float):
                cell.number_format = NUM
    return top + len(rows) + 2


def write_multiples(wb: Workbook, title: str, out: dict, names_key: str) -> Worksheet:
    ws = wb.create_sheet(title)
    _title(ws, title + " (values from the Python model)")
    metrics = [k for k in ("ev_revenue", "ev_ebitda", "pe") if k in out["multiples"]]
    labels = {"ev_revenue": "EV / Revenue", "ev_ebitda": "EV / EBITDA", "pe": "P / E"}
    rows = [[r["name"], *[r[m] for m in metrics]] for r in out[names_key]]
    nxt = _write_table(ws, 3, ["Name", *[labels[m] for m in metrics]], rows)
    stats_rows = []
    for point in ("low", "median", "high"):
        stats_rows.append([f"{point.title()} multiple",
                           *[(out["multiples"][m] or {}).get(point) for m in metrics]])
        stats_rows.append([f"{point.title()} implied $/share",
                           *[(out["implied_value_per_share"][m] or {}).get(point)
                             for m in metrics]])
    _write_table(ws, nxt, ["Statistic", *[labels[m] for m in metrics]], stats_rows)
    return ws


def write_lbo(wb: Workbook, i: LBOInputs) -> Worksheet:
    out = LBO().run(i)
    ws = wb.create_sheet("LBO")
    _title(ws, "Leveraged buyout (values from the Python model)")
    s = _Sheet(ws)
    s.section("Inputs")
    for f in dataclasses.fields(i):
        value = getattr(i, f.name)
        s.put(f.name, f.metadata.get("label", f.name), value,
              PCT if f.metadata.get("unit", "").startswith("%") else NUM, is_input=True)
    s.section("Returns")
    s.put("irr", "Sponsor IRR", out["irr"], PCT)
    s.put("moic", "MOIC", out["moic"], MULT)
    s.put("max", "Max entry multiple at target IRR", out["max_entry_multiple_at_target_irr"],
          MULT)
    headers = ["Year", "EBITDA", "Interest", "Tax", "Capex", "Increase in NWC", "Free cash flow",
               "Senior debt", "Sub debt", "Cash", "Net debt / EBITDA"]
    keys = ["year", "ebitda", "interest", "tax", "capex", "delta_nwc", "fcf", "senior_debt",
            "sub_debt", "cash", "leverage"]
    _write_table(ws, s.row + 1, headers, [[y[k] for k in keys] for y in out["years"]])
    return ws


def build_workbook(
    *,
    dcf: DCFInputs | None = None,
    merger: MergerInputs | None = None,
    comps: CompsInputs | None = None,
    precedents: PrecedentsInputs | None = None,
    lbo: LBOInputs | None = None,
    title: str = "M&A Analyst Workbench",
) -> Workbook:
    wb = Workbook()
    cover = wb.active
    cover.title = "Cover"
    _title(cover, title)
    cover.column_dimensions["A"].width = 70
    notes = [
        "Blue cells are inputs; black cells are formulas. Change any blue cell to recalculate.",
        "DCF and Accretion-Dilution sheets are fully formula-driven.",
        "Comps, Precedents and LBO sheets hold values computed by the Python engine.",
        "Educational project. Not investment advice.",
    ]
    for k, note in enumerate(notes, start=3):
        cover.cell(k, 1, note)
    cover.cell(3, 1).font = INPUT_FONT
    if dcf is not None:
        write_dcf(wb, dcf)
    if merger is not None:
        write_merger(wb, merger)
    if comps is not None:
        write_multiples(wb, "Comps", TradingComps().run(comps), "peers")
    if precedents is not None:
        write_multiples(wb, "Precedents", PrecedentTransactions().run(precedents),
                        "transactions")
    if lbo is not None:
        write_lbo(wb, lbo)
    return wb


def to_bytes(wb: Workbook) -> bytes:
    """Serialise for a download button (browser) or an upload (pipeline)."""
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
