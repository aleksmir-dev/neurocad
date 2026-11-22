# core/engine/lib/llm/agents/_57_name/schema.py

"""Request / response schemas for the _57_name agent.

The LLM generates a short title and a short description for a page,
based on the current title / description and the visible page text.
JSON output: {"title": "...", "description": "..."}.

`page_text` fallback
--------------------
The catalog form (BaseCardsEdit) does NOT hold the page HTML — it
only has title / description / logo. To let the model see the actual
page content, the client sends `page_id` instead. If `page_text` is
empty AND `page_id` is set, the route loads `Page.content` from the
DB, strips HTML to text, and passes it as `page_text`. That is the
only way the catalog form can give the model the real page content.
"""

from typing import Optional

from pydantic import BaseModel, Field


# ============================================
# REQUEST
# ============================================

class CoreEngineLibLlmAgentsNameRequest(BaseModel):
    """Single request: generate title + description for a page."""

    page_title: str = Field(
        default="",
        description="Current page title (Page.title) — used as a starting point.",
    )
    page_desc: str = Field(
        default="",
        description="Current page description (Page.description) — optional.",
    )
    page_text: str = Field(
        default="",
        description=(
            "Visible text of the page (HTML stripped, trimmed). "
            "Used to understand what the page is about. May be empty — "
            "then the model works from page_title / page_desc only. "
            "If empty AND page_id is set, the route loads Page.content "
            "from the DB, strips HTML, and uses it as page_text."
        ),
    )
    page_id: Optional[int] = Field(
        default=None,
        description=(
            "Page id (Page.id). If page_text is empty and page_id is set, "
            "the route loads Page.content from the DB, strips HTML to text, "
            "and passes it as page_text. This is the only way the catalog "
            "form (which does NOT hold the page HTML) can give the model "
            "the actual page content."
        ),
    )
    site_host: str = Field(
        default="",
        description=(
            "Public host of the site (e.g. user1.neurocad.ru or "
            "example.com). The model must NOT invent a brand — it uses "
            "only this host, and only if it fits the title naturally."
        ),
    )


# ============================================
# DATA
# ============================================

class CoreEngineLibLlmAgentsNameData(BaseModel):
    """Step result (title + description)."""

    title: Optional[str] = Field(
        default=None,
        description="Generated title (≤ MAX_TITLE_LEN chars) or None.",
    )
    description: Optional[str] = Field(
        default=None,
        description="Generated description (≤ MAX_DESC_LEN chars) or None.",
    )
    error: Optional[str] = Field(
        default=None,
        description="Reason for failure (if title / description are None).",
    )


# ============================================
# RESPONSE
# ============================================

class CoreEngineLibLlmAgentsNameResponse(BaseModel):
    """Envelope returned by POST /_57_name/generate."""

    success: bool
    data: Optional[CoreEngineLibLlmAgentsNameData] = None
    error: Optional[str] = None