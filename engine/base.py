"""The standard interface every valuation model follows.

A model is a class with:
- ``key``, ``name``, ``description``: how the site lists it;
- ``Inputs``: a dataclass of assumptions, each declared with ``Field`` so the
  site can build its form (label, unit, range) without model-specific code;
- ``run(inputs)``: returns a plain dict of outputs (JSON-serialisable).
"""

from __future__ import annotations

import copy
import dataclasses
from abc import ABC, abstractmethod
from typing import Any, ClassVar


def Field(
    default: Any,
    *,
    label: str,
    unit: str = "",
    min: float | None = None,
    max: float | None = None,
    help: str = "",
    choices: list[str] | None = None,
    item_fields: list[str] | None = None,
) -> Any:
    """Declare one model input with the metadata the site's form needs.

    ``choices`` lists allowed values for a text input (shown as a dropdown).
    ``item_fields`` names the keys of each row when the input is a list of
    records, such as a peer set (shown as an editable table).
    """
    metadata: dict[str, Any] = {"label": label, "unit": unit, "min": min, "max": max, "help": help}
    if choices is not None:
        metadata["choices"] = list(choices)
    if item_fields is not None:
        metadata["item_fields"] = list(item_fields)
    if isinstance(default, (list, dict)):
        # Mutable defaults need a factory, or every instance would share one list.
        return dataclasses.field(
            default_factory=lambda: copy.deepcopy(default), metadata=metadata
        )
    return dataclasses.field(default=default, metadata=metadata)


def input_schema(inputs_cls: type) -> list[dict[str, Any]]:
    """Describe a model's inputs as JSON-ready dicts, in declaration order."""
    if not dataclasses.is_dataclass(inputs_cls):
        raise TypeError(f"{inputs_cls!r} must be a dataclass")
    schema = []
    for f in dataclasses.fields(inputs_cls):
        if f.default is not dataclasses.MISSING:
            default = f.default
        elif f.default_factory is not dataclasses.MISSING:
            default = f.default_factory()
        else:
            default = None
        schema.append(
            {
                "name": f.name,
                "type": f.type if isinstance(f.type, str) else f.type.__name__,
                "default": default,
                **f.metadata,
            }
        )
    return schema


class FinanceModel(ABC):
    key: ClassVar[str]
    name: ClassVar[str]
    description: ClassVar[str] = ""
    Inputs: ClassVar[type]

    @abstractmethod
    def run(self, inputs: Any) -> dict[str, Any]:
        """Compute the model's outputs from a filled-in ``Inputs`` instance."""

    @classmethod
    def schema(cls) -> list[dict[str, Any]]:
        return input_schema(cls.Inputs)

    @classmethod
    def calculate(cls, inputs: Any = None, **overrides: Any) -> dict[str, Any]:
        """Run the model from defaults, an ``Inputs`` instance, and/or overrides.

        ``calculate(wacc=0.09)`` is how the site (via Pyodide) and the
        sensitivity tables call a model with plain JSON values.
        """
        base = inputs if inputs is not None else cls.Inputs()
        return cls().run(dataclasses.replace(base, **overrides))


class ModelInputError(ValueError):
    """Raised when assumptions make a model meaningless (e.g. WACC <= growth)."""
