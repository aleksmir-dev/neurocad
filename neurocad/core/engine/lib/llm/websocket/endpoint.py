# core/engine/lib/llm/websocket/endpoint.py

"""EndpointMixin — the WebSocket endpoint and its main loop.

This is the only entry point of the LLM editor over WS:

    /core/engine/lib/llm/ws/{page_id}

One connection per open editor tab. The loop:

  1. Authenticates the user (cookie JWT).
  2. Accepts the connection (any authenticated user).
  3. Reads messages in a loop and dispatches by `type`:

       start         — full flow: disp.handle_request (see _run_agent)
       effect_edit   — direct: _52_effect_edit (see _run_effect_edit)
       effect_rename — direct: _53_effect_rename (see _run_effect_rename)
       create_effect — direct: _51_effect (see _run_create_effect)
       cancel        — sets the cancel flag for the current run
       ping          — replies with pong

     Anything else → `error` frame.

  4. On disconnect (client closed tab, network drop): sets the cancel
     flag for the current run, marks it cancelled in the DB, and
     returns. The endpoint does not try to keep the connection alive.

One task per connection:
  The dispatcher runs in `asyncio.create_task(...)` so the main loop
  stays responsive to `cancel` and `ping` while an agent is working.
  Only ONE task can be active at a time — a new `start` (or
  effect_edit, or effect_rename, or create_effect) refuses to run
  while a task is in flight and sends an `error` frame instead.

run_id on `start`:
  The endpoint does NOT try to find an active Run by itself. It
  always passes run_id=None to _run_agent. The dispatcher
  (disp/service.py) then calls _find_active_*_run_id (disp/runs.py)
  to decide whether to continue an active Run or create a new one.
  This keeps the "which Run is active" logic in one place — the
  dispatcher — instead of duplicating it in the WS layer.

Cancel semantics:
  Cancelling does NOT abort the in-flight LLM request. The cancel
  event is checked by the dispatcher after the current call finishes.
  See dispatch.py / fx.py for the exact check points.
"""

import asyncio
import json
import traceback
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect


