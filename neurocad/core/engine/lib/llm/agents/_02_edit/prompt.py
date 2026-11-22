# core/engine/lib/llm/agents/_02_edit/prompt.py

"""Prompt dispatcher for the _02_edit agent (edit the selected element).

Three stage-specific prompts:

    build_brief()     — dialog: what exactly to change in the selected
                        element / effect.
    build_analysis()  — decide the mode (css / html / svg / text /
                        mixed) from the user's request and the
                        selected element.
    build_patch()     — produce the actual patch (selector + html +
                        css) for the chosen mode, or the new effect
                        CSS for source="panel".

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py    → CoreEngineLibLlmAgentsEditPromptsBrief
    prompts/_02_analysis.py → CoreEngineLibLlmAgentsEditPromptsAnalysis
    prompts/_03_patch.py    → CoreEngineLibLlmAgentsEditPromptsPatch

No module-level functions — everything is on the class, so the file
cannot collide with any other module in the project.
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsEditPromptsBrief
from .prompts._02_analysis import CoreEngineLibLlmAgentsEditPromptsAnalysis
from .prompts._03_patch import CoreEngineLibLlmAgentsEditPromptsPatch


class CoreEngineLibLlmAgentsEditPrompt:
    """Dispatcher for edit-element prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsEditPromptsBrief.build()

    @classmethod
    def build_analysis(
        cls,
        user_prompt: str,
        selector: str,
        tag: str,
        classes: Optional[list] = None,
        outer_html: str = "",
        current_html: str = "",
        current_css: str = "",
        source: str = "chat",
        effect_id: str = "",
        effect_css: str = "",
    ) -> str:
        """System prompt for the analysis stage."""
        return CoreEngineLibLlmAgentsEditPromptsAnalysis.build(
            user_prompt=user_prompt,
            selector=selector,
            tag=tag,
            classes=classes,
            outer_html=outer_html,
            current_html=current_html,
            current_css=current_css,
            source=source,
            effect_id=effect_id,
            effect_css=effect_css,
        )

    @classmethod
    def build_patch(
        cls,
        user_prompt: str,
        mode: str,
        selector: str,
        tag: str,
        classes: Optional[list] = None,
        outer_html: str = "",
        current_html: str = "",
        current_css: str = "",
        source: str = "chat",
        effect_id: str = "",
        effect_css: str = "",
        existing_effect_ids: Optional[list] = None,
    ) -> str:
        """System prompt for the patch stage."""
        return CoreEngineLibLlmAgentsEditPromptsPatch.build(
            user_prompt=user_prompt,
            mode=mode,
            selector=selector,
            tag=tag,
            classes=classes,
            outer_html=outer_html,
            current_html=current_html,
            current_css=current_css,
            source=source,
            effect_id=effect_id,
            effect_css=effect_css,
            existing_effect_ids=existing_effect_ids,
        )