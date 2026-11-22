# core/engine/lib/llm/agents/_05_create/prompt.py

"""Prompt dispatcher for the _05_create agent (landing page).

Three stage-specific prompts:

    build_brief()       — dialog: one question at a time until ready.
    build_base()        — all sections at once: pick 3–7, return
                          HTML per section + CSS per section.
    build_section()     — fill one section: text, images, effects.

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py   → CoreEngineLibLlmAgentsCreatePromptsBrief
    prompts/_02_base.py    → CoreEngineLibLlmAgentsCreatePromptsBase
    prompts/_03_section.py → CoreEngineLibLlmAgentsCreatePromptsSection

No module-level functions — everything is on the class, so the file
cannot collide with any other module in the project.
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsCreatePromptsBrief
from .prompts._02_base import CoreEngineLibLlmAgentsCreatePromptsBase
from .prompts._03_section import CoreEngineLibLlmAgentsCreatePromptsSection


class CoreEngineLibLlmAgentsCreatePrompt:
    """Dispatcher for landing page prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsCreatePromptsBrief.build()

    @classmethod
    def build_base(
        cls,
        color_hint: Optional[str] = None,
    ) -> str:
        """System prompt for the base stage (all sections at once)."""
        return CoreEngineLibLlmAgentsCreatePromptsBase.build(
            color_hint=color_hint,
        )

    @classmethod
    def build_section(
        cls,
        target_section: str,
        current_html: str = "",
        base_css: str = "",
        color_hint: Optional[str] = None,
        effects: Optional[List[str]] = None,
        seed: Optional[int] = None,
    ) -> str:
        """System prompt for the section stage (one section)."""
        return CoreEngineLibLlmAgentsCreatePromptsSection.build(
            target_section=target_section,
            current_html=current_html,
            base_css=base_css,
            color_hint=color_hint,
            effects=effects or [],
            seed=seed,
        )