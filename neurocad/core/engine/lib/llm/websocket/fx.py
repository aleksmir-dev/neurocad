# core/engine/lib/llm/websocket/fx.py

"""FxMixin — direct effect flows (edit / rename / create).

Three public methods, one per WS request type:

  _run_effect_edit     — type: "effect_edit"   → agent _52_effect_edit
  _run_effect_rename   — type: "effect_rename" → agent _53_effect_rename
  _run_create_effect   — type: "create_effect" → agent _51_effect

Every method:
  1. _check_balance() — tokens + free guard (llm_allowed).
  2. Runs the new stateless agent (generate(provider, request, user,
     emit, log) → Response).
  3. _charge_tokens() — tokens -= provider.tokens_used.
  4. Sends the corresponding WS frame:
       effect_edit   → css_update
       effect_rename → css_update (new_label / new_media)
       create_effect → effect_draft
  5. Clears the cancel event.

The new agents are stateless: they do NOT use Run.state_json, they
do NOT create Runs. The run_id is used only for run bookkeeping
(status update + set_run_final), not for state persistence.
"""

import traceback
from typing import Any, Dict, List, Optional

from fastapi import WebSocket

from neurocad.core.engine.lib.llm.agents._51_effect.schema import (
    CoreEngineLibLlmAgentsEffectRequest,
)
from neurocad.core.engine.lib.llm.agents._51_effect.service import (
    CoreEngineLibLlmAgentsEffectService,
)
from neurocad.core.engine.lib.llm.agents._52_effect_edit.schema import (
    CoreEngineLibLlmAgentsEffectEditRequest,
)
from neurocad.core.engine.lib.llm.agents._52_effect_edit.service import (
    CoreEngineLibLlmAgentsEffectEditService,
)
from neurocad.core.engine.lib.llm.agents._53_effect_rename.schema import (
    CoreEngineLibLlmAgentsEffectRenameRequest,
)
from neurocad.core.engine.lib.llm.agents._53_effect_rename.service import (
    CoreEngineLibLlmAgentsEffectRenameService,
)


