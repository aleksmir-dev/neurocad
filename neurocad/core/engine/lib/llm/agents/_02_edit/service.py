# core/engine/lib/llm/agents/_02_edit/service.py

"""Orchestrator for the _02_edit agent.

Один `next` = один шаг. State живёт в Run.state_json.
Шаги: brief → analysis → patch → done.

Два входа:
  - source="chat"  — правка выделенного элемента (selection + current_html);
  - source="panel" — правка CSS эффекта (effect_id + effect_css).
"""

import json
import re
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from neurocad.core.models.base import Run
from neurocad.utils.sqlite import get_db_sqlite
from neurocad.utils.log import Log

from neurocad.core.engine.lib.llm.disp.service import CoreEngineLibLlmDispService

from .constants import (
    DEFAULT_JSON_RETRIES,
    MAX_CSS_LEN,
    MAX_HTML_LEN,
    MAX_SVG_LEN,
    MODE_CSS,
    MODE_HTML,
    MODE_MIXED,
    MODE_SVG,
    MODE_TEXT,
    SOURCE_CHAT,
    SOURCE_PANEL,
    VALID_MODES,
    VALID_SOURCES,
)
from .prompt import CoreEngineLibLlmAgentsEditPrompt
from .schema import CoreEngineLibLlmAgentsEditRequest
from .state import EditState

AGENT_NAME = "_02_edit"

EmitFn = Optional[Callable[[dict], Awaitable[None]]]

_FALLBACK_LOG = Log()

# Fallback text when the client sent an empty prompt. The user must
# always see *some* intent — otherwise the LLM falls back to "mixed"
# and returns an empty patch ("Модель вернула пустые html и css").
_FALLBACK_USER_PROMPT = "Внеси правку в выделенный элемент."


