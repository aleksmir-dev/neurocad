# core/engine/lib/llm/agents/_55_rules/schema.py

"""Request / response schemas for the _55_rules agent.

The agent receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a terms-of-service (rules) document.

`text` is returned as-is (markdown string), not wrapped into JSON
fields — legal texts are long (3–6 KB), and a single unescaped
character inside a JSON string corrupts the whole response.

Same schema shape as _54_policy / _56_contacts.
"""

from typing import Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsRulesRequest(BaseModel):
    """Request to generate a terms-of-service (rules) for a site."""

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

class CoreEngineLibLlmAgentsRulesData(BaseModel):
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

class CoreEngineLibLlmAgentsRulesResponse(BaseModel):
    """Envelope returned by POST /_55_rules/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsRulesData] = None
    error: Optional[str] = None