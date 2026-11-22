# core/engine/lib/llm/agents/_08_article/prompt.py

"""Prompt dispatcher for the _08_article agent (article / longread).

Three stage-specific prompts:

    build_brief()     — dialog: collect topic, style, length,
                        elements (subheadings / quotes / images /
                        lists), details (one question at a time).
    build_base()      — ONE LLM call: article skeleton (HTML + CSS).
                        There is exactly one section — `article`.
    build_section()   — ONE LLM call: fill the article with real
                        text (longread body).

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py   → CoreEngineLibLlmAgentsArticlePromptsBrief
    prompts/_02_base.py    → CoreEngineLibLlmAgentsArticlePromptsBase
    prompts/_03_section.py → CoreEngineLibLlmAgentsArticlePromptsSection
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsArticlePromptsBrief
from .prompts._02_base import CoreEngineLibLlmAgentsArticlePromptsBase
from .prompts._03_section import CoreEngineLibLlmAgentsArticlePromptsSection


class CoreEngineLibLlmAgentsArticlePrompt:
    """Dispatcher for article prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsArticlePromptsBrief.build()

    @classmethod
    def build_base(
        cls,
        color_hint: Optional[str] = None,
    ) -> str:
        """System prompt for the base stage (article skeleton)."""
        return CoreEngineLibLlmAgentsArticlePromptsBase.build(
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
        """System prompt for the section stage (fill the article)."""
        return CoreEngineLibLlmAgentsArticlePromptsSection.build(
            target_section=target_section,
            current_html=current_html,
            base_css=base_css,
            color_hint=color_hint,
            effects=effects or [],
            seed=seed,
        )