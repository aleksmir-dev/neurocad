# core/engine/lib/llm/websocket/history.py

"""HistoryMixin — history and page-context helpers for the WS endpoint.

Three responsibilities:

  1. _load_history(page_id)
     Load the last HISTORY_LIMIT messages from `page_chat` and
     return them as {"role", "content", "is_quest"} dicts, oldest
     first. Empty list on any failure.

  2. _load_current_page_html(page_id)
     Load `Page.content` for the current page (or None if missing).
     Used by:
       - the router — to know whether the page already has content;
       - the edit agent — to see the current markup.

  3. _load_current_page_css(page_id)
     Load `Page.css` for the current page (or None if missing).
     Used by:
       - the update agent (_09_update) — to see the current CSS
         before rewriting it;
       - the edit agent — to include current CSS in the prompt.

All three are read-only and never raise.
"""

import logging

logger = logging.getLogger(__name__)

from typing import Dict, List, Optional


class HistoryMixin:
    """History and page-context helpers for the WebSocket endpoint."""

    # ============================================
    # CHAT HISTORY
    # ============================================

    async def _load_history(self, page_id: int) -> List[Dict[str, object]]:
        """Load the last HISTORY_LIMIT messages from page_chat.

        Returns a list of {"role", "content", "is_quest"} dicts,
        oldest first. Empty list on any failure.

        `is_quest` is passed through from the DB. It is 1 on
        clarifying questions from the router, 0 on everything else.
        The router uses it to decide whether the incoming user
        message is a reply to a pending question or a new request.
        """
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        try:
            rows = await CoreEngineLibWordLlmService.load_chat_history(page_id)
        except Exception as e:
            logger.error(f"[ws-history] load failed for page {page_id}: {e}", flush=True)
            return []

        limit = self.HISTORY_LIMIT
        tail = rows[-limit:] if len(rows) > limit else rows

        return [
            {
                "role": m["role"],
                "content": m["content"],
                "is_quest": int(m.get("is_quest") or 0),
                "hypothesis": m.get("hypothesis"),
                "run_id": m.get("run_id"),
            }
            for m in tail
            if m.get("role") in ("user", "assistant") and m.get("content")
        ]

    # ============================================
    # CURRENT PAGE HTML
    # ============================================

    async def _load_current_page_html(self, page_id: int) -> Optional[str]:
        """Load the current page HTML from the Page table.

        Returns the HTML string, or None if the page is missing,
        deleted, or the read fails. Never raises.
        """
        try:
            from neurocad.core.models.base import Page
            from neurocad.utils.sqlite import get_db_sqlite
            from sqlalchemy import select

            async for session in get_db_sqlite():
                stmt = select(Page).where(
                    Page.id == page_id,
                    Page.is_delete == 0,
                )
                result = await session.execute(stmt)
                page = result.scalar_one_or_none()
                if not page:
                    return None
                return page.content or None

        except Exception as e:
            logger.error(f"[ws] load current page html failed: {e}", flush=True)
            return None

        return None

    # ============================================
    # CURRENT PAGE CSS
    # ============================================

    async def _load_current_page_css(self, page_id: int) -> Optional[str]:
        """Load the current page CSS from the Page table.

        Returns the CSS string, or None if the page is missing,
        deleted, has no CSS, or the read fails. Never raises.
        """
        try:
            from neurocad.core.models.base import Page
            from neurocad.utils.sqlite import get_db_sqlite
            from sqlalchemy import select

            async for session in get_db_sqlite():
                stmt = select(Page).where(
                    Page.id == page_id,
                    Page.is_delete == 0,
                )
                result = await session.execute(stmt)
                page = result.scalar_one_or_none()
                if not page:
                    return None
                return page.css or None

        except Exception as e:
            logger.error(f"[ws] load current page css failed: {e}", flush=True)
            return None

        return None