import pytest

from engine import football_field, list_models
from engine.models.comps import CompsInputs
from engine.models.dcf import DCF, DCFInputs
from engine.models.lbo import LBOInputs
from engine.models.precedents import PrecedentsInputs
from engine.sensitivity import around, grid_range, two_way


def test_around_centres_values():
    assert around(0.09, 0.01, 5) == pytest.approx([0.07, 0.08, 0.09, 0.10, 0.11])


def test_two_way_table_matches_direct_runs():
    table = two_way(DCF, "wacc_override", [0.08, 0.10], "terminal_growth", [0.02, 0.03],
                    "value_per_share")
    assert table["values"][1][0] == pytest.approx(
        DCF.calculate(wacc_override=0.10, terminal_growth=0.02)["value_per_share"]
    )
    # Higher WACC -> lower value; higher growth -> higher value
    assert table["values"][0][0] > table["values"][1][0]
    assert table["values"][0][1] > table["values"][0][0]


def test_invalid_cells_are_blank_not_errors():
    table = two_way(DCF, "wacc_override", [0.02, 0.10], "terminal_growth", [0.03],
                    "value_per_share")
    assert table["values"][0][0] is None
    assert grid_range(table) == (table["values"][1][0], table["values"][1][0])


def test_football_field_build_sorts_and_pads():
    ff = football_field.build(
        [{"label": "A", "low": 30, "high": 20}, {"label": "B", "low": 25, "high": None}],
        offer_price=40,
    )
    assert ff["bars"] == [{"label": "A", "low": 20.0, "high": 30.0, "method": ""}]
    assert ff["axis"] == {"min": pytest.approx(18.0), "max": pytest.approx(42.0)}


def test_standard_football_field_has_every_method():
    ff = football_field.standard(
        DCFInputs(), CompsInputs(), PrecedentsInputs(), LBOInputs(),
        week52_low=30, week52_high=45, offer_price=48, current_price=38,
    )
    methods = [b["method"] for b in ff["bars"]]
    assert methods == ["market", "comps", "precedents", "dcf", "lbo"]
    for bar in ff["bars"]:
        assert bar["low"] <= bar["high"]
    assert ff["axis"]["min"] < min(b["low"] for b in ff["bars"])


def test_all_built_in_models_are_registered():
    keys = {m["key"] for m in list_models()}
    assert {"dcf", "comps", "precedents", "lbo", "merger"} <= keys
