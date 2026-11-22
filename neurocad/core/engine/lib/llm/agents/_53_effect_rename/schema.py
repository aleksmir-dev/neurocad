# core/engine/lib/llm/agents/_53_effect_rename/schema.py

"""Pydantic schemas for the _53_effect_rename agent (rename a CSS effect).

Request  — what comes from the client (WS effect_rename / HTTP).
Response — envelope {success, data?, error?}.
Data     — payload: same css / effect_id (unchanged),
           new_label (required), new_media (optional).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsEffectRenameRequest(BaseModel):
    """Request to rename an existing CSS effect (label + icon only)."""

    message: str = Field(
        default="",
        description="User message (system-generated, kept for logging).",
    )
    effect_id: str = Field(
        ...,
        description='Current effect id (returned unchanged).',
    )
    effect_css: str = Field(
        ...,
        description="Current CSS of the effect (returned unchanged).",
    )
    effect_label: Optional[str] = Field(
        default=None,
        description="Current human-readable label (optional, for context).",
    )
    existing_effect_ids: List[str] = Field(
        default_factory=list,
        description=(
            "Unused here — the id is not changed, so nothing can "
            "collide. Kept for API symmetry with the other agents."
        ),
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsEffectRenameData(BaseModel):
    """Response payload."""

    css: Optional[str] = Field(
        default=None,
        description="The same CSS we received (None on error).",
    )
    effect_id: Optional[str] = Field(
        default=None,
        description="The same effect id we received.",
    )
    new_label: Optional[str] = Field(
        default=None,
        description="Proposed new label (required; non-empty).",
    )
    new_media: Optional[str] = Field(
        default=None,
        description=(
            "Proposed new SVG miniature (optional). Empty string if "
            "the model did not produce a valid SVG — the client then "
            "reuses the OLD miniature."
        ),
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

class CoreEngineLibLlmAgentsEffectRenameResponse(BaseModel):
    """HTTP / WS response envelope."""

    success: bool = Field(..., description="Whether the request succeeded.")
    data: Optional[CoreEngineLibLlmAgentsEffectRenameData] = Field(
        default=None,
        description="Payload (if success=True).",
    )
    error: Optional[str] = Field(
        default=None,
        description="Error text (if success=False).",
    )