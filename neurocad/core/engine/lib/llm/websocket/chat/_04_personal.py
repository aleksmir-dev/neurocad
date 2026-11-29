# core/engine/lib/llm/websocket/chat/_04_personal.py

"""_run_agent_04_personal — личная страница (один вызов disp._run_personal)."""

from typing import Any, Dict, List, Optional

from fastapi import WebSocket


class PersonalMixin:
    """_run_agent_04_personal: один вызов disp.handle_request (цикл внутри disp)."""

    async def _run_agent_04_personal(
        self,
        websocket: WebSocket,
        page_id: int,
        user_id: Optional[int],
        run_id: int,
        user_message: str,
        provider: Any,
        current_html: Optional[str],
        emit: Any,
        log: Any,
        first_result: Optional[dict] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Один вызов disp.handle_request. Цикл — внутри disp._run_personal.

        disp._run_personal сам эмитит page_step / html_update / page_css_update
        через `emit`. Здесь — только отправка финального результата
        (message / question / error) и `done`.
        """
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        result = first_result
        if result is None:
            # Only continue OUR run (a stale run_id of another agent
            # would make the dispatcher resume that agent).
            cont_run_id = run_id
            if cont_run_id is not None:
                owner = await self._get_run_agent(cont_run_id)
                if owner != "_04_personal":
                    cont_run_id = None

            result = await CoreEngineLibLlmDispService.handle_request(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=cont_run_id,
                history=history or [],
                selection=None,
                current_html=current_html,
                page_id=page_id,
                emit=emit,
                log=log,
            )
            await self._charge_tokens(websocket, provider)

        current_run_id = result.get("run_id") or run_id
        rtype = result.get("type")
        question = result.get("question")
        msg_text = result.get("message") or ""

        if rtype == "error":
            await self._finish_error(
                websocket, current_run_id, msg_text or "Ошибка",
            )
            return

        if question:
            await self._handle_route_question(
                websocket=websocket,
                page_id=page_id,
                run_id=current_run_id,
                question=question,
                hypothesis="personal",
            )
            return

        # disp._run_personal уже вернул финальный message
        # ("Страница создана.") или html (старый режим).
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
                websocket, {"type": "done", "run_id": current_run_id},
            )
            return

        if msg_text:
            try:
                await CoreEngineLibWordLlmService.save_chat_message(
                    page_id=page_id,
                    role="assistant",
                    content=msg_text,
                    run_id=current_run_id,
                )
            except Exception:
                pass
            await self._safe_send(
                websocket,
                {"type": "assistant_message", "content": msg_text},
            )

        await self._safe_send(
            websocket, {"type": "done", "run_id": current_run_id},
        )