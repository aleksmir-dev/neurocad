# core/engine/lib/llm/agents/_51_effect/schema.py

"""Pydantic schemas for the _51_effect agent (CSS effect draft).

Request  — what comes from the client (WS create_effect / HTTP).
Response — envelope {success, data?, error?}.
Data     — payload: draft (id / label / css / media) + events.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Draft ────────────────────────────────────────────────────────────

class CoreEngineLibLlmAgentsEffectDraft(BaseModel):
    """CSS effect draft."""

    id: str = Field(
        ...,
        description="Unique effect id (kebab-case, [a-z][a-z0-9-]*).",
    )
    label: str = Field(
        ...,
        description="Human-readable effect name (for the palette).",
    )
    css: str = Field(
        ...,
        description="Effect CSS rules (.fx-<id> class and @keyframes).",
    )
    media: Optional[str] = Field(
        default=None,
        description="Optional @media block (prefers-reduced-motion, etc.).",
    )


# ── Request ──────────────────────────────────────────────────────────

class CoreEngineLibLlmAgentsEffectRequest(BaseModel):
    """Request to generate / refine an effect draft."""

    message: str = Field(
        ...,
        description='What the user wants: "пульсация", "неон", "доработай", etc.',
    )
    previous_draft: Optional[CoreEngineLibLlmAgentsEffectDraft] = Field(
        default=None,
        description="Previous draft — if the user asks to refine.",
    )
    existing_effect_ids: List[str] = Field(
        default_factory=list,
        description="Effect ids already used on the page (no duplicates).",
    )
    effect_label: Optional[str] = Field(
        default=None,
        description="Current label (when renaming / editing an existing effect).",
    )
    effect_css: Optional[str] = Field(
        default=None,
        description="Current CSS (when editing an existing effect, not create).",
    )
    effect_id: Optional[str] = Field(
        default=None,
        description="Current id (when editing an existing effect, not create).",
    )


# ── Data ─────────────────────────────────────────────────────────────

class CoreEngineLibLlmAgentsEffectData(BaseModel):
    """Response payload."""

    draft: Optional[CoreEngineLibLlmAgentsEffectDraft] = Field(
        default=None,
        description="Generated draft (None on error / question).",
    )
    message: Optional[str] = Field(
        default=None,
        description="Explanation for the user (if draft=None).",
    )
    events: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Events for WS / client (e.g. [{'type': 'draft', ...}]).",
    )
    run_id: Optional[int] = Field(
        default=None,
        description="Run.id, if the agent created / used a Run.",
    )


# ── Response ─────────────────────────────────────────────────────────

class CoreEngineLibLlmAgentsEffectResponse(BaseModel):
    """HTTP / WS response envelope."""

    success: bool = Field(..., description="Whether the request succeeded.")
    data: Optional[CoreEngineLibLlmAgentsEffectData] = Field(
        default=None,
        description="Payload (if success=True).",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error text (if success=False).",
    )