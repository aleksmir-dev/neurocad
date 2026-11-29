# core/engine/lib/llm/disp/personal.py

"""PersonalMixin — _04_personal runner for the dispatcher.

Bridges the stateful `_04_personal` agent (which itself is stateless:
state lives in request.state) with the Run model (which stores
state in Run.state_json between calls).

Flow
----
_run_personal(provider, user_message, user_id, run_id, page_id, ...):
  - if run_id is None → create a new Run (agent="_04_personal");
  - load PageState from Run.state_json;
  - loop:
      stage = next_stage(state)  # brief → base → effects(×N) → done
      call _04_personal.generate(stage=stage, state=state.to_dict());
      persist result["state"] back to Run.state_json;
      emit step events;
      if stage == "brief" and not ready → return {"type": "question"} + save;
      if stage == "base"     → return {"type": "html"} + emit html_update;
      if stage == "effects"  → emit page_step per section;
      if done → emit html_update + page_css_update → done.
  - save Run (status, step, version).

Stages and their Run.status:
  brief   → Run.status="brief"     (awaiting_answer if question)
  base    → Run.status="base"
  effects → Run.status="effects"
  done    → Run.status="done"

Why one step per call: the WS layer sends one `question`/`page_step`
frame per LLM call, so the client can render partial results while
the next stage is being generated. The Run survives a WS reconnect:
on reconnect _find_active_personal_run_id returns the same Run, and
_run_personal resumes from Run.state_json.
"""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from neurocad.core.models.base import Run
from neurocad.utils.sqlite import get_db_sqlite
from neurocad.utils.log import Log

from ..agents._04_personal.constants import SECTION_NAMES
from ..agents._04_personal.schema import (
    CoreEngineLibLlmAgentsPersonalRequest,
)
from ..agents._04_personal.service import (
    CoreEngineLibLlmAgentsPersonalService,
)
from ..agents._04_personal.state import PageState

AGENT_NAME = "_04_personal"

_FALLBACK_LOG = Log()


