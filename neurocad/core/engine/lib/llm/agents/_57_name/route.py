# core/engine/lib/llm/agents/_57_name/route.py

"""HTTP routes for the _57_name agent (generate page title + description)."""

import html
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ......auth.dependencies import get_current_user
from neurocad.utils.llm.factory import get_provider
from neurocad.utils.log import Log

from .schema import (
    CoreEngineLibLlmAgentsNameRequest,
    CoreEngineLibLlmAgentsNameResponse,
)
from .service import CoreEngineLibLlmAgentsNameService

router = APIRouter(
    prefix="/_57_name",
    tags=["core/engine/lib/llm/agents/_57_name"],
)

#: Max chars of page text passed to the LLM. The prompt does not need
#: the whole page — the model only needs enough to understand what the
#: page is about. 4000 chars is roughly 1 page of visible text.
MAX_PAGE_TEXT_LEN = 4000


# ============================================
# HELPERS
# ============================================

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)


def _html_to_text(html_str: str) -> str:
    """Convert an HTML string into visible text (rough).

    - Removes <script> / <style> blocks entirely.
    - Strips all tags.
    - Unescapes HTML entities (&amp; → &, &nbsp; → space, …).
    - Collapses whitespace.
    - Truncates to MAX_PAGE_TEXT_LEN chars.
    """
    if not html_str:
        return ""

    s = str(html_str)
    s = _SCRIPT_STYLE_RE.sub(" ", s)
    s = _TAG_RE.sub(" ", s)
    s = html.unescape(s)
    s = _WS_RE.sub(" ", s).strip()
    if len(s) > MAX_PAGE_TEXT_LEN:
        s = s[:MAX_PAGE_TEXT_LEN].rstrip() + "…"
    return s


async def _load_page_text_from_db(page_id: int, log: Log | None = None) -> str:
    """Load Page.content by page_id and convert it to visible text.

    Returns "" if the page is not found / has no content / DB error.
    Never raises — caller falls back to the client-supplied page_text.
    """
    try:
        from sqlalchemy import select
        from neurocad.core.models.base import Page
        from neurocad.utils.sqlite import get_db_sqlite
    except Exception as e:  # pragma: no cover
        if log:
            await log.log_warning(
                target="llm._57_name",
                message=f"page_text: import failed: {e}",
            )
        return ""

    try:
        async for session in get_db_sqlite():
            row = (
                await session.execute(
                    select(Page).where(
                        Page.id == page_id,
                        Page.is_delete == 0,
                    )
                )
            ).scalar_one_or_none()
            if row is None or not row.content:
                return ""
            return _html_to_text(row.content)
    except Exception as e:
        if log:
            await log.log_warning(
                target="llm._57_name",
                message=f"page_text: load failed for page_id={page_id}: {e}",
            )
        return ""

    return ""


# ============================================
# ROUTE
# ============================================

@router.post("/generate", response_model=CoreEngineLibLlmAgentsNameResponse)
async def generate_name(
    data: CoreEngineLibLlmAgentsNameRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
) -> JSONResponse:
    """
    Generate a title and description for a page.

    Client sends:
      {"page_title": "...", "page_desc": "...",
       "page_text": "...", "page_id": 104,
       "site_host": "user1.neurocad.ru"}

    Server responds:
      {"success": true,
       "data": {"title": "...", "description": "...", "error": null}}

    `page_text` fallback (important for the catalog form)
    ----------------------------------------------------
    The catalog form (BaseCardsEdit) does NOT hold the page HTML — it
    only has title / description / logo. So it sends `page_id` instead.
    If `page_text` is empty AND `page_id` is set, this route loads
    `Page.content` from the DB, strips HTML to text, and passes it to
    the service as `page_text`.
    """
    log: Log = getattr(request.app.state, "log", None)

    # ---- Resolve page_text: client-supplied or loaded from Page.content ----
    page_text = (data.page_text or "").strip()
    if not page_text and data.page_id is not None:
        page_text = await _load_page_text_from_db(data.page_id, log=log)
        if log:
            await log.log_info(
                target="llm._57_name",
                message=(
                    f"page_text loaded from DB: page_id={data.page_id}, "
                    f"len={len(page_text)}"
                ),
            )

    try:
        provider = await get_provider()
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._57_name",
                message=f"provider init failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Провайдер LLM недоступен: {e}"},
        )

    try:
        result = await CoreEngineLibLlmAgentsNameService.generate(
            provider=provider,
            page_title=data.page_title,
            page_desc=data.page_desc,
            page_text=page_text,
            site_host=data.site_host,
            emit=None,
            log=log,
        )
    except PermissionError as e:
        return JSONResponse(
            status_code=403,
            content={"success": False, "error": str(e)},
        )
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)},
        )
    except Exception as e:
        if log:
            await log.log_error(
                target="llm._57_name",
                message=f"generation failed: {e}",
            )
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Ошибка генерации: {e}"},
        )

    return JSONResponse({"success": True, "data": result})