class EndpointMixin:
    """WebSocket endpoint + per-connection main loop."""

    async def llm_ws_endpoint(self, websocket: WebSocket, page_id: int) -> None:
        """WebSocket endpoint. Mounted as /ws/{page_id}."""
        await self._log(
            websocket,
            "info",
            f"[ws] === incoming connection for page {page_id} ===",
        )

        # ---- Auth ----
        user = await self._authenticate_ws(websocket)
        await self._log(
            websocket, "info",
            f"[ws] auth result: user_id={user.get('id') if user else None}",
        )

        if not user:
            await websocket.close(code=4403)
            return

        # Any authenticated user may use the LLM chat.
        # (Previously this required is_superadmin — removed so that
        # regular users can also use the editor.)

        # The balance/charging helpers read the user id from
        # websocket.state (BalanceMixin._check_balance and friends), so it
        # must be set before any agent runs.
        websocket.state.user_id = user.get("id")
        websocket.state.user = user

        await websocket.accept()
        await self._log(
            websocket,
            "info",
            f"[ws] page {page_id} connected (user_id={user.get('id')})",
        )

        # Per-connection state.
        current_task: Optional[asyncio.Task] = None
        current_run_id: Optional[int] = None

        try:
            while True:
                # ---- Receive ----
                try:
                    msg = await websocket.receive_json()
                except json.JSONDecodeError as e:
                    await self._log(websocket, "warning", f"[ws] invalid JSON: {e}")
                    await self._safe_send(
                        websocket,
                        {"type": "error", "message": "Некорректный JSON"},
                    )
                    continue

                mtype = msg.get("type")

                # ---- Keepalive ----
                if mtype == "ping":
                    await self._safe_send(websocket, {"type": "pong"})
                    continue

                await self._log(
                    websocket,
                    "info",
                    f"[ws] received: type={mtype}, keys={list(msg.keys())}",
                )

                # ============================================
                # TYPE: start — disp (router → none / personal /
                # create / edit / doc / base / article / update)
                # ============================================
                if mtype == "start":
                    # Supersede any active run for this page.
                    await self._supersede_active_run(websocket, page_id, current_run_id)

                    # Refuse a new start while a task is in flight.
                    if current_task and not current_task.done():
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Предыдущий запрос ещё выполняется",
                            },
                        )
                        continue

                    user_message = msg.get("message", "").strip()
                    selection = msg.get("selection") or None

                    if not user_message:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Пустой запрос"},
                        )
                        continue

                    # IMPORTANT: persist the user message BEFORE loading
                    # the history snapshot.
                    #
                    # Multi-step agents like _04_personal / _05_create
                    # build their `brief` prompt from the history
                    # (PageChat), NOT from `request.prompt`. If we load
                    # `history` first and persist second, the snapshot
                    # passed to `_run_agent` does NOT contain the
                    # current message — the brief stage then can't see
                    # "make a personal page for Puss in Boots" and asks
                    # "What's your name?".
                    #
                    # _02_edit uses `request.prompt` directly, so the
                    # order doesn't matter for it — but it doesn't hurt
                    # either.
                    await self._persist_user_message(websocket, page_id, user_message)
                    history = await self._load_history(page_id)

                    # run_id = None — disp.handle_request сам найдёт
                    # активный Run (через _find_active_*_run_id в
                    # disp/runs.py) или создаст новый. Логика
                    # «какой Run активен» — в диспетчере, не здесь.
                    run_id = None
                    current_run_id = None

                    await self._safe_send(
                        websocket,
                        {"type": "run_started", "run_id": None},
                    )

                    current_task = asyncio.create_task(
                        self._run_agent(
                            websocket=websocket,
                            page_id=page_id,
                            user_id=user.get("id"),
                            run_id=None,
                            user_message=user_message,
                            selection=selection,
                            history=history,
                        )
                    )

                # ============================================
                # TYPE: effect_edit
                # ============================================
                elif mtype == "effect_edit":
                    await self._supersede_active_run(websocket, page_id, current_run_id)

                    if current_task and not current_task.done():
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Предыдущий запрос ещё выполняется",
                            },
                        )
                        continue

                    user_message = msg.get("message", "").strip()
                    effect_id = (msg.get("effect_id") or "").strip()
                    effect_css = msg.get("effect_css") or ""
                    effect_label = msg.get("effect_label") or None
                    raw_existing = msg.get("existing_effect_ids") or []
                    existing_effect_ids = [
                        str(x).strip()
                        for x in raw_existing
                        if isinstance(x, (str, int)) and str(x).strip()
                    ]

                    if not user_message:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Пустой запрос"},
                        )
                        continue

                    if not effect_id or not effect_css:
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Режим правки эффекта не активен",
                            },
                        )
                        continue

                    # Persist before load — same reason as `start`.
                    await self._persist_user_message(websocket, page_id, user_message)
                    history = await self._load_history(page_id)

                    run = await self._create_run(
                        websocket, page_id, user_message, [], user.get("id"),
                    )
                    if not run:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Не удалось создать run"},
                        )
                        continue

                    current_run_id = run["id"]
                    self._get_cancel_event(current_run_id)

                    await self._safe_send(
                        websocket,
                        {"type": "run_started", "run_id": current_run_id},
                    )

                    current_task = asyncio.create_task(
                        self._run_effect_edit(
                            websocket=websocket,
                            page_id=page_id,
                            run_id=current_run_id,
                            user_message=user_message,
                            effect_id=effect_id,
                            effect_css=effect_css,
                            effect_label=effect_label,
                            existing_effect_ids=existing_effect_ids,
                            history=history,
                        )
                    )

                # ============================================
                # TYPE: effect_rename
                # ============================================
                elif mtype == "effect_rename":
                    await self._supersede_active_run(websocket, page_id, current_run_id)

                    if current_task and not current_task.done():
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Предыдущий запрос ещё выполняется",
                            },
                        )
                        continue

                    user_message = msg.get("message", "").strip()
                    effect_id = (msg.get("effect_id") or "").strip()
                    effect_css = msg.get("effect_css") or ""
                    effect_label = msg.get("effect_label") or None
                    raw_existing = msg.get("existing_effect_ids") or []
                    existing_effect_ids = [
                        str(x).strip()
                        for x in raw_existing
                        if isinstance(x, (str, int)) and str(x).strip()
                    ]

                    if not effect_id or not effect_css:
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Режим переименования не активен",
                            },
                        )
                        continue

                    # Persist before load — same reason as `start`.
                    await self._persist_user_message(
                        websocket, page_id, user_message or "переименование эффекта",
                    )
                    history = await self._load_history(page_id)

                    run = await self._create_run(
                        websocket, page_id,
                        user_message or "переименование эффекта",
                        [], user.get("id"),
                    )
                    if not run:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Не удалось создать run"},
                        )
                        continue

                    current_run_id = run["id"]
                    self._get_cancel_event(current_run_id)

                    await self._safe_send(
                        websocket,
                        {"type": "run_started", "run_id": current_run_id},
                    )

                    current_task = asyncio.create_task(
                        self._run_effect_rename(
                            websocket=websocket,
                            page_id=page_id,
                            run_id=current_run_id,
                            user_message=user_message,
                            effect_id=effect_id,
                            effect_css=effect_css,
                            effect_label=effect_label,
                            existing_effect_ids=existing_effect_ids,
                            history=history,
                        )
                    )

                # ============================================
                # TYPE: create_effect
                # ============================================
                elif mtype == "create_effect":
                    await self._supersede_active_run(websocket, page_id, current_run_id)

                    if current_task and not current_task.done():
                        await self._safe_send(
                            websocket,
                            {
                                "type": "error",
                                "message": "Предыдущий запрос ещё выполняется",
                            },
                        )
                        continue

                    user_message = msg.get("message", "").strip()
                    previous_draft = msg.get("previous_draft") or None
                    raw_existing = msg.get("existing_effect_ids") or []
                    existing_effect_ids = [
                        str(x).strip()
                        for x in raw_existing
                        if isinstance(x, (str, int)) and str(x).strip()
                    ]

                    if not user_message:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Пустой запрос"},
                        )
                        continue

                    # Persist before load — same reason as `start`.
                    await self._persist_user_message(websocket, page_id, user_message)
                    history = await self._load_history(page_id)

                    run = await self._create_run(
                        websocket, page_id, user_message, [], user.get("id"),
                    )
                    if not run:
                        await self._safe_send(
                            websocket,
                            {"type": "error", "message": "Не удалось создать run"},
                        )
                        continue

                    current_run_id = run["id"]
                    self._get_cancel_event(current_run_id)

                    await self._safe_send(
                        websocket,
                        {"type": "run_started", "run_id": current_run_id},
                    )

                    current_task = asyncio.create_task(
                        self._run_create_effect(
                            websocket=websocket,
                            page_id=page_id,
                            run_id=current_run_id,
                            user_message=user_message,
                            previous_draft=previous_draft,
                            existing_effect_ids=existing_effect_ids,
                            history=history,
                        )
                    )

                # ============================================
                # TYPE: cancel
                # ============================================
                elif mtype == "cancel":
                    await self._log(
                        websocket,
                        "info",
                        f"[ws] cancel received for run {current_run_id}",
                    )
                    if current_run_id:
                        ev = self._cancel_events.get(current_run_id)
                        if ev:
                            ev.set()
                        await self._cancel_run_in_db(
                            websocket, current_run_id, "cancelled by user",
                        )

                # ============================================
                # Unknown type
                # ============================================
                else:
                    await self._safe_send(
                        websocket,
                        {
                            "type": "error",
                            "message": f"Неизвестный тип сообщения: {mtype}",
                        },
                    )

        # ---- Client closed the socket ----
        except WebSocketDisconnect as e:
            await self._log(
                websocket,
                "info",
                f"[ws] page {page_id} disconnected: "
                f"code={e.code} reason={e.reason!r}",
            )
            if current_run_id:
                ev = self._cancel_events.get(current_run_id)
                if ev:
                    ev.set()
                await self._cancel_run_in_db(
                    websocket, current_run_id, "websocket disconnected",
                )

        # ---- Unexpected error in the main loop ----
        except Exception as e:
            await self._log(
                websocket,
                "error",
                f"[ws] unexpected error in main loop: {e}\n"
                f"{traceback.format_exc()}",
            )
            raise

        # ---- Always: clear the cancel event for the last run ----
        finally:
            if current_run_id:
                self._clear_cancel_event(current_run_id)
            await self._log(
                websocket,
                "info",
                f"[ws] handler for page {page_id} finished",
            )

    # ============================================
    # SMALL HELPERS USED ONLY BY THE ENDPOINT
    # ============================================

    async def _supersede_active_run(
        self,
        websocket: WebSocket,
        page_id: int,
        current_run_id: Optional[int],
    ) -> None:
        """Cancel any DB-registered active run for this page."""
        from neurocad.core.engine.lib.word.llm.runs import (
            CoreEngineLibWordLlmRuns,
        )

        try:
            active = await CoreEngineLibWordLlmRuns.get_active_run_for_page(page_id)
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] get_active_run failed: {e}",
            )
            return

        if not active:
            return

        try:
            await CoreEngineLibWordLlmRuns.cancel_run(
                active["id"], "superseded by a new run",
            )
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] cancel_run failed: {e}",
            )

        ev = self._cancel_events.get(active["id"])
        if ev:
            ev.set()

    async def _persist_user_message(
        self,
        websocket: WebSocket,
        page_id: int,
        text: str,
    ) -> None:
        """Save the user's message into page_chat. Best-effort."""
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        try:
            await CoreEngineLibWordLlmService.save_chat_message(
                page_id=page_id,
                role="user",
                content=text,
            )
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] save user msg failed: {e}",
            )

    async def _create_run(
        self,
        websocket: WebSocket,
        page_id: int,
        user_message: str,
        block_catalog: list,
        user_id: Optional[int],
    ) -> Optional[dict]:
        """Create a run row in the DB (used by direct WS types only)."""
        from neurocad.core.engine.lib.word.llm.runs import (
            CoreEngineLibWordLlmRuns,
        )

        try:
            return await CoreEngineLibWordLlmRuns.create_run(
                page_id=page_id,
                user_message=user_message,
                block_catalog=block_catalog,
                user_id=user_id,
            )
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] create_run failed: {e}",
            )
            return None

    async def _cancel_run_in_db(
        self,
        websocket: WebSocket,
        run_id: int,
        reason: str,
    ) -> None:
        """Mark a run as cancelled in the DB. Best-effort."""
        from neurocad.core.engine.lib.word.llm.runs import (
            CoreEngineLibWordLlmRuns,
        )

        try:
            await CoreEngineLibWordLlmRuns.cancel_run(run_id, reason)
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[ws] cancel_run({run_id}) failed: {e}",
            )