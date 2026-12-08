"""The Excel formulas must give the same answers as the Python models.

The `formulas` package recalculates the workbook the way Excel would, so these
tests catch any formula that drifts from the Python implementation.
"""

import io

import formulas
import pytest
from openpyxl import load_workbook

from engine.export.excel import build_workbook, to_bytes
from engine.models.comps import CompsInputs
from engine.models.dcf import DCF, DCFInputs
from engine.models.lbo import LBOInputs
from engine.models.merger import Merger, MergerInputs
from engine.models.precedents import PrecedentsInputs


def recalculate(tmp_path, wb):
    """Save the workbook, recalculate every formula, return a cell reader."""
    path = tmp_path / "model.xlsx"
    wb.save(path)
    solution = formulas.ExcelModel().loads(str(path)).finish().calculate()
    by_cell = {key.upper(): value for key, value in solution.items()}

    def read(sheet, cell):
        key = f"'[MODEL.XLSX]{sheet.upper()}'!{cell.replace('$', '').upper()}"
        return float(by_cell[key].value[0, 0])

    return read


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"terminal_method": "exit_multiple", "mid_year_convention": False},
        {"wacc_override": 0.11, "projection_years": 7},
        {"revenue_growth_by_year": [0.12, 0.10, 0.08, 0.06, 0.04],
         "ebitda_margin_by_year": [0.22, 0.24, 0.26, 0.27, 0.28]},
    ],
)
def test_dcf_formulas_match_python(tmp_path, overrides):
    inputs = DCFInputs(**overrides)
    expected = DCF().run(inputs)
    wb = build_workbook(dcf=inputs)
    cells = wb["DCF"].cells_map
    read = recalculate(tmp_path, wb)
    for name, key in [("wacc", "wacc"), ("tv", "terminal_value"), ("ev", "enterprise_value"),
                      ("per_share", "value_per_share")]:
        assert read("DCF", cells[name]) == pytest.approx(expected[key]), name


@pytest.mark.parametrize("mix", [(1.0, 0.0), (0.0, 1.0), (0.5, 0.3)])
def test_merger_formulas_match_python(tmp_path, mix):
    inputs = MergerInputs(pct_stock=mix[0], pct_debt=mix[1])
    expected = Merger().run(inputs)
    wb = build_workbook(merger=inputs)
    cells = wb["Accretion-Dilution"].cells_map
    read = recalculate(tmp_path, wb)
    for name, key in [("pfni", "pro_forma_net_income"), ("eps1", "pro_forma_eps"),
                      ("acc", "accretion_dilution")]:
        assert read("Accretion-Dilution", cells[name]) == pytest.approx(expected[key]), name


def test_full_workbook_has_every_sheet_and_inputs_are_blue():
    data = to_bytes(build_workbook(dcf=DCFInputs(), merger=MergerInputs(), comps=CompsInputs(),
                                   precedents=PrecedentsInputs(), lbo=LBOInputs()))
    wb = load_workbook(io.BytesIO(data))
    assert wb.sheetnames == ["Cover", "DCF", "Accretion-Dilution", "Comps", "Precedents", "LBO"]
    # First input on the DCF sheet is blue; a formula cell is not.
    assert wb["DCF"]["B5"].font.color.rgb.endswith("0000FF")
    assert str(wb["DCF"]["B26"].value).startswith("=")
