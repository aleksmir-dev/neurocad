# core/engine/lib/llm/websocket/chat/_02_edit.py

"""_run_agent_02_edit — edit the selected element (цикл, вариант B)."""

from typing import Any, Dict, List, Optional

from fastapi import WebSocket


class EditMixin:
    """_run_agent_02_edit: edit the selected element (agent _02_edit)."""

    async def _run_agent_02_edit(
        self,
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
        first_result: Optional[dict] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Edit the selected element (agent _02_edit).

        Цикл до done. Каждый шаг:
          - question  → assistant_message + done (ждём ответа пользователя);
          - patch     → element_update (selector + html) +
                        element_css_update (selector + css)  для source="chat"
                        css_update (effect_id)                для source="panel";
          - done      → assistant_message + done.

        Почему element_css_update, а не page_css_update
        ------------------------------------------------
        `_02_edit` правит ОДИН элемент. Его CSS — это патч для уникального
        селектора (#id / [data-selected-id]). Если отправить его как
        page_css_update, клиентский `_applyPageCss` вызовет `setStyle(css)` —
        и ЗАМЕНИТ весь CSS страницы на этот один патч. В результате
        страница теряет все остальные стили.

        `element_css_update` говорит клиенту: «дополни текущий CSS этим
        патчем, не заменяй». Обрабатывается в handler.js / chat.js
        (`_applyElementCss`).

        Почему prompt_for_step НЕ сбрасывается
        --------------------------------------
        В отличие от _05_create / _04_personal (где brief собирает данные,
        а дальше секции генерируются без prompt), _02_edit на КАЖДОМ шаге
        (brief / analysis / patch) нужен ИСХОДНЫЙ запрос пользователя:
          - brief   — уточнить, что менять;
          - analysis — решить mode (css / html / text / mixed);
          - patch   — сгенерировать патч по запросу.

        Если сбросить prompt_for_step в "" после brief_ready (как в
        _05_create), то analysis получит пустой user_prompt и вернёт
        fallback mixed с пустым патчем (ошибка «Модель вернула пустые
        html и css»). Поэтому prompt_for_step остаётся = user_message
        на всех шагах.
        """
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        MAX_STEPS = 10
        step_count = 0
        current_run_id = run_id
        result = first_result
        history = history or []

        # NOTE: prompt_for_step НЕ сбрасывается после brief_ready.
        # _02_edit нужен исходный user_message на каждом шаге
        # (brief / analysis / patch). См. docstring.
        prompt_for_step = user_message

        while step_count < MAX_STEPS:
            step_count += 1

            if result is None:
                # Only continue OUR run. A stale run_id from another
                # agent (e.g. the previous _05_create run) would make
                # the dispatcher resume that agent and then _02_edit's
                # _load_agent_run would raise "Run не найден".
                cont_run_id = current_run_id
                if cont_run_id is not None:
                    owner = await self._get_run_agent(cont_run_id)
                    if owner != "_02_edit":
                        cont_run_id = None

                result = await CoreEngineLibLlmDispService.handle_request(
                    provider=provider,
                    user_message=prompt_for_step,
                    user_id=user_id,
                    run_id=cont_run_id,
                    history=history,
                    selection=selection,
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
            state = result.get("state") or {}
            current_run_id = result.get("run_id") or current_run_id

            # ⚠️ НЕ сбрасываем prompt_for_step в "" после brief_ready.
            # См. docstring: _02_edit нужен исходный запрос на каждом шаге.

            if rtype == "error":
                await self._finish_error(
                    websocket, current_run_id,
                    result.get("message") or "Ошибка",
                )
                return

            # Уточняющий вопрос (brief / analysis)
            if question:
                await self._handle_route_question(
                    websocket=websocket,
                    page_id=page_id,
                    run_id=current_run_id,
                    question=question,
                    hypothesis="edit",
                )
                return

            # Патч готов — применяем на клиенте (вариант B: два фрейма)
            if next_action == "patch":
                selector = result.get("selector") or ""
                new_html = result.get("html") or ""
                new_css = result.get("css") or ""
                effect_id = result.get("effect_id")

                if selector and new_html:
                    await self._safe_send(
                        websocket,
                        {
                            "type": "element_update",
                            "selector": selector,
                            "html": new_html,
                        },
                    )

                if new_css:
                    if effect_id:
                        # source="panel" — CSS эффекта.
                        # css_update → EditSession.handleCss (effect edit
                        # mode из панели эффектов). Это отдельный флоу,
                        # он корректно работает с setStyle.
                        await self._safe_send(
                            websocket,
                            {
                                "type": "css_update",
                                "effect_id": effect_id,
                                "css": new_css,
                                "new_id": result.get("new_id"),
                                "new_label": result.get("new_label"),
                            },
                        )
                    else:
                        # source="chat" — CSS выделенного элемента.
                        # element_css_update → handler.js → chat._applyElementCss,
                        # который ДОПОЛНЯЕТ текущий CSS, а не заменяет.
                        await self._safe_send(
                            websocket,
                            {
                                "type": "element_css_update",
                                "selector": selector,
                                "css": new_css,
                            },
                        )

                # NOTE: no service message is saved here. The active
                # run is resolved by _find_active_run_id via the
                # Run.agent + run_id of the final "Готово." message; an
                # extra "edit:<selector>" row would only show up in the
                # chat panel as a technical artefact for the user.

                # The patch is the last generative step of _02_edit:
                # brief → analysis → patch → done. Without this the
                # loop asks the dispatcher for one more step, the
                # dispatcher starts a NEW run (router again) and the
                # edit repeats forever.
                done = True

            if done or next_action == "done":
                final_msg = "Готово."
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
            "Превышено максимальное количество шагов правки.",
        )