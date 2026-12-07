"""The standard interface every valuation model follows.

A model is a class with:
- ``key``, ``name``, ``description``: how the site lists it;
- ``Inputs``: a dataclass of assumptions, each declared with ``Field`` so the
  site can build its form (label, unit, range) without model-specific code;
- ``run(inputs)``: returns a plain dict of outputs (JSON-serialisable).
"""

from __future__ import annotations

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
) -> Any:
    """Declare one model input with the metadata the site's form needs."""
    return dataclasses.field(
        default=default,
        metadata={"label": label, "unit": unit, "min": min, "max": max, "help": help},
    )


def input_schema(inputs_cls: type) -> list[dict[str, Any]]:
    """Describe a model's inputs as JSON-ready dicts, in declaration order."""
    if not dataclasses.is_dataclass(inputs_cls):
        raise TypeError(f"{inputs_cls!r} must be a dataclass")
    schema = []
    for f in dataclasses.fields(inputs_cls):
        default = None if f.default is dataclasses.MISSING else f.default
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
