# core/engine/lib/llm/agents/_51_effect/prompt.py

"""Prompt dispatcher for the _51_effect agent.

Collects prompts from prompts/_NN_*.py into one class with methods:
  build_create(...)  — generate / refine an effect draft.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .prompts._01_create import CoreEngineLibLlmAgentsEffectPromptsCreate


class CoreEngineLibLlmAgentsEffectPrompt:
    """Prompt dispatcher for _51_effect."""

    @staticmethod
    def build_create(
        message: str = "",
        previous_draft: Optional[Dict[str, Any]] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        """Prompt: generate / refine an effect draft."""
        return CoreEngineLibLlmAgentsEffectPromptsCreate.build(
            message=message,
            previous_draft=previous_draft,
            existing_effect_ids=existing_effect_ids,
        )