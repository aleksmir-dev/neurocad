# core/engine/lib/llm/websocket/chat/_09_update.py

"""_run_agent_09_update — обновление всей страницы.

Цикл: brief → detect → styles → effects × N → content × N → svg × N → done.
Каждый шаг — один слой + одна секция (LLM не перегружен).
"""

from typing import Any, Dict, List, Optional

from fastapi import WebSocket


class UpdateMixin:
    """_run_agent_09_update: многошаговый цикл по слоям и секциям."""

    @staticmethod
    def _section_payload_update(result: dict) -> Dict[str, str]:
        """Достать html/css одного шага (layer + section) для _09_update.

        В отличие от _05_create / _06_doc / _07_base / _08_article,
        у _09_update НЕТ css_by_section — есть new_html / new_css,
        которые накапливаются по шагам. Поэтому:
          - для styles (section="_all") — html пустой, css = текущий new_css;
          - для effects / content / svg — html = extract_section(new_html, section),
            css = result.get("css") (если LLM вернула новый CSS для этой секции)
            или "" (если только HTML).
        """
        layer = result.get("layer") or ""
        section = result.get("section") or ""
        state = result.get("state") or {}
        new_html = state.get("new_html") or ""
        new_css = state.get("new_css") or ""
        html = ""
        css = ""
        if layer == "styles":
            # Глобальные стили: html не меняется, css — весь new_css
            css = new_css
        else:
            # effects / content / svg: html одной секции + (опционально) css
            css = result.get("css") or ""
            if section and new_html:
                try:
                    from neurocad.core.engine.lib.llm.agents._09_update.html_ops import (
                        extract_section,
                    )
                    html = extract_section(new_html, section) or ""
                except Exception:
                    html = ""
        return {"html": html, "css": css}

    async def _run_agent_09_update(
        self,
        websocket: WebSocket,
        page_id: int,
        user_id: Optional[int],
        run_id: int,
        user_message: str,
        provider: Any,
        current_html: Optional[str],
        current_css: Optional[str] = None,
        emit: Any = None,
        log: Any = None,
        first_result: Optional[dict] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Выполняет шаги _09_update в цикле до финала.

        Пайплайн:
          brief → detect → styles (1 шаг) → effects × N → content × N
          → svg × N → done

        Каждый шаг — один слой + одна секция (LLM не перегружен).
        На клиент уходит `page_step` с `layer` / `section_name` / `html` /
        `css`. Финальный `done` — `html_update` (полный new_html) +
        `page_css_update` (полный new_css).

        `current_html` / `current_css` — исходная страница (из Page).
        Используются только на первом шаге (когда `result is None` и
        `run_id` — новый). Дальше — из `state`.
        """
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        MAX_STEPS = 60
        step_count = 0
        current_run_id = run_id
        result = first_result
        history = history or []
        prompt_for_step = user_message
        # current_html / current_css передаём в handle_request только пока
        # результат ещё не получен (первый шаг) и только если это новый Run.
        # После первого шага _09_update берёт всё из state.
        initial_html = current_html
        initial_css = current_css

        while step_count < MAX_STEPS:
            step_count += 1

            if result is None:
                # Only continue OUR run: a stale run_id from another
                # agent would make the dispatcher resume that agent,
                # then this agent's _load_agent_run raises "Run не найден".
                cont_run_id = current_run_id
                if cont_run_id is not None:
                    owner = await self._get_run_agent(cont_run_id)
                    if owner != "_09_update":
                        cont_run_id = None

                result = await CoreEngineLibLlmDispService.handle_request(
                    provider=provider,
                    user_message=prompt_for_step,
                    user_id=user_id,
                    run_id=cont_run_id,
                    history=history,
                    selection=None,
                    current_html=initial_html,
                    current_css=initial_css,
                    page_id=page_id,
                    emit=emit,
                    log=log,
                )
                await self._charge_tokens(websocket, provider)
                # После первого шага исходная страница уже в state —
                # повторно не передаём.
                initial_html = None
                initial_css = None

            rtype = result.get("type")
            next_action = result.get("next_action")
            done = bool(result.get("done"))
            question = result.get("question")
            layer = result.get("layer")
            section = result.get("section")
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
                    hypothesis="update",
                )
                return

            # page_step для шага слоя / секции (styles / effects / content / svg)
            if layer:
                payload = self._section_payload_update(result)
                await self._safe_send(
                    websocket,
                    {
                        "type": "page_step",
                        "run_id": current_run_id,
                        "next_action": next_action,
                        "layer": layer,
                        "section_name": section,
                        "html": payload["html"],
                        "css": payload["css"],
                        "done": done,
                    },
                )
                try:
                    label = (
                        f"update:{layer}:{section}"
                        if section
                        else f"update:{layer}"
                    )
                    await CoreEngineLibWordLlmService.save_chat_message(
                        page_id=page_id,
                        role="assistant",
                        content=label,
                        run_id=current_run_id,
                    )
                except Exception:
                    pass

            if done or next_action == "done":
                # Финальный full-html + full-css (state.new_html / state.new_css)
                final_html = (
                    state.get("new_html") or state.get("current_html") or ""
                )
                final_css = (
                    state.get("new_css") or state.get("current_css") or ""
                )
                if final_html:
                    await self._safe_send(
                        websocket,
                        {"type": "html_update", "html": final_html},
                    )
                if final_css:
                    await self._safe_send(
                        websocket,
                        {"type": "page_css_update", "css": final_css},
                    )

                final_msg = "Страница обновлена."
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
            "Превышено максимальное количество шагов обновления.",
        )