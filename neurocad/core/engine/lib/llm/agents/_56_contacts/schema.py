# core/engine/lib/llm/agents/_56_contacts/schema.py

"""Request / response schemas for the _56_contacts agent.

The agent receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a contacts page.

`text` is returned as-is (markdown string), not wrapped into JSON
fields — legal texts are long, and a single unescaped character
inside a JSON string corrupts the whole response.

Same schema shape as _54_policy / _55_rules.
"""

from typing import Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsContactsRequest(BaseModel):
    """Request to generate a contacts page for a site."""

    owner_name: str = Field(
        default="",
        description="Site owner's display name (User.name) or empty.",
    )
    home_title: str = Field(
        default="",
        description="Home page title (Page.title) or empty.",
    )
    home_desc: str = Field(
        default="",
        description="Home page description (Page.description) or empty.",
    )
    home_text: str = Field(
        default="",
        description=(
            "Visible text of the home page (HTML stripped, trimmed). "
            "Used to extract real contact details if present."
        ),
    )
    site_host: str = Field(
        default="",
        description=(
            "Public host of the site (e.g. user1.neurocad.ru or "
            "example.com). The model must NOT invent a brand — it uses "
            "only this host."
        ),
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsContactsData(BaseModel):
    """Step result (markdown text)."""

    text: Optional[str] = Field(
        default=None,
        description="Generated markdown text (≤ MAX_TEXT_LEN chars) or None.",
    )
    error: Optional[str] = Field(
        default=None,
        description="Reason for failure (if text is None).",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsContactsResponse(BaseModel):
    """Envelope returned by POST /_56_contacts/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsContactsData] = None
    error: Optional[str] = None