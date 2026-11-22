# core/engine/lib/llm/agents/_54_policy/schema.py

"""Request / response schemas for the _54_policy agent.

The agent receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a privacy policy.

`text` is returned as-is (markdown string), not wrapped into JSON
fields — legal texts are long (3–6 KB), and a single unescaped
character inside a JSON string corrupts the whole response. Plain
markdown is more robust.

Same schema shape as _55_rules / _56_contacts.
"""

from typing import Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsPolicyRequest(BaseModel):
    """Request to generate a privacy policy for a site."""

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
            "Used to understand what the site does."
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

class CoreEngineLibLlmAgentsPolicyData(BaseModel):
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

class CoreEngineLibLlmAgentsPolicyResponse(BaseModel):
    """Envelope returned by POST /_54_policy/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsPolicyData] = None
    error: Optional[str] = None