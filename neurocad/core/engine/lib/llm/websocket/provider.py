# core/engine/lib/llm/websocket/provider.py

"""ProviderMixin — resolve the LLM provider for a WS run.

One method:

  _get_provider(log=None) -> provider instance

Two modes:

  - LLM_MOCK=1 → mock provider (no network, deterministic-ish;
    used in dev and tests).
  - Otherwise → real provider from utils.llm.factory.get_provider,
    which reads the DB settings (LLM_PROVIDER, DEEPSEEK_API_KEY, ...).

The provider object is expected to expose:

  name     — provider name (e.g. "deepseek"), for logging/dumps
  model    — model name, for logging/dumps
  chat(prompt) / generate_completion(messages, max_tokens=...)
  tokens_used — int, after a call (for charging)
  log      — optional logger (if present, the agent logs through it)

Any provider from utils.llm.factory must satisfy this interface.
"""

from typing import Any, Optional


class ProviderMixin:
    """Resolve the LLM provider for a WS run."""

    async def _get_provider(self, log: Optional[Any] = None) -> Any:
        """Return the provider (mock or real)."""
        try:
            from neurocad.config import settings
        except Exception:
            settings = None

        # ---- Mock provider (dev / tests) ----
        if settings is not None and getattr(settings, "LLM_MOCK", False):
            try:
                from neurocad.core.engine.lib.word.llm.mock import (
                    CoreEngineLibWordLlmMock,
                )
                delay = getattr(settings, "LLM_MOCK_DELAY", 0)
                return CoreEngineLibWordLlmMock(delay=delay)
            except Exception as e:
                if log is not None:
                    try:
                        await log.log_warning(
                            target="llm.ws.provider",
                            message=f"mock provider init failed: {e}",
                        )
                    except Exception:
                        pass

        # ---- Real provider ----
        from neurocad.utils.llm.factory import get_provider
        return await get_provider(log=log)