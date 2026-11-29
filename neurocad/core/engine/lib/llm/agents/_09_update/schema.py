# core/engine/lib/llm/agents/_09_update/schema.py

"""Pydantic schemas for the _09_update agent (update the whole page).

Stages (the service dispatches on `stage`):

    brief   — collect what to change (palette, fonts, effects,
              content, illustrations).
    detect  — read the current page and pick the layers + sections.
    styles  — rewrite the global page CSS (palette / fonts).
    effects — add visual effects to one section at a time.
    content — rewrite the text of one section at a time.
    svg     — replace placeholder images with inline SVG.
    done    — nothing to generate; assemble the final result.

The service is called one step at a time (one LLM call per step).
State (`UpdateState`) carries the accumulated `current_html` /
`current_css` / `new_html` / `new_css` between calls.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsUpdateRequest(BaseModel):
    """Single request for any stage of the update pipeline.

    One call = one `next` step. State lives on the client (the
    dispatcher passes it in and persists the result back into
    Run.state_json).
    """

    stage: Optional[str] = Field(
        default="next",
        description=(
            '"next" (one step per call) — the service picks the '
            'actual stage (brief / detect / styles / effects / '
            'content / svg / done) based on UpdateState.'
        ),
    )
    prompt: str = Field(
        default="",
        description="User message for the current step.",
    )
    run_id: Optional[int] = Field(
        default=None,
        description="Run id (continuation); None for a new run.",
    )
    history: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Chat history (role/content).",
    )

    # ---- Current page (snapshot at run start) ----
    current_html: Optional[str] = Field(
        default=None,
        description=(
            "The page's original HTML at the moment the update "
            "started. Used by the detect / styles / effects / "
            "content / svg stages as the source of truth. Only "
            "used on the first call of a new run; subsequent "
            "calls read it from UpdateState."
        ),
    )
    current_css: Optional[str] = Field(
        default=None,
        description=(
            "The page's original CSS at the moment the update "
            "started. Only used on the first call of a new run; "
            "subsequent calls read it from UpdateState."
        ),
    )

    # ---- State (preferred) ----
    state: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "UpdateState.to_dict(): current_html + current_css + "
            "new_html + new_css + layers + sections + layer_status "
            "+ brief_ready + detect_done."
        ),
    )

    # ---- Optional section / layer hints ----
    layer: Optional[str] = Field(
        default=None,
        description=(
            "Optional layer override for stage='effects' / "
            "'content' / 'svg'. One of: styles, effects, content, "
            "svg. Usually derived from UpdateState."
        ),
    )
    section: Optional[str] = Field(
        default=None,
        description=(
            "Optional section override for stage='effects' / "
            "'content' / 'svg'. Usually derived from UpdateState."
        ),
    )

    page_id: Optional[int] = Field(
        default=None,
        description="Page id (for logging / future use).",
    )

    seed: Optional[int] = Field(
        default=None,
        description="Random seed for the effects hint sampling.",
    )
    effects_mode: Optional[str] = Field(
        default=None,
        description='"replace" (default) or "append" for the effects CSS block.',
    )
    n_effects: Optional[int] = Field(
        default=None,
        description="How many effect hints to sample for the effects prompt.",
    )

    target_section: Optional[str] = Field(
        default=None,
        description=(
            "Step key passed by disp/pages.py::_run_stateful_agent: "
            "either a layer step ('styles') or '<layer>:<section>' "
            "(e.g. 'effects:hero'). Used together with stage='section'."
        ),
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsUpdateData(BaseModel):
    """Step result (subset is filled depending on stage)."""

    # ---- brief / detect ----
    question: Optional[str] = Field(
        default=None,
        description="brief: next clarifying question.",
    )
    ready: Optional[bool] = Field(
        default=None,
        description="brief: dialog finished.",
    )
    layers: Optional[List[str]] = Field(
        default=None,
        description="detect: chosen layers (subset of VALID_LAYERS).",
    )
    sections: Optional[List[str]] = Field(
        default=None,
        description="detect: chosen sections (in visual order).",
    )

    # ---- per-step ----
    layer_name: Optional[str] = Field(
        default=None,
        description=(
            "current step: one of styles / effects / content / svg. "
            "(Field named `layer_name` to avoid a name clash with "
            "the request's `layer` field.)"
        ),
    )
    section_name: Optional[str] = Field(
        default=None,
        description="current step: section name (None for 'styles').",
    )

    # ---- step payload ----
    html: Optional[str] = Field(
        default=None,
        description=(
            "Step HTML: the updated section (for effects / content / "
            "svg), or None for 'styles'."
        ),
    )
    css: Optional[str] = Field(
        default=None,
        description=(
            "Step CSS: the new CSS for the current layer (for "
            "'styles' — the whole page CSS; for 'effects' — the "
            "section's effects CSS)."
        ),
    )

    # ---- misc ----
    message: Optional[str] = Field(
        default=None,
        description="Human-readable message for the client.",
    )
    done: Optional[bool] = Field(
        default=None,
        description="True when the whole update pipeline is finished.",
    )

    # ---- state after the step ----
    state: Optional[Dict[str, Any]] = Field(
        default=None,
        description="UpdateState.to_dict() after the step.",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsUpdateResponse(BaseModel):
    """Envelope returned by POST /_09_update/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsUpdateData] = None
    error: Optional[str] = None