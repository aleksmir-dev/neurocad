# core/engine/lib/llm/agents/_09_update/prompt.py

"""Prompt dispatcher for the _09_update agent (update the whole page).

Six stage-specific prompts:

    build_brief(...)    — dialog: what to change (palette, fonts,
                          effects, content, illustrations).
    build_detect(...)   — read the current page and pick the layers
                          + sections to work with.
    build_styles(...)   — rewrite the global page CSS (palette /
                          fonts). One step, whole page.
    build_effects(...)  — add visual effects to ONE section.
    build_content(...)  — rewrite the text of ONE section.
    build_svg(...)      — replace placeholder images with inline SVG
                          in ONE section.

Concrete prompt builders live in prompts/_NN_*.py:
    prompts/_01_brief.py   → CoreEngineLibLlmAgentsUpdatePromptsBrief
    prompts/_02_detect.py  → CoreEngineLibLlmAgentsUpdatePromptsDetect
    prompts/_03_styles.py  → CoreEngineLibLlmAgentsUpdatePromptsStyles
    prompts/_04_effects.py → CoreEngineLibLlmAgentsUpdatePromptsEffects
    prompts/_05_content.py → CoreEngineLibLlmAgentsUpdatePromptsContent
    prompts/_06_svg.py     → CoreEngineLibLlmAgentsUpdatePromptsSvg

No module-level functions — everything is on the class.
"""

from typing import List, Optional

from .prompts._01_brief import CoreEngineLibLlmAgentsUpdatePromptsBrief
from .prompts._02_detect import CoreEngineLibLlmAgentsUpdatePromptsDetect
from .prompts._03_styles import CoreEngineLibLlmAgentsUpdatePromptsStyles
from .prompts._04_effects import CoreEngineLibLlmAgentsUpdatePromptsEffects
from .prompts._05_content import CoreEngineLibLlmAgentsUpdatePromptsContent
from .prompts._06_svg import CoreEngineLibLlmAgentsUpdatePromptsSvg


class CoreEngineLibLlmAgentsUpdatePrompt:
    """Dispatcher for the whole-page update prompts."""

    @classmethod
    def build_brief(cls) -> str:
        """System prompt for the brief (dialog) stage."""
        return CoreEngineLibLlmAgentsUpdatePromptsBrief.build()

    @classmethod
    def build_detect(
        cls,
        current_html: str = "",
        current_css: str = "",
    ) -> str:
        """System prompt for the detect stage.

        The model reads the current page and returns the layers
        (subset of VALID_LAYERS) and sections (in visual order) that
        need changes.
        """
        return CoreEngineLibLlmAgentsUpdatePromptsDetect.build(
            current_html=current_html,
            current_css=current_css,
        )

    @classmethod
    def build_styles(
        cls,
        user_prompt: str = "",
        current_css: str = "",
        current_html: str = "",
    ) -> str:
        """System prompt for the styles stage (global CSS)."""
        return CoreEngineLibLlmAgentsUpdatePromptsStyles.build(
            user_prompt=user_prompt,
            current_css=current_css,
            current_html=current_html,
        )

    @classmethod
    def build_effects(
        cls,
        section: str = "",
        section_html: str = "",
        base_css: str = "",
        user_prompt: str = "",
        effects: Optional[List[str]] = None,
        color_hint: Optional[str] = None,
    ) -> str:
        """System prompt for the effects stage (one section)."""
        return CoreEngineLibLlmAgentsUpdatePromptsEffects.build(
            section=section,
            section_html=section_html,
            base_css=base_css,
            user_prompt=user_prompt,
            effects=effects or [],
            color_hint=color_hint,
        )

    @classmethod
    def build_content(
        cls,
        section: str = "",
        section_html: str = "",
        user_prompt: str = "",
    ) -> str:
        """System prompt for the content stage (one section)."""
        return CoreEngineLibLlmAgentsUpdatePromptsContent.build(
            section=section,
            section_html=section_html,
            user_prompt=user_prompt,
        )

    @classmethod
    def build_svg(
        cls,
        section: str = "",
        section_html: str = "",
        user_prompt: str = "",
    ) -> str:
        """System prompt for the svg stage (one section)."""
        return CoreEngineLibLlmAgentsUpdatePromptsSvg.build(
            section=section,
            section_html=section_html,
            user_prompt=user_prompt,
        )