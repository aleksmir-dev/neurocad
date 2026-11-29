# core/engine/lib/llm/agents/_07_base/schema.py

"""Request / response schemas for the _07_base agent (base template).

Stages (the service dispatches on `stage`):

    brief   — collect enough info for the base stage; returns a
              question or ready=true + color_hint.
    base    — ONE LLM call that produces HTML + CSS for all chosen
              sections at once (2–4 sections: header / sidebar /
              content / footer).
    section — ONE LLM call that fills one section (nav, links,
              optional sidebar list). The `content` section is a
              SLOT — it is NOT filled here; it stays as a placeholder
              <main data-slot="content"> for child pages.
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

class CoreEngineLibLlmAgentsBaseRequest(BaseModel):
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
            'One of header / sidebar / footer (content is a slot — '
            'never filled here).'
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

class CoreEngineLibLlmAgentsBaseData(BaseModel):
    """Stage payload (subset is filled depending on stage)."""

    html: Optional[str] = Field(
        default=None,
        description=(
            "base: full page HTML (all chosen sections, content is "
            "a placeholder <main data-slot='content'>). "
            "section: target section HTML."
        ),
    )
    css: Optional[str] = Field(
        default=None,
        description="Joined CSS (base: all sections).",
    )
    css_by_section: Optional[Dict[str, str]] = Field(
        default=None,
        description="Per-section CSS.",
    )
    sections: Optional[List[str]] = Field(
        default=None,
        description="Ordered list of chosen sections (base stage).",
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

class CoreEngineLibLlmAgentsBaseResponse(BaseModel):
    """Envelope returned by POST /_07_base/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsBaseData] = None
    error: Optional[str] = None