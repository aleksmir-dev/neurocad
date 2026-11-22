# core/engine/lib/llm/agents/_07_base/prompt.py

"""Prompt dispatcher for the _07_base agent (base template).

Three stage-specific prompts:

    build_brief()     — dialog: collect site name, nav items, style,
                        details (one question at a time).
    build_base()      — all sections at once: pick 2–4, return HTML
                        per section + CSS per section. The `content`
                        section is a placeholder <main data-slot=
                        "content">, not filled.
    build_section()   — fill one section: header / sidebar / footer
                        content (nav links, logo text, sidebar list,
                        footer contacts). `content` is NEVER filled
                        here — it is a slot for child pages.

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py   → CoreEngineLibLlmAgentsBasePromptsBrief
    prompts/_02_base.py    → CoreEngineLibLlmAgentsBasePromptsBase
    prompts/_03_section.py → CoreEngineLibLlmAgentsBasePromptsSection
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsBasePromptsBrief
from .prompts._02_base import CoreEngineLibLlmAgentsBasePromptsBase
from .prompts._03_section import CoreEngineLibLlmAgentsBasePromptsSection


class CoreEngineLibLlmAgentsBasePrompt:
    """Dispatcher for base template prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsBasePromptsBrief.build()

    @classmethod
    def build_base(
        cls,
        color_hint: Optional[str] = None,
    ) -> str:
        """System prompt for the base stage (all sections at once)."""
        return CoreEngineLibLlmAgentsBasePromptsBase.build(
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
        return CoreEngineLibLlmAgentsBasePromptsSection.build(
            target_section=target_section,
            current_html=current_html,
            base_css=base_css,
            color_hint=color_hint,
            effects=effects or [],
            seed=seed,
        )