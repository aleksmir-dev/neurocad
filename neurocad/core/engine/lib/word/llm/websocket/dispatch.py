# core/engine/lib/llm/websocket/dispatch.py

"""DispatchMixin — _run_agent (router → run_continuation) + continuation.

This file used to hold four run methods (one per WS type). After the
split:

  - chat runs        → ChatMixin (chat/base.py + chat/_NN_*.py)
  - effect runs      → FxMixin (fx.py)
  - balance helpers  → BalanceMixin (balance.py)

DispatchMixin now contains only:

  _run_agent           — the "start" flow: router → run_continuation
                         (or a direct rtype dispatch for legacy agents).
  _handle_route_question — save the clarifying question + send it.
  _get_run_agent       — return Run.agent for run_id (or None).

run_continuation lives in runners.py — the branch by Run.agent.

MRO: DispatchMixin(BalanceMixin, ChatMixin, FxMixin). All run methods
and balance helpers are available on `self` via MRO.
"""

import traceback
from typing import Any, Dict, List, Optional

from fastapi import WebSocket
from sqlalchemy import select

from .agents import (
    AGENT_NAMES,
    AGENT_RUN_NAMES,
)
from .balance import BalanceMixin
from .chat.base import ChatMixin
from .fx import FxMixin
from .runners import run_continuation


