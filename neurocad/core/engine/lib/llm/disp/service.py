# core/engine/lib/llm/disp/service.py

"""Dispatcher: decides which agent handles the request.

Router flow
-----------
- If `run_id` is present, this is a continuation of an active
  `_05_create` / `_04_personal` / `_02_edit` / `_06_doc` / `_07_base` /
  `_08_article` / `_09_update` run — skip the router.
- Otherwise ask the router. It returns either:
    * {"question": "...", "hypothesis": "..."} — ask the user,
    * {"agent": "none" | "personal" | "create" | "edit" | "doc" |
                "base" | "article" | "update"} — dispatch.

Mixins (MRO):
  RunsMixin      — _find_active_* + cleanup_* (runs.py).
  PersonalMixin  — _run_personal (personal.py).
  PagesMixin     — _run_create / _run_edit / _run_doc / _run_base /
                   _run_article / _run_update (pages.py).
"""

from typing import Any, Dict, List, Optional

from sqlalchemy import select

from neurocad.core.models.base import Run
from neurocad.utils.sqlite import get_db_sqlite
from neurocad.utils.log import Log

from ..agents._01_router.service import CoreEngineLibLlmAgentsRouterService
from ..agents._03_none.service import CoreEngineLibLlmAgentsNoneService
# NOTE: _04_personal / _05_create / _02_edit / _06_doc / _07_base /
# _08_article / _09_update импортируются локально внутри методов
# (в personal.py / pages.py), чтобы избежать циклического импорта
# (disp ⇄ agents).

from .runs import RunsMixin
from .personal import PersonalMixin
from .pages import PagesMixin

_FALLBACK_LOG = Log()


