# core/engine/lib/llm/websocket/chat/_07_base.py

"""_run_agent_07_base — базовый шаблон (цикл plan → base → done)."""

from typing import Any, Dict, List, Optional

from fastapi import WebSocket


class BaseMixin:
    """_run_agent_07_base: цикл до финала, план + каркас."""

    @staticmethod
    def _section_payload_base(result: dict) -> Dict[str, str]:
        """Достать html/css одной секции из state (для _07_base)."""
        section = result.get("section") or ""
        state = result.get("state") or {}
        css = ""
        html = ""
        if section:
            css = (state.get("css_by_section") or {}).get(section, "") or ""
            full_html = state.get("html") or ""
            if full_html:
                try:
                    from neurocad.core.engine.lib.llm.agents._07_base.html_ops import (
                        extract_section,
                    )
                    html = extract_section(full_html, section) or ""
                except Exception:
                    html = ""
        return {"html": html, "css": css}

    async def _run_agent_07_base(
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
        """Выполняет шаги _07_base (plan, base) в цикле до финала.

        Итоговый HTML собирается в _07_base/service.py (_finalize_html):
        header + [sidebar] + CONTENT_SLOT + footer. Клиент получает
        готовый каркас с плейсхолдером data-slot="content".
        """
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        MAX_STEPS = 40
        step_count = 0
        current_run_id = run_id
        result = first_result
        history = history or []
        prompt_for_step = user_message

        while step_count < MAX_STEPS:
            step_count += 1

            if result is None:
                # Only continue OUR run: a stale run_id from another
                # agent would make the dispatcher resume that agent,
                # then this agent's _load_agent_run raises "Run не найден".
                cont_run_id = current_run_id
                if cont_run_id is not None:
                    owner = await self._get_run_agent(cont_run_id)
                    if owner != "_07_base":
                        cont_run_id = None

                result = await CoreEngineLibLlmDispService.handle_request(
                    provider=provider,
                    user_message=prompt_for_step,
                    user_id=user_id,
                    run_id=cont_run_id,
                    history=history,
                    selection=None,
                    current_html=current_html,
                    page_id=page_id,
                    emit=emit,
                    log=log,
                )
                await self._charge_tokens(websocket, provider)

            rtype = result.get("type")
            next_action = result.get("next_action")
            done = bool(result.get("done"))
            question = result.get("question")
            section = result.get("section")
            section_order = result.get("section_order")
            state = result.get("state") or {}
            current_run_id = result.get("run_id") or current_run_id

            if state.get("brief_ready"):
                prompt_for_step = ""

            if rtype == "error":
                await self._finish_error(
                    websocket, current_run_id,
                    result.get("message") or "Ошибка",
                )
                return

            if question:
                await self._handle_route_question(
                    websocket=websocket,
                    page_id=page_id,
                    run_id=current_run_id,
                    question=question,
                    hypothesis="base",
                )
                return

            if section:
                payload = self._section_payload_base(result)
                await self._safe_send(
                    websocket,
                    {
                        "type": "page_step",
                        "run_id": current_run_id,
                        "next_action": next_action,
                        "section_name": section,
                        "section_order": section_order,
                        "html": payload["html"],
                        "css": payload["css"],
                        "done": done,
                    },
                )
                try:
                    await CoreEngineLibWordLlmService.save_chat_message(
                        page_id=page_id,
                        role="assistant",
                        content=f"section:{section}",
                        run_id=current_run_id,
                    )
                except Exception:
                    pass

            if done or next_action == "done":
                # Готовый каркас с CONTENT_SLOT (собран в service._finalize_html).
                # Шлём html_update с полным HTML (header + sidebar + main + footer).
                full_html = state.get("html") or ""
                if full_html:
                    await self._safe_send(
                        websocket, {"type": "html_update", "html": full_html},
                    )

                final_msg = "Базовый шаблон создан."
                try:
                    await CoreEngineLibWordLlmService.save_chat_message(
                        page_id=page_id,
                        role="assistant",
                        content=final_msg,
                        run_id=current_run_id,
                    )
                except Exception:
                    pass
                await self._safe_send(
                    websocket,
                    {"type": "assistant_message", "content": final_msg},
                )
                await self._safe_send(
                    websocket, {"type": "done", "run_id": current_run_id},
                )
                return

            result = None

        await self._finish_error(
            websocket, current_run_id,
            "Превышено максимальное количество шагов генерации.",
        )