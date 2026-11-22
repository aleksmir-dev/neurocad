# core/engine/lib/llm/agents/_53_effect_rename/prompt.py

"""Prompt dispatcher for the _53_effect_rename agent.

Collects prompts from prompts/_NN_*.py into one class with methods:
  build_rename(...)  — propose a new label + SVG icon for an effect.
"""

from __future__ import annotations

from typing import List, Optional

from .prompts._01_rename import CoreEngineLibLlmAgentsEffectRenamePromptsRename


class CoreEngineLibLlmAgentsEffectRenamePrompt:
    """Prompt dispatcher for _53_effect_rename."""

    @staticmethod
    def build_rename(
        message: str = "",
        effect_id: str = "",
        effect_css: str = "",
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        """Prompt: propose a new label + SVG icon for an effect."""
        return CoreEngineLibLlmAgentsEffectRenamePromptsRename.build(
            message=message,
            effect_id=effect_id,
            effect_css=effect_css,
            effect_label=effect_label,
            existing_effect_ids=existing_effect_ids,
        )