class CoreEngineLibLlmDispService(
    RunsMixin,
    PersonalMixin,
    PagesMixin,
):
    """Dispatcher for chat agents."""

    # ============================================
    # MAIN ENTRY
    # ============================================

    @classmethod
    async def handle_request(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int] = None,
        run_id: Optional[int] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        selection: Optional[Dict[str, Any]] = None,
        current_html: Optional[str] = None,
        current_css: Optional[str] = None,
        page_id: Optional[int] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        """Route a chat message to the right agent."""
        log = log or _FALLBACK_LOG

        # 0. Continuation of an active run — skip router.
        if run_id is not None:
            agent = await cls._get_run_agent(run_id, log=log)
            if agent is None:
                # The run vanished (deleted / DB reset / server
                # restart). Fall through to a fresh request instead of
                # continuing a non-existent run.
                await log.log_warning(
                    target="llm.disp",
                    message=f"run_id={run_id} not found, starting fresh",
                )
                run_id = None

            if agent == "_04_personal":
                return await cls._run_personal(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    history=history,
                    emit=emit,
                    log=log,
                )
            if agent == "_02_edit":
                return await cls._run_edit(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    selection=selection,
                    current_html=current_html,
                    emit=emit,
                    log=log,
                    history=history,
                )
            if agent == "_06_doc":
                return await cls._run_doc(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    emit=emit,
                    log=log,
                    history=history,
                )
            if agent == "_07_base":
                return await cls._run_base(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    emit=emit,
                    log=log,
                    history=history,
                )
            if agent == "_08_article":
                return await cls._run_article(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    emit=emit,
                    log=log,
                    history=history,
                )
            if agent == "_09_update":
                return await cls._run_update(
                    provider=provider,
                    user_message=user_message,
                    user_id=user_id,
                    run_id=run_id,
                    page_id=page_id,
                    current_html=current_html,
                    current_css=current_css,
                    emit=emit,
                    log=log,
                    history=history,
                )
            return await cls._run_create(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=run_id,
                page_id=page_id,
                emit=emit,
                log=log,
                history=history,
            )

        # 1. Ask the router.
        try:
            router_result = await CoreEngineLibLlmAgentsRouterService.route(
                provider=provider,
                user_message=user_message,
                selection=selection,
                current_html=current_html,
                history=history,
                run_id=run_id,
                emit=emit,
            )
        except Exception as e:
            await log.log_error(
                target="llm.disp",
                message=f"router failed: {e}",
            )
            return {"type": "error", "message": f"Ошибка роутера: {e}"}

        # 2. Router wants to ask a question (with a hypothesis).
        if router_result.get("question"):
            return {
                "type": "question",
                "message": router_result["question"],
                "hypothesis": router_result.get("hypothesis"),
            }

        # 3. Router picked an agent.
        agent_name = router_result.get("agent")

        if agent_name == "none":
            result = await CoreEngineLibLlmAgentsNoneService.generate()
            return {"type": "message", "message": result["message"]}

        if agent_name == "personal":
            active_run_id = await cls._find_active_personal_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_personal(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                history=history,
                emit=emit,
                log=log,
            )

        if agent_name == "create":
            active_run_id = await cls._find_active_create_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_create(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                emit=emit,
                log=log,
                history=history,
            )

        if agent_name == "edit":
            active_run_id = await cls._find_active_edit_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_edit(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                selection=selection,
                current_html=current_html,
                emit=emit,
                log=log,
                history=history,
            )

        if agent_name == "doc":
            active_run_id = await cls._find_active_doc_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_doc(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                emit=emit,
                log=log,
                history=history,
            )

        if agent_name == "base":
            active_run_id = await cls._find_active_base_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_base(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                emit=emit,
                log=log,
                history=history,
            )

        if agent_name == "article":
            active_run_id = await cls._find_active_article_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_article(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                emit=emit,
                log=log,
                history=history,
            )

        if agent_name == "update":
            active_run_id = await cls._find_active_update_run_id(
                page_id=page_id, user_id=user_id, log=log,
            )
            return await cls._run_update(
                provider=provider,
                user_message=user_message,
                user_id=user_id,
                run_id=active_run_id,
                page_id=page_id,
                current_html=current_html,
                current_css=current_css,
                emit=emit,
                log=log,
                history=history,
            )

        return {"type": "error", "message": f"Неизвестный агент: {agent_name}"}

    # ============================================
    # Helpers: active Run / agent
    # ============================================

    @classmethod
    async def _get_run_agent(
        cls,
        run_id: int,
        log: Optional[Log] = None,
    ) -> Optional[str]:
        """Return Run.agent for run_id (or None)."""
        try:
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
                # A Run that already finished cannot be continued.
                if run.status in ("done", "cancelled", "failed"):
                    return None
                return run.agent
        except Exception as e:
            if log:
                await log.log_warning(
                    target="llm.disp",
                    message=f"_get_run_agent failed: {e}",
                )
            return None

    # ============================================
    # Run helpers for FX (effect_edit / effect_rename / create_effect)
    # ============================================

    @classmethod
    async def update_run_status(
        cls,
        run_id: int,
        status: str,
        step: Optional[int] = None,
        message: Optional[str] = None,
        error: Optional[str] = None,
    ) -> bool:
        """Update Run.status / step / message / error.

        Used by fx.py (effect flows) — they don't create Runs via
        the agent-specific _create_run / _load_run / _save_run
        helpers; they rely on the endpoint having created a Run
        before calling them, and this helper to mark progress.
        Returns True on success, False if the Run was not found.
        """
        try:
            from datetime import datetime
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
                    return False
                run.status = status
                if step is not None:
                    run.step = step
                if message is not None:
                    run.message = message
                if error is not None:
                    run.error = error
                run.updated_at = datetime.now()
                await session.commit()
                return True
        except Exception:
            return False
        return False

    @classmethod
    async def set_run_final(
        cls,
        run_id: int,
        final_html: str,
        message: Optional[str] = None,
    ) -> bool:
        """Save Run.final_html and mark the Run as done.

        Used by fx.py after the effect agent returns. `final_html`
        is the new effect CSS (or "" for create_effect, which has
        no html). Returns True on success, False if not found.
        """
        try:
            from datetime import datetime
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
                    return False
                run.final_html = final_html
                run.status = "done"
                if message is not None:
                    run.message = message
                run.updated_at = datetime.now()
                await session.commit()
                return True
        except Exception:
            return False
        return False