class FxMixin:
    """Effect flows (edit / rename / create) for the WS chat."""

    # ============================================
    # TYPE: effect_edit
    # ============================================

    async def _run_effect_edit(
        self,
        websocket: WebSocket,
        page_id: int,
        run_id: int,
        user_message: str,
        effect_id: str,
        effect_css: str,
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        """Run the _52_effect_edit agent directly."""
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        # ---- BALANCE GUARD ----
        bal = await self._check_balance(websocket, run_id)
        if bal is None:
            return

        cancel_event = self._get_cancel_event(run_id)

        log = getattr(websocket.app.state, "log", None)
        provider = await self._get_provider(log=log)

        async def _emit(msg: dict) -> None:
            await self._safe_send(websocket, msg)

        try:
            await CoreEngineLibLlmDispService.update_run_status(
                run_id,
                status="filling",
                step=1,
                message="Готовлю правку эффекта...",
            )

            request = CoreEngineLibLlmAgentsEffectEditRequest(
                message=user_message,
                effect_id=effect_id,
                effect_css=effect_css,
                effect_label=effect_label,
                existing_effect_ids=existing_effect_ids or [],
            )

            resp = await CoreEngineLibLlmAgentsEffectEditService.generate(
                provider=provider,
                request=request,
                user=None,
                emit=_emit,
                log=log,
            )

            if cancel_event.is_set():
                await self._finish_cancelled(websocket, run_id)
                return

            # ---- CHARGE TOKENS ----
            await self._charge_tokens(websocket, provider)

            if not resp.success or resp.data is None:
                await self._finish_error(
                    websocket,
                    run_id,
                    resp.error or "Не удалось изменить эффект",
                )
                return

            data = resp.data
            message = data.message or "Готово."
            css = data.css or ""
            result_effect_id = data.effect_id or effect_id
            new_id = data.new_id
            new_label = data.new_label

            try:
                await CoreEngineLibWordLlmService.save_chat_message(
                    page_id=page_id,
                    role="assistant",
                    content=message,
                    run_id=run_id,
                )
            except Exception as e:
                await self._log(
                    websocket,
                    "warning",
                    f"[ws] save assistant msg failed: {e}",
                )

            try:
                await CoreEngineLibLlmDispService.set_run_final(
                    run_id,
                    css if css else "",
                    message=message,
                )
            except Exception:
                pass

            if css and result_effect_id:
                payload: Dict[str, Any] = {
                    "type": "css_update",
                    "effect_id": result_effect_id,
                    "css": css,
                    "new_id": new_id,
                    "new_label": new_label,
                }
                await self._safe_send(websocket, payload)

            if message:
                await self._safe_send(
                    websocket,
                    {"type": "assistant_message", "content": message},
                )

            await self._safe_send(
                websocket,
                {"type": "done", "run_id": run_id},
            )

        except Exception as e:
            await self._log(
                websocket,
                "error",
                f"[run-effect-edit] run {run_id} crashed: {e}\n"
                f"{traceback.format_exc()}",
            )
            await self._finish_error(
                websocket,
                run_id,
                f"Внутренняя ошибка: {e}",
            )

        finally:
            self._clear_cancel_event(run_id)

    # ============================================
    # TYPE: effect_rename
    # ============================================

    async def _run_effect_rename(
        self,
        websocket: WebSocket,
        page_id: int,
        run_id: int,
        user_message: str,
        effect_id: str,
        effect_css: str,
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        """Run the _53_effect_rename agent directly."""
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        # ---- BALANCE GUARD ----
        bal = await self._check_balance(websocket, run_id)
        if bal is None:
            return

        cancel_event = self._get_cancel_event(run_id)

        log = getattr(websocket.app.state, "log", None)
        provider = await self._get_provider(log=log)

        async def _emit(msg: dict) -> None:
            await self._safe_send(websocket, msg)

        try:
            await CoreEngineLibLlmDispService.update_run_status(
                run_id,
                status="filling",
                step=1,
                message="Придумываю новое название...",
            )

            request = CoreEngineLibLlmAgentsEffectRenameRequest(
                message=user_message,
                effect_id=effect_id,
                effect_css=effect_css,
                effect_label=effect_label,
                existing_effect_ids=existing_effect_ids or [],
            )

            resp = await CoreEngineLibLlmAgentsEffectRenameService.generate(
                provider=provider,
                request=request,
                user=None,
                emit=_emit,
                log=log,
            )

            if cancel_event.is_set():
                await self._finish_cancelled(websocket, run_id)
                return

            # ---- CHARGE TOKENS ----
            await self._charge_tokens(websocket, provider)

            if not resp.success or resp.data is None:
                await self._finish_error(
                    websocket,
                    run_id,
                    resp.error or "Не удалось переименовать эффект",
                )
                return

            data = resp.data
            message = data.message or "Готово."
            css = data.css or ""
            result_effect_id = data.effect_id or effect_id
            new_label = data.new_label
            new_media = data.new_media

            try:
                await CoreEngineLibWordLlmService.save_chat_message(
                    page_id=page_id,
                    role="assistant",
                    content=message,
                    run_id=run_id,
                )
            except Exception as e:
                await self._log(
                    websocket,
                    "warning",
                    f"[ws] save assistant msg failed: {e}",
                )

            try:
                await CoreEngineLibLlmDispService.set_run_final(
                    run_id,
                    css if css else "",
                    message=message,
                )
            except Exception:
                pass

            if css and result_effect_id:
                payload: Dict[str, Any] = {
                    "type": "css_update",
                    "effect_id": result_effect_id,
                    "css": css,
                    "new_label": new_label,
                    "new_media": new_media,
                }
                await self._safe_send(websocket, payload)

            if message:
                await self._safe_send(
                    websocket,
                    {"type": "assistant_message", "content": message},
                )

            await self._safe_send(
                websocket,
                {"type": "done", "run_id": run_id},
            )

        except Exception as e:
            await self._log(
                websocket,
                "error",
                f"[run-effect-rename] run {run_id} crashed: {e}\n"
                f"{traceback.format_exc()}",
            )
            await self._finish_error(
                websocket,
                run_id,
                f"Внутренняя ошибка: {e}",
            )

        finally:
            self._clear_cancel_event(run_id)

    # ============================================
    # TYPE: create_effect
    # ============================================

    async def _run_create_effect(
        self,
        websocket: WebSocket,
        page_id: int,
        run_id: int,
        user_message: str,
        previous_draft: Optional[Dict[str, Any]] = None,
        existing_effect_ids: Optional[List[str]] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        """Run the _51_effect agent directly."""
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )
        from neurocad.core.engine.lib.word.llm.service import (
            CoreEngineLibWordLlmService,
        )

        # ---- BALANCE GUARD ----
        bal = await self._check_balance(websocket, run_id)
        if bal is None:
            return

        cancel_event = self._get_cancel_event(run_id)

        log = getattr(websocket.app.state, "log", None)
        provider = await self._get_provider(log=log)

        async def _emit(msg: dict) -> None:
            await self._safe_send(websocket, msg)

        try:
            await CoreEngineLibLlmDispService.update_run_status(
                run_id,
                status="filling",
                step=1,
                message="Придумываю эффект...",
            )

            request = CoreEngineLibLlmAgentsEffectRequest(
                message=user_message,
                previous_draft=previous_draft,
                existing_effect_ids=existing_effect_ids or [],
            )

            resp = await CoreEngineLibLlmAgentsEffectService.generate(
                provider=provider,
                request=request,
                user=None,
                emit=_emit,
                log=log,
            )

            if cancel_event.is_set():
                await self._finish_cancelled(websocket, run_id)
                return

            # ---- CHARGE TOKENS ----
            await self._charge_tokens(websocket, provider)

            if not resp.success or resp.data is None:
                await self._finish_error(
                    websocket,
                    run_id,
                    resp.error or "Не удалось сгенерировать эффект",
                )
                return

            data = resp.data
            message = data.message or "Готово."
            draft = data.draft

            try:
                await CoreEngineLibWordLlmService.save_chat_message(
                    page_id=page_id,
                    role="assistant",
                    content=message,
                    run_id=run_id,
                )
            except Exception as e:
                await self._log(
                    websocket,
                    "warning",
                    f"[ws] save assistant msg failed: {e}",
                )

            try:
                await CoreEngineLibLlmDispService.set_run_final(
                    run_id,
                    "",
                    message=message,
                )
            except Exception:
                pass

            if draft is not None:
                await self._safe_send(
                    websocket,
                    {"type": "effect_draft", "draft": draft.model_dump()},
                )

            if message:
                await self._safe_send(
                    websocket,
                    {"type": "assistant_message", "content": message},
                )

            await self._safe_send(
                websocket,
                {"type": "done", "run_id": run_id},
            )

        except Exception as e:
            await self._log(
                websocket,
                "error",
                f"[run-create-effect] run {run_id} crashed: {e}\n"
                f"{traceback.format_exc()}",
            )
            await self._finish_error(
                websocket,
                run_id,
                f"Внутренняя ошибка: {e}",
            )

        finally:
            self._clear_cancel_event(run_id)