class DispatchMixin(BalanceMixin, ChatMixin, FxMixin):
    """Run methods for the WS request types."""

    # ============================================
    # CLARIFYING QUESTION
    # ============================================

    async def _handle_route_question(
        self,
        websocket: WebSocket,
        page_id: int,
        run_id: Optional[int],
        question: str,
        hypothesis: Optional[str] = None,
    ) -> None:
        """Save a clarifying question and send it to the client.

        Steps:
          1. Save the question as an assistant message with
             is_quest=1 (so the router recognises the next user
             message as a reply).
          2. Send the question to the client.
          3. Send `done` with the current run_id.
        """
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        try:
            await CoreEngineLibWordLlmService.save_chat_message(
                page_id=page_id,
                role="assistant",
                content=question,
                is_quest=True,
                hypothesis=hypothesis,
                run_id=run_id,
            )
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] save question failed: {e}",
            )

        await self._safe_send(
            websocket,
            {"type": "assistant_message", "content": question},
        )
        await self._safe_send(
            websocket, {"type": "done", "run_id": run_id},
        )

    # ============================================
    # TYPE: start — disp (router → none / personal / create / edit /
    # doc / base / article / update)
    # ============================================

    async def _run_agent(
        self,
        websocket: WebSocket,
        page_id: int,
        user_id: Optional[int],
        run_id: Optional[int],
        user_message: str,
        selection: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Dispatch one chat message through CoreEngineLibLlmDispService."""
        try:
            from neurocad.core.engine.lib.llm.disp.service import (
                CoreEngineLibLlmDispService,
            )

            history = history or []

            bal = await self._check_balance(websocket, run_id)
            if bal is None:
                return

            log = getattr(websocket.app.state, "log", None)
            provider = await self._get_provider(log=log)

            current_html = await self._load_current_page_html(page_id)
            current_css = await self._load_current_page_css(page_id)

            async def _emit(msg: dict) -> None:
                await self._safe_send(websocket, msg)

            # Continuation of an active Run — determine agent.
            #
            # IMPORTANT: if the Run referenced by `run_id` was soft-
            # deleted (cleanup_old_runs / _supersede_active_run →
            # is_delete=1, or status='cancelled'/'done'/'failed'),
            # _get_run_agent returns None. In that case we MUST NOT
            # fall through to the default "_05_create" — that agent
            # then calls _load_run(run_id), gets "Run не найден
            # (сервер перезапускался?)" and returns an opaque error
            # to the client. Instead, treat it as a fresh request:
            # reset run_id to None so _01_router runs again and picks
            # the right agent (e.g. "edit" when a selection is
            # present), and _02_edit._create_run makes a NEW Run.
            if run_id is not None:
                agent = await self._get_run_agent(run_id)
                if agent is not None:
                    return await run_continuation(
                        self,
                        agent=agent,
                        websocket=websocket,
                        page_id=page_id,
                        user_id=user_id,
                        run_id=run_id,
                        user_message=user_message,
                        provider=provider,
                        current_html=current_html,
                        current_css=current_css,
                        selection=selection,
                        emit=_emit,
                        log=log,
                        history=history,
                    )
                # Run is missing / soft-deleted / cancelled — start over.
                run_id = None

            result = await CoreEngineLibLlmDispService.handle_request(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=run_id,
                history=history,
                selection=selection,
                current_html=current_html,
                current_css=current_css,
                page_id=page_id,
                emit=_emit,
                log=log,
            )

            await self._charge_tokens(websocket, provider)

            effective_run_id = result.get("run_id") or run_id
            rtype = result.get("type")

            if rtype == "question":
                await self._handle_route_question(
                    websocket=websocket,
                    page_id=page_id,
                    run_id=effective_run_id,
                    question=result.get("message") or "",
                    hypothesis=result.get("hypothesis"),
                )
                return

            if rtype == "message":
                msg_text = result.get("message") or ""
                try:
                    from neurocad.core.engine.lib.word.llm.service import (
                        CoreEngineLibWordLlmService,
                    )
                    await CoreEngineLibWordLlmService.save_chat_message(
                        page_id=page_id,
                        role="assistant",
                        content=msg_text,
                        run_id=effective_run_id,
                    )
                except Exception as e:
                    await self._log(websocket, "warning", f"[ws] save msg failed: {e}")

                if msg_text:
                    await self._safe_send(
                        websocket,
                        {"type": "assistant_message", "content": msg_text},
                    )
                await self._safe_send(
                    websocket, {"type": "done", "run_id": effective_run_id},
                )
                return

            if rtype == "html":
                html = result.get("html") or ""
                css = result.get("css") or ""
                if html:
                    await self._safe_send(
                        websocket, {"type": "html_update", "html": html},
                    )
                if css:
                    await self._safe_send(
                        websocket, {"type": "page_css_update", "css": css},
                    )
                await self._safe_send(
                    websocket, {"type": "done", "run_id": effective_run_id},
                )
                return

            if rtype == "create":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="create",
                    )
                    return
                return await self._run_agent_05_create(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            # ── edit: правка выделенного (агент _02_edit) ──
            if rtype == "edit":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="edit",
                    )
                    return
                return await self._run_agent_02_edit(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    selection=selection,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            # ── doc: документация (агент _06_doc) ──
            if rtype == "doc":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="doc",
                    )
                    return
                return await self._run_agent_06_doc(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            # ── base: базовый шаблон (агент _07_base) ──
            if rtype == "base":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="base",
                    )
                    return
                return await self._run_agent_07_base(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            # ── article: статья (агент _08_article) ──
            if rtype == "article":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="article",
                    )
                    return
                return await self._run_agent_08_article(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            # ── update: обновление всей страницы (агент _09_update) ──
            if rtype == "update":
                new_run_id = result.get("run_id") or run_id
                if result.get("question"):
                    await self._handle_route_question(
                        websocket=websocket,
                        page_id=page_id,
                        run_id=new_run_id,
                        question=result["question"],
                        hypothesis="update",
                    )
                    return
                return await self._run_agent_09_update(
                    websocket=websocket,
                    page_id=page_id,
                    user_id=user_id,
                    run_id=new_run_id,
                    user_message=user_message,
                    provider=provider,
                    current_html=current_html,
                    current_css=current_css,
                    emit=_emit,
                    log=log,
                    first_result=result,
                    history=history,
                )

            msg_text = result.get("message") or "Ошибка"
            await self._finish_error(websocket, run_id, msg_text)

        except Exception as e:
            await self._log(
                websocket, "error",
                f"[run-agent] crashed: {e}\n{traceback.format_exc()}",
            )
            await self._finish_error(
                websocket, run_id, f"Внутренняя ошибка: {e}",
            )

    # ============================================
    # Helpers: active Run / agent
    # ============================================

    @staticmethod
    async def _get_run_agent(run_id: int) -> Optional[str]:
        """Return Run.agent for run_id (or None).

        Returns None for:
          - missing Run;
          - soft-deleted Run (is_delete=1) — e.g. cleanup_old_runs;
          - finished/cancelled Run — these must not be continued, the
            caller should start a fresh request instead.
        """
        try:
            from neurocad.core.models.base import Run
            from neurocad.utils.sqlite import get_db_sqlite

            async for session in get_db_sqlite():
                run = (
                    await session.execute(
                        select(Run).where(
                            Run.id == run_id,
                            Run.is_delete == 0,
                        )
                    )
                ).scalar_one_or_none()
                if run is None:
                    return None
                # A Run that has already finished (done / cancelled /
                # failed) cannot be continued — treat it as "not found"
                # so the caller starts a new request instead of trying
                # to _load_run() it and failing with an opaque error.
                if run.status in ("done", "cancelled", "failed"):
                    return None
                return run.agent
        except Exception:
            return None