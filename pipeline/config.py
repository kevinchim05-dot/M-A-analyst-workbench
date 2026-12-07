"""Load the YAML files in config/ and settings from the environment."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = REPO_ROOT / "config"


def load_config(name: str) -> dict[str, Any]:
    """Read config/<name>.yaml, e.g. load_config("sectors")."""
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def sector_keys() -> set[str]:
    return {s["key"] for s in load_config("sectors")["sectors"]}


def database_path() -> Path:
    raw = os.environ.get("DATABASE_PATH", "data/generated/workbench.sqlite")
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path
