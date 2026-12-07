"""AI provider interface. Adapters (Claude, Gemini) and the router arrive in Phase 2."""

from pipeline.llm.base import LLMProvider, LLMResult

__all__ = ["LLMProvider", "LLMResult"]
