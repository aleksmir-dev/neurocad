# core/engine/lib/llm/websocket/runners.py

"""Развилка по агентам для _run_agent.

Когда добавляете нового агента:
  1. Добавьте метод _run_agent_<name> в chat/ (миксин) / fx.py.
  2. Добавьте ветку в run_continuation() ниже.
  3. Добавьте имя агента в AGENT_NAMES / AGENT_RUN_NAMES.

AGENT_NAMES — это hypothesis в PageChat (для _find_active_run_id).
AGENT_RUN_NAMES — это Run.agent в БД (префикс папки).
"""

from typing import Any, Dict, List, Optional

from fastapi import WebSocket


#: hypothesis в PageChat (то, что сохраняет _handle_route_question).
AGENT_NAMES = (
    "create",        # _05_create
    "personal",      # _04_personal
    "edit",          # _02_edit
    "doc",           # _06_doc
    "base",          # _07_base
    "article",       # _08_article
    "update",        # _09_update
)

#: Run.agent в БД (префикс папки агента).
AGENT_RUN_NAMES = (
    "_05_create",
    "_04_personal",
    "_02_edit",
    "_06_doc",
    "_07_base",
    "_08_article",
    "_09_update",
)


async def run_continuation(
    self,
    *,
    agent: str,
    websocket: WebSocket,
    page_id: int,
    user_id: Optional[int],
    run_id: int,
    user_message: str,
    provider: Any,
    current_html: Optional[str],
    selection: Optional[Dict[str, Any]],
    emit: Any,
    log: Any,
    history: Optional[List[Dict[str, Any]]] = None,
    current_css: Optional[str] = None,
) -> None:
    """Развилка: какой метод _run_agent_* вызвать для продолжения run.

    Добавляете нового агента — добавляете elif здесь.
    """
    if agent == "_04_personal":
        return await self._run_agent_04_personal(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            emit=emit,
            log=log,
            history=history,
        )

    if agent == "_02_edit":
        return await self._run_agent_02_edit(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            selection=selection,
            emit=emit,
            log=log,
            history=history,
        )

    if agent == "_06_doc":
        return await self._run_agent_06_doc(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            emit=emit,
            log=log,
            history=history,
        )

    if agent == "_07_base":
        return await self._run_agent_07_base(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            emit=emit,
            log=log,
            history=history,
        )

    if agent == "_08_article":
        return await self._run_agent_08_article(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            emit=emit,
            log=log,
            history=history,
        )

    if agent == "_09_update":
        return await self._run_agent_09_update(
            websocket=websocket,
            page_id=page_id,
            user_id=user_id,
            run_id=run_id,
            user_message=user_message,
            provider=provider,
            current_html=current_html,
            current_css=current_css,
            emit=emit,
            log=log,
            history=history,
        )

    # _05_create — дефолт (последний в цепочке)
    return await self._run_agent_05_create(
        websocket=websocket,
        page_id=page_id,
        user_id=user_id,
        run_id=run_id,
        user_message=user_message,
        provider=provider,
        current_html=current_html,
        emit=emit,
        log=log,
        history=history,
    )