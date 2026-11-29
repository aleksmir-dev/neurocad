# core/engine/lib/llm/agents/_08_article/schema.py

"""Request / response schemas for the _08_article agent (article).

Stages (the service dispatches on `stage`):

    brief   — collect topic, style, length, elements, details; returns
              a question or ready=true + color_hint.
    base    — ONE LLM call that produces the article skeleton:
              exactly one section `article` (HTML + CSS).
    section — ONE LLM call that fills the article with real text.
              (Only one section, so this is a single call, not a loop.)
    done    — nothing to generate; assemble the final HTML + CSS.

`state` carries PageState.to_dict() between calls — the service is
stateless. If both `state` and `run_id` are missing, the service
starts from a fresh PageState.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsArticleRequest(BaseModel):
    """Single request for any stage: brief / base / section / done."""

    prompt: str = Field(
        default="",
        description="User message for the current stage.",
    )
    stage: Optional[str] = Field(
        default="base",
        description='"brief" | "base" | "section" | "done".',
    )
    history: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description=(
            "Previous chat turns ({role, content}) from PageChat. "
            "The whole dialog goes with every request so a terse "
            "reply like «да» still has context."
        ),
    )

    target_section: Optional[str] = Field(
        default=None,
        description=(
            'For stage="section": which section to fill. '
            'Always "article" (there is only one section).'
        ),
    )

    # Stateless state (preferred). If both state and run_id are
    # missing, the service starts from a fresh PageState.
    state: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "PageState.to_dict(): html + css_by_section + color_hint "
            "+ history + sections + section_status + brief_ready + "
            "base_ready."
        ),
    )
    run_id: Optional[int] = Field(
        default=None,
        description="Load state from Run by id when `state` is not provided.",
    )

    # Effects tuning (used by section stage, optional).
    effects_mode: Optional[str] = Field(
        default=None,
        description='"replace" | "append"; defaults to constants.DEFAULT_EFFECTS_MODE.',
    )
    n_effects: Optional[int] = Field(
        default=None,
        description="How many effects to sample; defaults to constants.DEFAULT_N_EFFECTS.",
    )
    seed: Optional[int] = Field(
        default=None,
        description="Deterministic effects sampling when set.",
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsArticleData(BaseModel):
    """Stage payload (subset is filled depending on stage)."""

    html: Optional[str] = Field(
        default=None,
        description=(
            "base: article skeleton HTML (one <article> block). "
            "section: article HTML with real text."
        ),
    )
    css: Optional[str] = Field(
        default=None,
        description="Article CSS.",
    )
    css_by_section: Optional[Dict[str, str]] = Field(
        default=None,
        description="Per-section CSS (only 'article' key).",
    )
    sections: Optional[List[str]] = Field(
        default=None,
        description="Always ['article'] (base stage).",
    )
    section: Optional[str] = Field(
        default=None,
        description="Echo of target_section on section stage.",
    )

    question: Optional[str] = Field(
        default=None,
        description="brief: next question.",
    )
    ready: Optional[bool] = Field(
        default=None,
        description="brief: dialog finished.",
    )
    warning: Optional[str] = Field(
        default=None,
        description="brief: model returned non-JSON.",
    )

    state: Optional[Dict[str, Any]] = Field(
        default=None,
        description="PageState.to_dict() after the op.",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsArticleResponse(BaseModel):
    """Envelope returned by POST /_08_article/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsArticleData] = None
    error: Optional[str] = None