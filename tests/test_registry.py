from dataclasses import dataclass

import pytest

from engine import Field, FinanceModel, get_model, list_models, register
from engine.registry import _MODELS


@pytest.fixture
def dummy_model():
    @dataclass
    class DummyInputs:
        growth: float = Field(0.05, label="Revenue growth", unit="%", min=0.0, max=0.3)
        years: int = Field(5, label="Projection years", min=3, max=10)

    @register
    class Dummy(FinanceModel):
        key = "dummy"
        name = "Dummy model"
        description = "Used only in tests"
        Inputs = DummyInputs

        def run(self, inputs):
            return {"value": 100 * (1 + inputs.growth) ** inputs.years}

    yield Dummy
    _MODELS.pop("dummy", None)


def test_registered_model_is_listed_and_runs(dummy_model):
    assert get_model("dummy") is dummy_model
    assert {"key": "dummy", "name": "Dummy model", "description": "Used only in tests"} in list_models()
    out = dummy_model().run(dummy_model.Inputs(growth=0.10, years=2))
    assert out["value"] == pytest.approx(121.0)


def test_schema_describes_inputs_for_the_site_form(dummy_model):
    schema = dummy_model.schema()
    assert [f["name"] for f in schema] == ["growth", "years"]
    assert schema[0] == {
        "name": "growth",
        "type": "float",
        "default": 0.05,
        "label": "Revenue growth",
        "unit": "%",
        "min": 0.0,
        "max": 0.3,
        "help": "",
    }


def test_unknown_model_raises_with_known_keys():
    with pytest.raises(KeyError, match="No model registered as 'nope'"):
        get_model("nope")


def test_register_rejects_model_without_inputs():
    with pytest.raises(TypeError, match="Inputs"):

        @register
        class Broken(FinanceModel):
            key = "broken"
            name = "Broken"

            def run(self, inputs):
                return {}


def test_register_rejects_duplicate_key(dummy_model):
    with pytest.raises(ValueError, match="already registered"):

        @register
        class Other(FinanceModel):
            key = "dummy"
            name = "Other"
            Inputs = dummy_model.Inputs

            def run(self, inputs):
                return {}
