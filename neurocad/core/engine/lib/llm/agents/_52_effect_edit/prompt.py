# core/engine/lib/llm/agents/_52_effect_edit/prompt.py

"""Prompt dispatcher for the _52_effect_edit agent.

Collects prompts from prompts/_NN_*.py into one class with methods:
  build_edit(...)  — edit an existing CSS effect.
"""

from __future__ import annotations

from typing import List, Optional

from .prompts._01_edit import CoreEngineLibLlmAgentsEffectEditPromptsEdit


class CoreEngineLibLlmAgentsEffectEditPrompt:
    """Prompt dispatcher for _52_effect_edit."""

    @staticmethod
    def build_edit(
        message: str = "",
        effect_id: str = "",
        effect_css: str = "",
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        """Prompt: edit an existing CSS effect."""
        return CoreEngineLibLlmAgentsEffectEditPromptsEdit.build(
            message=message,
            effect_id=effect_id,
            effect_css=effect_css,
            effect_label=effect_label,
            existing_effect_ids=existing_effect_ids,
        )