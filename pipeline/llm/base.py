"""The one interface every AI provider adapter implements.

The router (Phase 2) reads config/providers.yaml to pick a provider per task,
so swapping Gemini for another provider is a config change, not a code change.
AI never computes valuation numbers: it only reads, extracts and writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class LLMResult:
    text: str
    data: dict[str, Any] | None  # parsed JSON when a schema was requested
    provider: str
    model: str


class LLMProvider(Protocol):
    name: str

    def complete(
        self,
        *,
        model: str,
        prompt: str,
        schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        """Run one prompt. With ``schema``, return JSON matching it in ``data``."""
        ...
