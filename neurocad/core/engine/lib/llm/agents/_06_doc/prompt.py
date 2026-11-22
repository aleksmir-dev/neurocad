# core/engine/lib/llm/agents/_06_doc/prompt.py

"""Prompt dispatcher for the _06_doc agent (documentation page).

Three stage-specific prompts:

    build_brief()     — dialog: collect doc type, topic, audience,
                        details (one question at a time).
    build_base()      — all sections at once: pick 2–4, return HTML
                        per section + CSS per section.
    build_section()   — fill one section: text, code snippets, SVG
                        icons, effects.

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py   → CoreEngineLibLlmAgentsDocPromptsBrief
    prompts/_02_base.py    → CoreEngineLibLlmAgentsDocPromptsBase
    prompts/_03_section.py → CoreEngineLibLlmAgentsDocPromptsSection

No module-level functions — everything is on the class.
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsDocPromptsBrief
from .prompts._02_base import CoreEngineLibLlmAgentsDocPromptsBase
from .prompts._03_section import CoreEngineLibLlmAgentsDocPromptsSection


class CoreEngineLibLlmAgentsDocPrompt:
    """Dispatcher for documentation page prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsDocPromptsBrief.build()

    @classmethod
    def build_base(
        cls,
        color_hint: Optional[str] = None,
    ) -> str:
        """System prompt for the base stage (all sections at once)."""
        return CoreEngineLibLlmAgentsDocPromptsBase.build(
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
        return CoreEngineLibLlmAgentsDocPromptsSection.build(
            target_section=target_section,
            current_html=current_html,
            base_css=base_css,
            color_hint=color_hint,
            effects=effects or [],
            seed=seed,
        )