"""Model registry: the site lists whatever models are registered here.

To add a model, write a ``FinanceModel`` subclass in ``engine/models/``,
decorate it with ``@register``, and import its module in
``engine/models/__init__.py``. No frontend change is needed.
"""

from __future__ import annotations

from engine.base import FinanceModel

_MODELS: dict[str, type[FinanceModel]] = {}


def register(cls: type[FinanceModel]) -> type[FinanceModel]:
    for attr in ("key", "name", "Inputs"):
        if not hasattr(cls, attr):
            raise TypeError(f"{cls.__name__} is missing required attribute '{attr}'")
    if cls.key in _MODELS and _MODELS[cls.key] is not cls:
        raise ValueError(f"A model with key '{cls.key}' is already registered")
    _MODELS[cls.key] = cls
    return cls


def get_model(key: str) -> type[FinanceModel]:
    _load_builtin_models()
    try:
        return _MODELS[key]
    except KeyError:
        raise KeyError(f"No model registered as '{key}'. Known: {sorted(_MODELS)}") from None


def list_models() -> list[dict[str, str]]:
    _load_builtin_models()
    return [
        {"key": m.key, "name": m.name, "description": m.description}
        for m in sorted(_MODELS.values(), key=lambda m: m.key)
    ]


def _load_builtin_models() -> None:
    import engine.models  # noqa: F401  (importing registers the built-in models)