class CoreEngineLibLlmAgentsEditService:
    """Single entry point: stage='next' — one step per call."""

    _cleanup_done: bool = False

    # ------------------------------------------------------------------ #
    # emit
    # ------------------------------------------------------------------ #
    @classmethod
    async def _emit(
        cls,
        events: List[dict],
        emit: EmitFn,
        event: dict,
        log: Optional[Log] = None,
    ) -> None:
        events.append(event)
        if emit is not None:
            try:
                await emit(event)
            except Exception as e:
                if log:
                    await log.log_warning(
                        target="llm._02_edit",
                        message=f"emit failed: {e}",
                    )

    # ------------------------------------------------------------------ #
    # lazy cleanup
    # ------------------------------------------------------------------ #
    @classmethod
    async def _maybe_cleanup(
        cls,
        log: Optional[Log] = None,
        ttl_hours: int = 24,
        interval_hours: int = 6,
    ) -> None:
        if cls._cleanup_done:
            return
        cls._cleanup_done = True
        try:
            await CoreEngineLibLlmDispService.cleanup_if_due(
                ttl_hours=ttl_hours,
                interval_hours=interval_hours,
                log=log,
            )
        except Exception as e:
            if log:
                await log.log_warning(
                    target="llm._02_edit",
                    message=f"cleanup_if_due failed: {e}",
                )

    # ------------------------------------------------------------------ #
    # json helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _strip_markdown_fences(cls, content: str) -> str:
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        return content.strip()

    @classmethod
    def _extract_json_object(cls, content: str) -> str:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1:
            raise ValueError("No JSON object found in response")
        if end == -1 or end <= start:
            raise ValueError(
                "JSON оборван (len=" + str(len(content)) + "). "
                "Вероятно, ответ модели обрезан по max_tokens."
            )
        return content[start:end + 1]

    @classmethod
    def _parse_json(cls, content: str) -> dict:
        cleaned = cls._strip_markdown_fences(content)
        json_str = cls._extract_json_object(cleaned)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError("Invalid JSON: " + str(e))

    # ------------------------------------------------------------------ #
    # provider helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _check_finish_reason(cls, raw: Any) -> None:
        reason = None
        if isinstance(raw, dict):
            reason = raw.get("finish_reason")
            if reason is None and isinstance(raw.get("choices"), list) and raw["choices"]:
                reason = raw["choices"][0].get("finish_reason")
        if reason == "length":
            raise ValueError(
                "LLM обрезала ответ по max_tokens. Увеличьте лимит "
                "или упростите запрос."
            )

    @classmethod
    async def _chat(cls, provider: Any, messages: List[Dict[str, Any]]) -> str:
        raw = await provider.generate_completion(messages, max_tokens=200000)
        cls._check_finish_reason(raw)

        if isinstance(raw, str):
            content = raw.strip()
        elif isinstance(raw, dict):
            content = (raw.get("content") or "").strip()
        else:
            content = str(raw).strip()

        return cls._strip_markdown_fences(content)

    @classmethod
    async def _chat_json_with_retry(
        cls,
        provider: Any,
        messages: List[Dict[str, Any]],
        stage: str,
        events: List[dict],
        emit: EmitFn,
        log: Optional[Log] = None,
        retries: int = DEFAULT_JSON_RETRIES,
    ) -> dict:
        last_content = await cls._chat(provider, messages)

        for attempt in range(1, retries + 1):
            try:
                return cls._parse_json(last_content)
            except ValueError as e:
                await cls._emit(events, emit, {
                    "type": "retry", "stage": stage,
                    "attempt": attempt, "reason": str(e),
                }, log=log)
                if attempt == retries:
                    raise ValueError(
                        "LLM не вернула валидный JSON за "
                        + str(retries) + " попыток: " + str(e)
                    )
                messages = [
                    *messages,
                    {"role": "assistant", "content": last_content},
                    {
                        "role": "user",
                        "content": (
                            "Твой предыдущий ответ не является валидным JSON. "
                            "Верни ТОЛЬКО валидный JSON-объект, начни с { и закончи }. "
                            "Без markdown, без текста вне JSON."
                        ),
                    },
                ]
                last_content = await cls._chat(provider, messages)

        raise ValueError("Unreachable")  # pragma: no cover

    # ------------------------------------------------------------------ #
    # run load / save / create
    # ------------------------------------------------------------------ #
    @classmethod
    async def _create_run(
        cls,
        session,
        user_id: int,
        page_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Run:
        """Reuse a soft-deleted slot if available, otherwise INSERT."""
        now = datetime.now()
        empty_state = json.dumps(EditState().to_dict(), ensure_ascii=False)

        subq = (
            select(Run.id)
            .where(Run.is_delete == 1, Run.agent == AGENT_NAME)
            .order_by(Run.updated_at.asc())
            .limit(1)
            .scalar_subquery()
        )
        stmt = (
            update(Run)
            .where(Run.id == subq)
            .values(
                is_delete=0,
                user_id=user_id,
                page_id=page_id,
                agent=AGENT_NAME,
                status="brief",
                step=0,
                version=0,
                user_message="",
                block_catalog=None,
                plan=None,
                filled=None,
                effects=None,
                brief=None,
                state_json=empty_state,
                final_html=None,
                message=None,
                error=None,
                created_at=now,
                updated_at=now,
            )
        )
        result = None
        try:
            result = await session.execute(stmt)
            await session.commit()
        except OperationalError as e:
            await session.rollback()
            if log:
                await log.log_warning(
                    target="llm._02_edit",
                    message="slot reuse failed: " + str(e),
                )

        if result is not None and (result.rowcount or 0) > 0:
            row = await session.execute(
                select(Run)
                .where(
                    Run.user_id == user_id,
                    Run.agent == AGENT_NAME,
                    Run.is_delete == 0,
                )
                .order_by(Run.updated_at.desc())
                .limit(1)
            )
            run = row.scalar_one()
            if log:
                await log.log_info(
                    target="llm._02_edit",
                    message="reused slot run_id=" + str(run.id),
                )
            return run

        run = Run(
            user_id=user_id,
            page_id=page_id,
            agent=AGENT_NAME,
            is_delete=0,
            status="brief",
            step=0,
            version=0,
            user_message="",
            state_json=empty_state,
        )
        try:
            session.add(run)
            await session.commit()
            await session.refresh(run)
        except OperationalError as e:
            await session.rollback()
            if log:
                await log.log_warning(
                    target="llm._02_edit",
                    message="insert failed (lock?): " + str(e),
                )
            raise RuntimeError(
                "Не удалось создать Run: база занята, попробуйте ещё раз."
            ) from e

        if log:
            await log.log_info(
                target="llm._02_edit",
                message="inserted run_id=" + str(run.id),
            )
        return run

    @classmethod
    async def _load_run(cls, session, run_id: int, user_id: int) -> Run:
        stmt = select(Run).where(
            Run.id == run_id,
            Run.agent == AGENT_NAME,
            Run.is_delete == 0,
        )
        run = (await session.execute(stmt)).scalar_one_or_none()
        if run is None:
            raise ValueError("Run не найден (сервер перезапускался?)")
        if run.user_id != user_id:
            raise PermissionError("Чужой run_id")
        return run

    @classmethod
    async def _save_run(cls, session, run: Run, expected_version: int) -> None:
        stmt = (
            update(Run)
            .where(Run.id == run.id, Run.version == expected_version)
            .values(
                status=run.status,
                step=run.step,
                version=expected_version + 1,
                user_message=run.user_message,
                message=run.message,
                state_json=run.state_json,
                final_html=run.final_html,
                error=run.error,
                page_id=run.page_id,
                updated_at=datetime.now(),
            )
        )
        result = await session.execute(stmt)
        if (result.rowcount or 0) == 0:
            raise RuntimeError("CONFLICT")
        await session.commit()

    # ------------------------------------------------------------------ #
    # messages
    # ------------------------------------------------------------------ #
    @classmethod
    def _request_messages(
        cls,
        state: EditState,
        system_prompt: str,
        user_content: str,
    ) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
        ]
        for msg in state.history:
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        if user_content and user_content.strip():
            messages.append({"role": "user", "content": user_content})
        return messages

    @classmethod
    def _restore_history_from_request(
        cls,
        state: EditState,
        request: CoreEngineLibLlmAgentsEditRequest,
    ) -> None:
        """Восстановить state.history из PageChat (request.history)."""
        existing = {(m.get("role"), m.get("content")) for m in state.history}

        for msg in (request.history or []):
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                key = (role, content)
                if key not in existing:
                    state.history.append({"role": role, "content": content})
                    existing.add(key)

        user_prompt = (request.prompt or "").strip()
        if user_prompt and ("user", user_prompt) not in existing:
            state.history.append({"role": "user", "content": user_prompt})
            existing.add(("user", user_prompt))

    # ------------------------------------------------------------------ #
    # validation
    # ------------------------------------------------------------------ #
    @classmethod
    def _validate_html(cls, html: Any) -> str:
        s = (html or "").strip() if isinstance(html, (str, type(None))) else ""
        if len(s) > MAX_HTML_LEN:
            raise ValueError(
                "html слишком большой (" + str(len(s)) + " > " + str(MAX_HTML_LEN) + ")"
            )
        return s

    @classmethod
    def _validate_css(cls, css: Any) -> str:
        s = (css or "").strip() if isinstance(css, (str, type(None))) else ""
        if len(s) > MAX_CSS_LEN:
            raise ValueError(
                "css слишком большой (" + str(len(s)) + " > " + str(MAX_CSS_LEN) + ")"
            )
        return s

    @classmethod
    def _validate_svg(cls, html: Any) -> str:
        s = (html or "").strip() if isinstance(html, (str, type(None))) else ""
        if len(s) > MAX_SVG_LEN:
            raise ValueError(
                "svg слишком большой (" + str(len(s)) + " > " + str(MAX_SVG_LEN) + ")"
            )
        return s

    # ------------------------------------------------------------------ #
    # CSS safety-net: drop global-class selectors
    # ------------------------------------------------------------------ #
    @classmethod
    def _reject_global_class_selectors(
        cls, css: str, state: EditState
    ) -> str:
        """Filter out CSS rules whose selector would hit MULTIPLE elements.

        The prompt forbids using element classes (`.footer__name`) because
        a class is shared by every element with that class — editing one
        selected element would restyle all of them. LLMs still occasionally
        ignore that rule, so this method is a safety net: it keeps only
        rules whose selector references an `#id` or a `[data-selected-id]`
        marker (the unique attribute added by selection.js). Any other
        top-level rule (global class, tag, `body`, `*`) is dropped.

        `@keyframes` / `@media` / `@supports` blocks are kept verbatim —
        they're structural, not selector-level.

        If every rule is dropped, we raise so the user sees a clear error
        rather than a silent no-op or a broken page.
        """
        marker = (state.selector or "").strip()
        marker_attr_dq = f'[data-selected-id="{marker}"]' if marker else None
        marker_attr_sq = f"[data-selected-id='{marker}']" if marker else None

        parts = re.split(r"(?<=\})\s*", css)
        kept: List[str] = []
        for chunk in parts:
            chunk = chunk.strip()
            if not chunk:
                continue
            head = chunk.split("{", 1)[0].strip()
            if head.startswith("@"):
                kept.append(chunk)
                continue
            is_unique = (
                "#" in head
                or (marker_attr_dq is not None and marker_attr_dq in head)
                or (marker_attr_sq is not None and marker_attr_sq in head)
            )
            if is_unique:
                kept.append(chunk)

        if not kept:
            raise ValueError(
                "Модель вернула CSS с глобальными селекторами (классы / "
                "теги) вместо уникального селектора элемента. "
                "Попробуйте переформулировать запрос."
            )
        return "\n\n".join(kept)

    # ------------------------------------------------------------------ #
    # atomic stages (one LLM call each)
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_brief(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsEditRequest,
        state: EditState,
        events: List[dict],
        emit: EmitFn,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        await cls._emit(events, emit, {
            "type": "step", "stage": "brief",
            "message": "Уточняю, что менять...",
        }, log=log)

        sys_prompt = CoreEngineLibLlmAgentsEditPrompt.build_brief()

        cls._restore_history_from_request(state, request)

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": sys_prompt},
        ]
        for msg in state.history:
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

        content = await cls._chat(provider, messages)

        try:
            data = cls._parse_json(content)
        except ValueError:
            question = content.strip() if "?" in content else None
            state.history.append({"role": "assistant", "content": content})
            await cls._emit(events, emit, {
                "type": "warning", "stage": "brief",
                "message": "LLM вернула не-JSON.",
            }, log=log)
            return {
                "next_action": "brief",
                "question": question,
                "ready": False,
                "state": state,
            }

        ready = bool(data.get("ready", False))
        question_text = (data.get("question") or "").strip()

        if question_text:
            state.history.append({"role": "assistant", "content": question_text})
        elif ready:
            state.history.append({"role": "assistant", "content": "Готово."})
        else:
            state.history.append({"role": "assistant", "content": content})

        if ready:
            state.brief_ready = True

        await cls._emit(events, emit, {
            "type": "ready" if ready else "question",
            "stage": "brief",
            "ready": ready,
            "question": question_text or None,
        }, log=log)

        return {
            "next_action": "brief",
            "question": question_text or None,
            "ready": ready,
            "state": state,
        }

    @classmethod
    async def _stage_analysis(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsEditRequest,
        state: EditState,
        events: List[dict],
        emit: EmitFn,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        await cls._emit(events, emit, {
            "type": "step", "stage": "analysis",
            "message": "Определяю, что менять...",
        }, log=log)

        user_prompt = (request.prompt or "").strip() or _FALLBACK_USER_PROMPT
        sys_prompt = CoreEngineLibLlmAgentsEditPrompt.build_analysis(
            user_prompt=user_prompt,
            selector=state.selector,
            tag=state.tag,
            classes=state.classes,
            outer_html=state.outer_html,
            current_html=state.current_html,
            current_css=state.current_css,
            source=state.source,
            effect_id=state.effect_id,
            effect_css=state.effect_css,
        )

        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ]

        data = await cls._chat_json_with_retry(
            provider, messages, stage="analysis",
            events=events, emit=emit, log=log,
        )

        mode = str(data.get("mode", "")).strip().lower()
        if mode not in VALID_MODES:
            mode = "mixed"
        reason = (data.get("reason") or "").strip()

        state.set_mode(mode)
        state.reason = reason
        state.analysis_done = True

        await cls._emit(events, emit, {
            "type": "analysis", "stage": "analysis",
            "mode": mode, "reason": reason,
        }, log=log)

        return {"next_action": "analysis", "mode": mode, "state": state}

    @classmethod
    async def _stage_patch(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsEditRequest,
        state: EditState,
        events: List[dict],
        emit: EmitFn,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        await cls._emit(events, emit, {
            "type": "step", "stage": "patch",
            "message": "Готовлю правку...",
        }, log=log)

        user_prompt = (request.prompt or "").strip() or _FALLBACK_USER_PROMPT
        sys_prompt = CoreEngineLibLlmAgentsEditPrompt.build_patch(
            user_prompt=user_prompt,
            mode=state.mode,
            selector=state.selector,
            tag=state.tag,
            classes=state.classes,
            outer_html=state.outer_html,
            current_html=state.current_html,
            current_css=state.current_css,
            source=state.source,
            effect_id=state.effect_id,
            effect_css=state.effect_css,
            existing_effect_ids=request.existing_effect_ids or [],
        )

        messages = [
            {"role": "system", "content": sys_prompt},
        ]
        # The current message may be a terse reply to a clarifying
        # question («да»). Without the preceding turns the model has no
        # idea WHAT to change and answers with empty html/css.
        for m in (request.history or [])[-6:]:
            role = m.get("role")
            content = (m.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_prompt})

        data = await cls._chat_json_with_retry(
            provider, messages, stage="patch",
            events=events, emit=emit, log=log,
        )

        # ---- source="panel": правим CSS эффекта ----
        if state.source == SOURCE_PANEL:
            new_css = cls._validate_css(data.get("css"))
            if not new_css:
                raise ValueError("Модель вернула пустой CSS для эффекта")

            state.css_patch = new_css
            state.after_html = ""
            state.patch_done = True

            new_id = (data.get("new_id") or "").strip() or None
            new_label = (data.get("new_label") or "").strip() or None
            if new_id == state.effect_id:
                new_id = None
            if new_id and new_label is None:
                new_label = new_id

            await cls._emit(events, emit, {
                "type": "section_applied", "stage": "patch",
                "name": state.effect_id,
            }, log=log)

            return {
                "next_action": "patch",
                "css": new_css,
                "effect_id": state.effect_id,
                "new_id": new_id,
                "new_label": new_label,
                "state": state,
            }

        # ---- source="chat": правим выделенный элемент ----
        selector = (data.get("selector") or state.selector).strip() or state.selector
        html_raw = data.get("html")
        css_raw = data.get("css")

        if state.mode == MODE_CSS:
            new_html = ""
            new_css = cls._validate_css(css_raw)
            if not new_css:
                raise ValueError("Модель вернула пустой CSS")
            new_css = cls._reject_global_class_selectors(new_css, state)
        elif state.mode == MODE_HTML or state.mode == MODE_TEXT:
            new_html = cls._validate_html(html_raw)
            if not new_html:
                raise ValueError("Модель вернула пустой HTML")
            new_css = ""
        elif state.mode == MODE_SVG:
            new_html = cls._validate_svg(html_raw)
            if not new_html:
                raise ValueError("Модель вернула пустой SVG/HTML")
            new_css = cls._validate_css(css_raw)
            if new_css:
                new_css = cls._reject_global_class_selectors(new_css, state)
        else:  # MODE_MIXED
            new_html = cls._validate_html(html_raw)
            new_css = cls._validate_css(css_raw)
            if new_css:
                new_css = cls._reject_global_class_selectors(new_css, state)

            if not new_html and not new_css:
                # A terse reply like «да» gives the model nothing to
                # act on. Ask once more with an explicit instruction
                # built from the whole dialog instead of failing.
                retry_messages = [
                    *messages,
                    {
                        "role": "user",
                        "content": (
                            "Ты вернул пустые html и css — правка не "
                            "применена. Выделен элемент "
                            f"`{state.selector}`. Задача из диалога — "
                            "исправить его. Что именно нужно сделать с "
                            "этим элементом? Верни JSON с непустым "
                            "`html` (полный внешний HTML элемента) и/или "
                            "`css` (только правила для этого "
                            "элемента). Только JSON."
                        ),
                    },
                ]
                data = await cls._chat_json_with_retry(
                    provider, retry_messages, stage="patch_retry",
                    events=events, emit=emit, log=log,
                )
                new_html = cls._validate_html(data.get("html"))
                new_css = cls._validate_css(data.get("css"))
                if new_css:
                    new_css = cls._reject_global_class_selectors(new_css, state)
                selector = (
                    (data.get("selector") or selector or state.selector)
                ).strip() or state.selector
                if not new_html and not new_css:
                    raise ValueError(
                        "Модель вернула пустые html и css — попробуйте "
                        "сформулировать правку иначе."
                    )

        if not state.before_html:
            state.before_html = state.outer_html

        state.after_html = new_html
        state.css_patch = new_css
        state.patch_done = True

        await cls._emit(events, emit, {
            "type": "section_applied", "stage": "patch",
            "name": selector,
        }, log=log)

        return {
            "next_action": "patch",
            "selector": selector,
            "html": new_html,
            "css": new_css,
            "state": state,
        }

    # ------------------------------------------------------------------ #
    # dispatcher
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_next(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsEditRequest,
        state: EditState,
        events: List[dict],
        emit: EmitFn,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        if not state.brief_ready:
            return await cls._stage_brief(
                provider, request, state, events, emit, log=log,
            )

        if not state.analysis_done:
            return await cls._stage_analysis(
                provider, request, state, events, emit, log=log,
            )

        if not state.patch_done:
            return await cls._stage_patch(
                provider, request, state, events, emit, log=log,
            )

        await cls._emit(events, emit, {"type": "done", "stage": "done"}, log=log)
        return {"next_action": "done", "done": True, "state": state}

    # ------------------------------------------------------------------ #
    # helpers: source / selection
    # ------------------------------------------------------------------ #
    @classmethod
    def _apply_request_to_state(
        cls,
        request: CoreEngineLibLlmAgentsEditRequest,
        state: EditState,
    ) -> None:
        """Заполнить state из request (selection / effect / current_html / current_css)."""
        state.set_source(request.source)

        if request.selection:
            state.set_selection(request.selection)
        if request.current_html is not None:
            state.current_html = request.current_html
        if request.current_css is not None:
            state.current_css = request.current_css

        if state.source == SOURCE_PANEL:
            if request.effect_id:
                state.effect_id = request.effect_id.strip()
            if request.effect_css is not None:
                state.effect_css = request.effect_css
            if request.effect_label:
                state.effect_label = request.effect_label

    # ------------------------------------------------------------------ #
    # main
    # ------------------------------------------------------------------ #
    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsEditRequest,
        user: Optional[dict] = None,
        emit: EmitFn = None,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        """One step per call. Returns a plain dict for the route."""
        log = log or _FALLBACK_LOG

        if request.stage and request.stage != "next":
            raise ValueError(
                "Неизвестный stage: " + str(request.stage) + " (ожидается 'next')"
            )

        user_id = int((user or {}).get("id") or 0)
        if not user_id:
            raise PermissionError("Не авторизован")

        events: List[dict] = []

        async for session in get_db_sqlite():
            # IMPORTANT: create / load the Run FIRST, then run the
            # lazy cleanup. cleanup_old_runs() does an UPDATE on `runs`
            # (soft-delete) and, on SQLite, holds a writer lock until
            # commit. If it runs BEFORE _create_run(), the INSERT can
            # hit "database is locked".
            run = None
            if request.run_id is not None:
                # The client may hold a stale run_id: a run of another
                # agent, a soft-deleted run, or a run from before a
                # server restart. Continuing is impossible — fall back
                # to a fresh run instead of failing the whole request
                # with "Run не найден".
                try:
                    run = await cls._load_run(session, request.run_id, user_id)
                except (ValueError, PermissionError) as e:
                    if log:
                        await log.log_warning(
                            target="llm._02_edit",
                            message=(
                                f"stale run_id={request.run_id} ({e}), "
                                f"starting a new run"
                            ),
                        )
                    run = None

            if run is None:
                run = await cls._create_run(
                    session, user_id,
                    page_id=request.page_id if hasattr(request, "page_id") else None,
                    log=log,
                )

            await cls._maybe_cleanup(log=log)

            expected_version = run.version
            state = EditState.from_dict(json.loads(run.state_json or "{}"))

            # Первый шаг: подтянуть selection / effect / current_html / current_css из request.
            if not state.selector and not state.effect_id:
                cls._apply_request_to_state(request, state)

            # Для source="panel" — effect_id / effect_css обязательны.
            if state.source == SOURCE_PANEL and (not state.effect_id or not state.effect_css):
                return {
                    "run_id": run.id,
                    "next_action": "error",
                    "done": True,
                    "message": "Режим правки эффекта не активен.",
                    "state": state.to_dict(),
                    "events": events,
                }

            # Для source="chat" — selection обязателен.
            if state.source == SOURCE_CHAT and not state.has_selection():
                return {
                    "run_id": run.id,
                    "next_action": "error",
                    "done": True,
                    "message": "Не выделен элемент. Кликните по элементу и повторите.",
                    "state": state.to_dict(),
                    "events": events,
                }

            try:
                result = await cls._stage_next(
                    provider, request, state, events, emit, log=log,
                )
            except Exception as e:
                run.status = "failed"
                run.error = str(e)
                run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
                try:
                    await cls._save_run(session, run, expected_version)
                except Exception:
                    pass
                raise

            new_status = "brief"
            if state.brief_ready:
                new_status = "analysis" if not state.analysis_done else "patch"
                if state.patch_done:
                    new_status = "done"
            if result.get("done"):
                new_status = "done"

            run.status = new_status
            run.step = (run.step or 0) + 1
            run.user_message = request.prompt or run.user_message
            run.message = result.get("message") or result.get("question")
            run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)

            if new_status == "done":
                run.final_html = state.after_html or ""

            await cls._save_run(session, run, expected_version)

            return {
                "run_id": run.id,
                "next_action": result.get("next_action"),
                "done": bool(result.get("done")),
                "question": result.get("question"),
                "ready": result.get("ready"),
                "mode": result.get("mode"),
                "reason": result.get("reason"),
                "selector": result.get("selector"),
                "html": result.get("html"),
                "css": result.get("css"),
                "effect_id": result.get("effect_id"),
                "new_id": result.get("new_id"),
                "new_label": result.get("new_label"),
                "message": result.get("message"),
                "state": state.to_dict(),
                "events": events,
            }

        raise RuntimeError("DB session unavailable")