# core/engine/lib/llm/disp/pages.py

"""PagesMixin — runners for page-generation agents.

Each _run_* method bridges one agent (lib/llm/agents/_NN_*) with the
Run model. The agent itself is stateless: it accepts a stage-based
request and returns a stage result. This mixin owns the Run:
it creates / loads the Run, feeds state into the agent, persists
the result back into Run.state_json, and returns a dispatcher dict
(the same shape as _run_personal in disp/personal.py).

Wired:
  _run_create    → _05_create  (landing page, stateful loop)
  _run_edit      → _02_edit    (edit selected element, single step)
  _run_doc       → _06_doc     (documentation, stateful loop)
  _run_base      → _07_base    (base template, stateful loop)
  _run_article   → _08_article (article, stateful loop)
  _run_update    → _09_update  (whole-page update, stateful loop)

Stateful agents keep state in Run.state_json; single-step agents
(_02_edit) use Run.state_json only for continuation markers.
"""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from neurocad.core.models.base import Run
from neurocad.utils.sqlite import get_db_sqlite
from neurocad.utils.log import Log


_FALLBACK_LOG = Log()


class PagesMixin:
    """Run methods for page-generation agents (create / edit / doc / base / article / update)."""

    # ================================================================== #
    # GENERIC RUN HELPERS
    # ================================================================== #
    @classmethod
    async def _create_agent_run(
        cls,
        session,
        *,
        agent_name: str,
        user_id: Optional[int],
        page_id: Optional[int],
        empty_state: Dict[str, Any],
        status: str = "brief",
        log: Optional[Log] = None,
    ) -> Run:
        """Create a new Run for a given agent."""
        run = Run(
            user_id=user_id,
            page_id=page_id,
            agent=agent_name,
            is_delete=0,
            status=status,
            step=0,
            version=0,
            user_message="",
            state_json=json.dumps(empty_state, ensure_ascii=False),
        )
        try:
            session.add(run)
            await session.commit()
            await session.refresh(run)
        except OperationalError as e:
            await session.rollback()
            if log:
                await log.log_warning(
                    target="llm.disp.pages",
                    message=f"{agent_name}: insert failed: {e}",
                )
            raise RuntimeError("DB busy, try again") from e
        return run

    @classmethod
    async def _load_agent_run(
        cls,
        session,
        run_id: int,
        agent_name: str,
        user_id: Optional[int] = None,
    ) -> Run:
        stmt = select(Run).where(
            Run.id == run_id,
            Run.agent == agent_name,
            Run.is_delete == 0,
        )
        run = (await session.execute(stmt)).scalar_one_or_none()
        if run is None:
            raise ValueError("Run не найден")
        return run

    @classmethod
    async def _save_agent_run(
        cls, session, run: Run, expected_version: int,
    ) -> None:
        stmt = (
            update(Run)
            .where(Run.id == run.id, Run.version == expected_version)
            .values(
                status=run.status,
                step=run.step,
                version=expected_version + 1,
                user_message=run.user_message,
                state_json=run.state_json,
                final_html=run.final_html,
                error=run.error,
                updated_at=datetime.now(),
            )
        )
        result = await session.execute(stmt)
        if (result.rowcount or 0) == 0:
            raise RuntimeError("CONFLICT")
        await session.commit()

    # ================================================================== #
    # Create (_05_create) — landing page
    # ================================================================== #
    @classmethod
    async def _run_create(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 30,
    ) -> Dict[str, Any]:
        """Run _05_create one or more steps (brief → base → section×N)."""
        from ..agents._05_create.constants import SECTION_NAMES as CREATE_SECTION_NAMES
        from ..agents._05_create.schema import (
            CoreEngineLibLlmAgentsCreateRequest,
        )
        from ..agents._05_create.service import (
            CoreEngineLibLlmAgentsCreateService,
        )
        from ..agents._05_create.state import PageState as CreatePageState

        log = log or _FALLBACK_LOG
        history = history or []
        agent_name = "_05_create"

        async for session in get_db_sqlite():
            if run_id is None:
                run = await cls._create_agent_run(
                    session,
                    agent_name=agent_name,
                    user_id=user_id,
                    page_id=page_id,
                    empty_state=CreatePageState().to_dict(),
                    log=log,
                )
            else:
                run = await cls._load_agent_run(
                    session, run_id, agent_name, user_id,
                )

            state = CreatePageState.from_dict(
                json.loads(run.state_json) if run.state_json else None
            )

            if not state.history:
                state.history = [
                    {"role": m.get("role"), "content": m.get("content")}
                    for m in history
                    if m.get("role") in ("user", "assistant") and m.get("content")
                ]

            step_count = 0
            while step_count < max_steps:
                step_count += 1
                stage = cls._next_stage_create(state)

                if stage == "done":
                    break

                req = CoreEngineLibLlmAgentsCreateRequest(
                    prompt=user_message if step_count == 1 else "",
                    stage=stage,
                    target_section=(
                        state.next_pending_section()
                        if stage == "section"
                        else None
                    ),
                    state=state.to_dict(),
                )

                try:
                    result = await CoreEngineLibLlmAgentsCreateService.generate(
                        provider=provider, request=req, user=None,
                    )
                except Exception as e:
                    run.status = "failed"
                    run.error = str(e)
                    run.state_json = json.dumps(state.to_dict())
                    await cls._save_agent_run(session, run, run.version)
                    return {
                        "type": "error",
                        "message": f"Ошибка генерации: {e}",
                        "run_id": run.id,
                    }

                if result.get("state"):
                    state = CreatePageState.from_dict(result["state"])

                run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
                run.step = (run.step or 0) + 1
                run.status = cls._status_for_create_stage(stage, state)

                if stage == "brief":
                    await cls._save_agent_run(session, run, run.version)
                    if result.get("question"):
                        if emit:
                            await emit({
                                "type": "step",
                                "step": "brief",
                                "message": result["question"],
                            })
                        return {
                            "type": "question",
                            "message": result["question"],
                            "hypothesis": "create",
                            "run_id": run.id,
                        }
                    if not result.get("ready"):
                        return {
                            "type": "error",
                            "message": "brief: no question, not ready",
                            "run_id": run.id,
                        }
                    continue

                if stage == "base":
                    await cls._save_agent_run(session, run, run.version)
                    if emit and result.get("html"):
                        await emit({
                            "type": "html_update",
                            "html": result["html"],
                        })
                        if result.get("css"):
                            await emit({
                                "type": "page_css_update",
                                "css": result["css"],
                            })
                    continue

                if stage == "section":
                    target = result.get("section")
                    if emit and result.get("html"):
                        order = (
                            state.sections.index(target) + 1
                            if target and target in state.sections
                            else 0
                        )
                        await emit({
                            "type": "page_step",
                            "run_id": run.id,
                            "next_action": "section",
                            "section_name": target,
                            "section_order": order,
                            # Total number of sections and the 1-based
                            # index — the chat panel shows «Шаг N/M».
                            "step": order,
                            "total": len(state.sections),
                            "html": result.get("html") or "",
                            "css": result.get("css") or "",
                            "done": state.all_sections_done(),
                        })
                    await cls._save_agent_run(session, run, run.version)
                    continue

            final_html = state.html
            final_css = "\n\n".join(
                state.css_by_section.get(name, "")
                for name in CREATE_SECTION_NAMES
            )
            run.status = "done"
            run.final_html = final_html
            run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
            await cls._save_agent_run(session, run, run.version)

            if emit:
                await emit({"type": "html_update", "html": final_html})
                if final_css:
                    await emit({"type": "page_css_update", "css": final_css})
                await emit({"type": "done", "run_id": run.id})

            return {
                "type": "html",
                "html": final_html,
                "css": final_css,
                "run_id": run.id,
            }

        raise RuntimeError("DB session unavailable")

    @staticmethod
    def _next_stage_create(state) -> str:
        """brief → base → section (loop) → done."""
        if not state.brief_ready:
            return "brief"
        if not state.base_ready:
            return "base"
        if not state.all_sections_done():
            return "section"
        return "done"

    @staticmethod
    def _status_for_create_stage(stage: str, state) -> str:
        if stage == "brief":
            return "awaiting_answer" if not state.brief_ready else "brief"
        if stage == "base":
            return "base"
        if stage == "section":
            return "effects"
        return "done"

    # ================================================================== #
    # Edit (_02_edit) — selected element (single step)
    # ================================================================== #
    @classmethod
    async def _run_edit(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        selection: Optional[Dict[str, Any]],
        current_html: Optional[str],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Run _02_edit (one step per call; loop is in the mixin)."""
        from ..agents._02_edit.schema import (
            CoreEngineLibLlmAgentsEditRequest,
        )
        from ..agents._02_edit.service import (
            CoreEngineLibLlmAgentsEditService,
        )

        log = log or _FALLBACK_LOG
        history = history or []
        agent_name = "_02_edit"

        async for session in get_db_sqlite():
            # _02_edit manages its own Run (reuse soft-deleted slot,
            # _load_run, _save_run, optimistic lock). We only pass
            # user_id and history — the agent creates / loads the
            # Run internally.
            req = CoreEngineLibLlmAgentsEditRequest(
                stage="next",
                prompt=user_message or "",
                run_id=run_id,
                # page_id is required: the agent inserts Run(page_id=...)
                # and runs.page_id is NOT NULL.
                page_id=page_id,
                history=history,
                source="chat",
                selection=selection,
                current_html=current_html,
            )

            try:
                result = await CoreEngineLibLlmAgentsEditService.generate(
                    provider=provider,
                    request=req,
                    user={"id": user_id} if user_id else None,
                    emit=emit,
                    log=log,
                )
            except Exception as e:
                return {
                    "type": "error",
                    "message": f"Ошибка правки: {e}",
                    "run_id": run_id,
                }

            return {
                "type": "edit",
                "run_id": result.get("run_id") or run_id,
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
                "state": result.get("state"),
            }

        raise RuntimeError("DB session unavailable")

    # ================================================================== #
    # Doc (_06_doc) — documentation page
    # ================================================================== #
    @classmethod
    async def _run_doc(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 30,
    ) -> Dict[str, Any]:
        """Run _06_doc one or more steps (brief → base → section×N)."""
        return await cls._run_stateful_agent(
            agent_module="_06_doc",
            agent_class_name="CoreEngineLibLlmAgentsDocService",
            request_class_name="CoreEngineLibLlmAgentsDocRequest",
            state_class_name="PageState",
            section_names_attr="SECTION_NAMES",
            provider=provider,
            user_message=user_message,
            user_id=user_id,
            run_id=run_id,
            page_id=page_id,
            emit=emit,
            log=log,
            history=history,
            max_steps=max_steps,
        )

    # ================================================================== #
    # Base (_07_base) — base template
    # ================================================================== #
    @classmethod
    async def _run_base(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 30,
    ) -> Dict[str, Any]:
        """Run _07_base one or more steps (brief → base → section×N)."""
        return await cls._run_stateful_agent(
            agent_module="_07_base",
            agent_class_name="CoreEngineLibLlmAgentsBaseService",
            request_class_name="CoreEngineLibLlmAgentsBaseRequest",
            state_class_name="PageState",
            section_names_attr="SECTION_NAMES",
            provider=provider,
            user_message=user_message,
            user_id=user_id,
            run_id=run_id,
            page_id=page_id,
            emit=emit,
            log=log,
            history=history,
            max_steps=max_steps,
        )

    # ================================================================== #
    # Article (_08_article) — article
    # ================================================================== #
    @classmethod
    async def _run_article(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 30,
    ) -> Dict[str, Any]:
        """Run _08_article one or more steps (brief → base → section×N)."""
        return await cls._run_stateful_agent(
            agent_module="_08_article",
            agent_class_name="CoreEngineLibLlmAgentsArticleService",
            request_class_name="CoreEngineLibLlmAgentsArticleRequest",
            state_class_name="PageState",
            section_names_attr="SECTION_NAMES",
            provider=provider,
            user_message=user_message,
            user_id=user_id,
            run_id=run_id,
            page_id=page_id,
            emit=emit,
            log=log,
            history=history,
            max_steps=max_steps,
        )

    # ================================================================== #
    # Update (_09_update) — whole-page update
    # ================================================================== #
    @classmethod
    async def _run_update(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        current_html: Optional[str],
        current_css: Optional[str],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 60,
    ) -> Dict[str, Any]:
        """Run _09_update one or more steps (brief → detect → styles →
        effects ×N → content ×N → svg ×N → done)."""
        return await cls._run_stateful_agent(
            agent_module="_09_update",
            agent_class_name="CoreEngineLibLlmAgentsUpdateService",
            request_class_name="CoreEngineLibLlmAgentsUpdateRequest",
            state_class_name="UpdateState",
            section_names_attr=None,  # no SECTION_NAMES in _09_update
            provider=provider,
            user_message=user_message,
            user_id=user_id,
            run_id=run_id,
            page_id=page_id,
            emit=emit,
            log=log,
            history=history,
            max_steps=max_steps,
            current_html=current_html,
            current_css=current_css,
        )

    # ================================================================== #
    # Generic stateful-agent runner
    # ================================================================== #
    @classmethod
    async def _run_stateful_agent(
        cls,
        *,
        agent_module: str,
        agent_class_name: str,
        request_class_name: str,
        state_class_name: str,
        section_names_attr: Optional[str],
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        emit: Optional[Any],
        log: Optional[Log] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 30,
        current_html: Optional[str] = None,
        current_css: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generic loop for a stateful agent (brief → base → section×N → done).

        The agent class is looked up dynamically by module name, so
        each _run_* stays a one-liner and no imports are duplicated.
        """
        import importlib

        log = log or _FALLBACK_LOG
        history = history or []

        try:
            service_mod = importlib.import_module(
                f"neurocad.core.engine.lib.llm.agents.{agent_module}.service"
            )
            schema_mod = importlib.import_module(
                f"neurocad.core.engine.lib.llm.agents.{agent_module}.schema"
            )
            state_mod = importlib.import_module(
                f"neurocad.core.engine.lib.llm.agents.{agent_module}.state"
            )
            constants_mod = importlib.import_module(
                f"neurocad.core.engine.lib.llm.agents.{agent_module}.constants"
            )
        except Exception as e:
            return {
                "type": "error",
                "message": f"Не удалось загрузить агент {agent_module}: {e}",
                "run_id": run_id,
            }

        AgentService = getattr(service_mod, agent_class_name, None)
        AgentRequest = getattr(schema_mod, request_class_name, None)
        AgentState = getattr(state_mod, state_class_name, None)
        if AgentService is None or AgentRequest is None or AgentState is None:
            return {
                "type": "error",
                "message": f"Не найден класс в {agent_module}",
                "run_id": run_id,
            }

        section_names: List[str] = []
        if section_names_attr:
            section_names = list(getattr(constants_mod, section_names_attr, []))

        async for session in get_db_sqlite():
            run = None
            if run_id is not None:
                # A stale run_id (another agent's run, a soft-deleted
                # run, or a run from before a server restart) cannot be
                # continued. Start a fresh run instead of failing the
                # whole request with "Run не найден".
                try:
                    run = await cls._load_agent_run(
                        session, run_id, agent_module, user_id,
                    )
                except (ValueError, PermissionError) as e:
                    if log:
                        await log.log_warning(
                            target="llm.disp.pages",
                            message=(
                                f"{agent_module}: stale run_id={run_id} "
                                f"({e}), starting a new run"
                            ),
                        )
                    run = None

            if run is None:
                run = await cls._create_agent_run(
                    session,
                    agent_name=agent_module,
                    user_id=user_id,
                    page_id=page_id,
                    empty_state=AgentState().to_dict(),
                    log=log,
                )

            state = AgentState.from_dict(
                json.loads(run.state_json) if run.state_json else None
            )

            if not getattr(state, "history", None):
                state.history = [
                    {"role": m.get("role"), "content": m.get("content")}
                    for m in history
                    if m.get("role") in ("user", "assistant") and m.get("content")
                ]

            step_count = 0
            while step_count < max_steps:
                step_count += 1
                stage = cls._next_stage_stateful(state)

                if stage == "done":
                    break

                req_kwargs: Dict[str, Any] = dict(
                    prompt=user_message if step_count == 1 else "",
                    stage=stage,
                    target_section=(
                        state.next_pending_section()
                        if stage == "section"
                        else None
                    ),
                    state=state.to_dict(),
                    # The whole dialog goes with every step: a terse
                    # reply («да») is meaningless without the earlier
                    # turns that the router asked about.
                    history=list(history or []),
                )
                if current_html is not None and step_count == 1:
                    req_kwargs["current_html"] = current_html
                if current_css is not None and step_count == 1:
                    req_kwargs["current_css"] = current_css

                req = AgentRequest(**req_kwargs)

                try:
                    result = await AgentService.generate(
                        provider=provider, request=req, user=None,
                    )
                except Exception as e:
                    run.status = "failed"
                    run.error = str(e)
                    run.state_json = json.dumps(state.to_dict())
                    await cls._save_agent_run(session, run, run.version)
                    return {
                        "type": "error",
                        "message": f"Ошибка генерации: {e}",
                        "run_id": run.id,
                    }

                if result.get("state"):
                    state = AgentState.from_dict(result["state"])

                run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
                run.step = (run.step or 0) + 1
                run.status = cls._status_for_stateful_stage(stage, state)

                if stage == "brief":
                    await cls._save_agent_run(session, run, run.version)
                    if result.get("question"):
                        if emit:
                            await emit({
                                "type": "step",
                                "step": "brief",
                                "message": result["question"],
                            })
                        return {
                            "type": "question",
                            "message": result["question"],
                            "hypothesis": agent_module.lstrip("_").split("_", 1)[1],
                            "run_id": run.id,
                        }
                    if not result.get("ready"):
                        return {
                            "type": "error",
                            "message": "brief: no question, not ready",
                            "run_id": run.id,
                        }
                    continue

                if stage == "base":
                    await cls._save_agent_run(session, run, run.version)
                    if emit and result.get("html"):
                        await emit({
                            "type": "html_update",
                            "html": result["html"],
                        })
                        if result.get("css"):
                            await emit({
                                "type": "page_css_update",
                                "css": result["css"],
                            })
                    continue

                if stage == "section":
                    target = result.get("section")
                    if emit and result.get("html"):
                        order = (
                            state.sections.index(target) + 1
                            if target and target in state.sections
                            else 0
                        )
                        await emit({
                            "type": "page_step",
                            "run_id": run.id,
                            "next_action": "section",
                            "section_name": target,
                            "section_order": order,
                            # Total number of sections and the 1-based
                            # index — the chat panel shows «Шаг N/M».
                            "step": order,
                            "total": len(state.sections),
                            "html": result.get("html") or "",
                            "css": result.get("css") or "",
                            "done": state.all_sections_done(),
                        })
                    await cls._save_agent_run(session, run, run.version)
                    continue

            final_html = state.html
            # `section_names` comes from the agent's SECTION_NAMES
            # constant; agents without one (_09_update) keep their
            # page CSS in a single document keyed by state.sections.
            css_keys = section_names or list(getattr(state, "sections", []) or [])
            if css_keys:
                final_css = "\n\n".join(
                    state.css_by_section.get(name, "")
                    for name in css_keys
                )
            else:
                final_css = ""
            # Agents that keep one global CSS document (_09_update)
            # expose the same chunk under every section key: keep one.
            doc_css = getattr(state, "new_css", "") or ""
            if doc_css.strip() and not css_keys:
                final_css = doc_css
            run.status = "done"
            run.final_html = final_html
            run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
            await cls._save_agent_run(session, run, run.version)

            if emit:
                await emit({"type": "html_update", "html": final_html})
                if final_css:
                    await emit({"type": "page_css_update", "css": final_css})
                await emit({"type": "done", "run_id": run.id})

            return {
                "type": "html",
                "html": final_html,
                "css": final_css,
                "run_id": run.id,
            }

        raise RuntimeError("DB session unavailable")

    @staticmethod
    def _next_stage_stateful(state) -> str:
        """brief → base → section (loop) → done."""
        if not getattr(state, "brief_ready", False):
            return "brief"
        if not getattr(state, "base_ready", False):
            return "base"
        if not state.all_sections_done():
            return "section"
        return "done"

    @staticmethod
    def _status_for_stateful_stage(stage: str, state) -> str:
        if stage == "brief":
            return "awaiting_answer" if not getattr(state, "brief_ready", False) else "brief"
        if stage == "base":
            return "base"
        if stage == "section":
            return "effects"
        return "done"