class PersonalMixin:
    """Run _04_personal through the dispatcher."""

    # ------------------------------------------------------------------ #
    # public entry point
    # ------------------------------------------------------------------ #
    @classmethod
    async def _run_personal(
        cls,
        *,
        provider: Any,
        user_message: str,
        user_id: Optional[int],
        run_id: Optional[int],
        page_id: Optional[int],
        history: Optional[List[Dict[str, Any]]],
        emit: Optional[Any],
        log: Optional[Log] = None,
        max_steps: int = 20,
    ) -> Dict[str, Any]:
        """Run _04_personal one or more steps. Returns the dispatcher dict."""
        log = log or _FALLBACK_LOG
        history = history or []

        async for session in get_db_sqlite():
            # 1. Load or create Run
            if run_id is None:
                run = await cls._create_run(
                    session, user_id=user_id, page_id=page_id, log=log,
                )
            else:
                run = await cls._load_run(session, run_id, user_id)

            state = PageState.from_dict(
                json.loads(run.state_json) if run.state_json else None
            )

            # 2. First step: inject history into state if empty
            if not state.history:
                state.history = [
                    {"role": m.get("role"), "content": m.get("content")}
                    for m in history
                    if m.get("role") in ("user", "assistant") and m.get("content")
                ]

            # 3. Loop through stages
            step_count = 0
            while step_count < max_steps:
                step_count += 1
                stage = cls._next_stage(state)

                if stage == "done":
                    break

                req = CoreEngineLibLlmAgentsPersonalRequest(
                    prompt=user_message if step_count == 1 else "",
                    stage=stage,
                    state=state.to_dict(),
                    # The whole dialog goes with every step so a terse
                    # reply («да») still carries the original intent.
                    history=list(history or []),
                )

                try:
                    result = await CoreEngineLibLlmAgentsPersonalService.generate(
                        provider=provider, request=req, user=None,
                    )
                except Exception as e:
                    run.status = "failed"
                    run.error = str(e)
                    run.state_json = json.dumps(state.to_dict())
                    await cls._save_run(session, run, run.version)
                    return {"type": "error", "message": f"Ошибка генерации: {e}", "run_id": run.id}

                # Update state from result
                if result.get("state"):
                    state = PageState.from_dict(result["state"])

                # Persist after each stage
                run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
                run.step = (run.step or 0) + 1
                run.status = cls._status_for_stage(stage, state)

                if stage == "brief":
                    await cls._save_run(session, run, run.version)
                    if result.get("question"):
                        if emit:
                            await emit({"type": "step", "step": "brief", "message": result["question"]})
                        return {
                            "type": "question",
                            "message": result["question"],
                            "hypothesis": "personal",
                            "run_id": run.id,
                        }
                    if not result.get("ready"):
                        return {"type": "error", "message": "brief: no question, not ready", "run_id": run.id}
                    continue

                if stage == "base":
                    await cls._save_run(session, run, run.version)
                    return {
                        "type": "html",
                        "html": result.get("html") or "",
                        "css": result.get("css") or "",
                        "run_id": run.id,
                    }

                if stage == "effects":
                    # One effects stage per section.
                    # PageState has no next_effects_section() helper —
                    # derive the first section with no CSS yet. If the
                    # agent already picked one (result["section"]),
                    # prefer that.
                    missing = [
                        n for n in SECTION_NAMES
                        if not state.css_by_section.get(n)
                    ]
                    target = result.get("section") or (missing[0] if missing else None)
                    if emit and result.get("html"):
                        await emit({
                            "type": "page_step",
                            "run_id": run.id,
                            "next_action": "effects",
                            "section_name": target,
                            "section_order": SECTION_NAMES.index(target) + 1 if target in SECTION_NAMES else 0,
                            "html": result.get("html") or "",
                            "css": result.get("css") or "",
                            "done": False,
                        })
                    await cls._save_run(session, run, run.version)
                    continue

            # 4. Done — final HTML + CSS
            final_html = state.html
            final_css = "\n\n".join(
                state.css_by_section.get(name, "") for name in SECTION_NAMES
            )
            run.status = "done"
            run.final_html = final_html
            run.state_json = json.dumps(state.to_dict(), ensure_ascii=False)
            await cls._save_run(session, run, run.version)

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

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _next_stage(state: PageState) -> str:
        """brief → base → effects(×N) → done."""
        if not state.history:
            return "brief"
        # brief is done when color_hint is set (ready=True)
        if state.color_hint is None:
            return "brief"
        if not state.html:
            return "base"
        missing = [n for n in SECTION_NAMES if not state.css_by_section.get(n)]
        if missing:
            return "effects"
        return "done"

    @staticmethod
    def _status_for_stage(stage: str, state: PageState) -> str:
        if stage == "brief":
            return "awaiting_answer" if state.color_hint is None else "brief"
        if stage == "base":
            return "base"
        if stage == "effects":
            return "effects"
        return "done"

    # ------------------------------------------------------------------ #
    # Run helpers
    # ------------------------------------------------------------------ #
    @classmethod
    async def _create_run(
        cls,
        session,
        *,
        user_id: Optional[int],
        page_id: Optional[int],
        log: Optional[Log] = None,
    ) -> Run:
        """Create a new Run for _04_personal."""
        now = datetime.now()
        empty_state = json.dumps(PageState().to_dict(), ensure_ascii=False)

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
                    target="llm.disp.personal",
                    message=f"insert failed: {e}",
                )
            raise RuntimeError("DB busy, try again") from e
        return run

    @classmethod
    async def _load_run(
        cls,
        session,
        run_id: int,
        user_id: Optional[int],
    ) -> Run:
        stmt = select(Run).where(
            Run.id == run_id,
            Run.agent == AGENT_NAME,
            Run.is_delete == 0,
        )
        run = (await session.execute(stmt)).scalar_one_or_none()
        if run is None:
            raise ValueError("Run не найден")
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