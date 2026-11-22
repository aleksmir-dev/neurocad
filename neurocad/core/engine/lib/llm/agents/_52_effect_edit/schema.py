# core/engine/lib/llm/agents/_52_effect_edit/schema.py

"""Pydantic schemas for the _52_effect_edit agent (edit a CSS effect).

Request  — what comes from the client (WS effect_edit / HTTP).
Response — envelope {success, data?, error?}.
Data     — payload: new css, effect_id, optional new_id / new_label.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsEffectEditRequest(BaseModel):
    """Request to edit an existing CSS effect."""

    message: str = Field(
        ...,
        description="What the user wants changed in the effect.",
    )
    effect_id: str = Field(
        ...,
        description='Current effect id (e.g. "fx-shadow-top-n").',
    )
    effect_css: str = Field(
        ...,
        description="Current CSS of the effect (the draft, not the file).",
    )
    effect_label: Optional[str] = Field(
        default=None,
        description="Current human-readable label (optional).",
    )
    existing_effect_ids: List[str] = Field(
        default_factory=list,
        description="All registered effect ids (for rename collision check).",
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsEffectEditData(BaseModel):
    """Response payload."""

    css: Optional[str] = Field(
        default=None,
        description="New full CSS of the effect (None on error).",
    )
    effect_id: Optional[str] = Field(
        default=None,
        description="The effect id that was edited.",
    )
    new_id: Optional[str] = Field(
        default=None,
        description="Proposed new id (only if the edit changes the meaning).",
    )
    new_label: Optional[str] = Field(
        default=None,
        description="Proposed new label (only if the edit changes the meaning).",
    )
    message: Optional[str] = Field(
        default=None,
        description="Human-readable message for the client.",
    )
    events: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Events for WS / client (e.g. [{'type': 'css', ...}]).",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsEffectEditResponse(BaseModel):
    """HTTP / WS response envelope."""

    success: bool = Field(..., description="Whether the request succeeded.")
    data: Optional[CoreEngineLibLlmAgentsEffectEditData] = Field(
        default=None,
        description="Payload (if success=True).",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error text (if success=False).",
    )