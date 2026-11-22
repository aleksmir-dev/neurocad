# core/engine/lib/llm/agents/_02_edit/schema.py

"""Request / response schemas for the _02_edit agent.

The agent edits ONE selected element on the page (source="chat") or
one CSS effect in the palette (source="panel").

Stages (the service dispatches on `stage`):

    brief    — collect enough info about what to change; returns a
               question or ready=true.
    analysis — decide the mode (css / html / svg / text / mixed).
    patch    — produce the actual patch (selector + html + css).

Unlike _04_personal / _05_create, this agent has NO `state` field in
the request — the state lives in Run.state_json and is injected by
the dispatcher (disp/pages.py._run_edit). The request carries only
the current step's inputs.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsEditRequest(BaseModel):
    """Single request for any stage: brief / analysis / patch."""

    stage: Optional[str] = Field(
        default="next",
        description='"next" (one step per call) — the service picks '
                    'brief / analysis / patch based on state.',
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
    source: Optional[str] = Field(
        default="chat",
        description='"chat" (selected element) | "panel" (CSS effect).',
    )

    # ---- source="chat" ----
    selection: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Selection from the editor: {selector, tag, classes, "
            "outer_html, ...}. Required for source='chat'."
        ),
    )
    current_html: Optional[str] = Field(
        default=None,
        description="Current page HTML (full or fragment).",
    )
    current_css: Optional[str] = Field(
        default=None,
        description="Current page CSS (full or fragment).",
    )

    # ---- source="panel" ----
    effect_id: Optional[str] = Field(
        default=None,
        description='CSS effect id (e.g. "fx-shadow-top-n").',
    )
    effect_css: Optional[str] = Field(
        default=None,
        description="Current CSS of the effect (draft).",
    )
    effect_label: Optional[str] = Field(
        default=None,
        description="Current human label of the effect.",
    )
    existing_effect_ids: Optional[List[str]] = Field(
        default=None,
        description="All registered effect ids (for rename collision check).",
    )

    # ---- optional ----
    page_id: Optional[int] = Field(
        default=None,
        description="Page id (for logging / future use).",
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsEditData(BaseModel):
    """Step result (subset is filled depending on stage)."""

    # ---- brief / analysis ----
    question: Optional[str] = Field(
        default=None,
        description="brief: next clarifying question.",
    )
    ready: Optional[bool] = Field(
        default=None,
        description="brief: dialog finished.",
    )
    mode: Optional[str] = Field(
        default=None,
        description="analysis: css / html / svg / text / mixed.",
    )
    reason: Optional[str] = Field(
        default=None,
        description="analysis: short debug reason.",
    )

    # ---- patch (source="chat") ----
    selector: Optional[str] = Field(
        default=None,
        description="patch: the selector (echo of selection).",
    )
    html: Optional[str] = Field(
        default=None,
        description="patch: new outer HTML of the element (or '').",
    )
    css: Optional[str] = Field(
        default=None,
        description="patch: new CSS rules (or '').",
    )

    # ---- patch (source="panel") ----
    effect_id: Optional[str] = Field(
        default=None,
        description="patch (panel): the effect id being edited.",
    )
    new_id: Optional[str] = Field(
        default=None,
        description="patch (panel): proposed new id (if rename).",
    )
    new_label: Optional[str] = Field(
        default=None,
        description="patch (panel): proposed new label (if rename).",
    )

    # ---- common ----
    message: Optional[str] = Field(
        default=None,
        description="Human-readable message for the client.",
    )
    done: Optional[bool] = Field(
        default=None,
        description="True when the whole edit flow is finished.",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsEditResponse(BaseModel):
    """Envelope returned by POST /_02_edit/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsEditData] = None
    error: Optional[str] = None