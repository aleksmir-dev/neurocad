# core/engine/lib/llm/disp/runs.py

"""RunsMixin — active-run lookup + lazy cleanup for the dispatcher.

Used by CoreEngineLibLlmDispService (disp/service.py):
  - _find_active_*_run_id(agent, page_id, user_id, log) — find the last
    active Run for an agent, so a continuation re-uses it instead of
    creating a new one.
  - cleanup_if_due(ttl_hours, interval_hours, log) — run
    cleanup_old_runs at most once per `interval_hours` (process-wide).
  - cleanup_old_runs(ttl_hours, log) — soft-delete (is_delete=1) old
    finished runs (done / cancelled / failed). Active runs are never
    touched — a user might still continue them.

A Run is "active" if status is in _ACTIVE_STATUSES. Statuses
"done" / "cancelled" / "failed" are terminal and are never continued
(dispatch._get_run_agent returns None for them → the dispatcher starts
a new run).
"""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, update, or_

from neurocad.core.models.base import Run
from neurocad.utils.sqlite import get_db_sqlite
from neurocad.utils.log import Log


#: Statuses considered "active" — the Run is in flight and can be
#: continued. Terminal statuses (done / cancelled / failed) are NOT
#: in this set: they are never continued.
_ACTIVE_STATUSES = (
    "brief",
    "plan",
    "analysis",
    "patch",
    "detect",
    "in_progress",
    "filling",
    "planning",
    "awaiting_answer",
    "effects",
    "base",
)

#: Terminal statuses — safe to soft-delete after ttl_hours.
_TERMINAL_STATUSES = ("done", "cancelled", "failed")


class RunsMixin:
    """Active-run lookup + lazy cleanup."""

    # Process-wide cleanup guard: the first call sets it to True,
    # every subsequent call is a no-op. Set to False to force a
    # cleanup on the next call (e.g. after a manual run creation).
    _cleanup_done: bool = False

    # ------------------------------------------------------------------ #
    # Active-run lookup
    # ------------------------------------------------------------------ #
    @classmethod
    async def _find_active_run_id(
        cls,
        *,
        agent: str,
        page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        """Return the last active Run.id for `agent`, or None.

        Filters:
          - Run.agent == agent;
          - Run.is_delete == 0;
          - Run.status IN _ACTIVE_STATUSES;
          - Run.page_id == page_id OR Run.user_id == user_id
            (whichever is provided — OR, so a run on another page
             of the same user is still picked up);
          - order by updated_at DESC, limit 1.

        Errors are logged and swallowed — the caller falls back to
        run_id=None (a fresh run).
        """
        if not agent:
            return None
        if page_id is None and user_id is None:
            return None

        try:
            async for session in get_db_sqlite():
                stmt = select(Run.id).where(
                    Run.agent == agent,
                    Run.is_delete == 0,
                    Run.status.in_(_ACTIVE_STATUSES),
                )

                scope = []
                if page_id is not None:
                    scope.append(Run.page_id == page_id)
                if user_id is not None:
                    scope.append(Run.user_id == user_id)
                if scope:
                    stmt = stmt.where(or_(*scope))

                stmt = stmt.order_by(Run.updated_at.desc()).limit(1)
                row = (await session.execute(stmt)).scalar_one_or_none()
                return int(row) if row is not None else None
        except Exception as e:
            if log:
                await log.log_warning(
                    target="llm.disp.runs",
                    message=f"_find_active_run_id({agent}) failed: {e}",
                )
            return None

    # ------------------------------------------------------------------ #
    # Per-agent shortcuts (match disp/service.py call sites)
    # ------------------------------------------------------------------ #
    @classmethod
    async def _find_active_personal_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_04_personal", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_create_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_05_create", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_edit_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_02_edit", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_doc_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_06_doc", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_base_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_07_base", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_article_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_08_article", page_id=page_id, user_id=user_id, log=log,
        )

    @classmethod
    async def _find_active_update_run_id(
        cls, *, page_id: Optional[int] = None,
        user_id: Optional[int] = None,
        log: Optional[Log] = None,
    ) -> Optional[int]:
        return await cls._find_active_run_id(
            agent="_09_update", page_id=page_id, user_id=user_id, log=log,
        )

    # ------------------------------------------------------------------ #
    # Lazy cleanup
    # ------------------------------------------------------------------ #
    @classmethod
    async def cleanup_if_due(
        cls,
        *,
        ttl_hours: int = 24,
        interval_hours: int = 6,
        log: Optional[Log] = None,
    ) -> None:
        """Run cleanup_old_runs at most once per process lifetime.

        The `_cleanup_done` flag is process-wide: the first call (any
        request) runs the cleanup, every subsequent call is a no-op.
        We do NOT re-check the time interval here — the flag is set
        once, so `interval_hours` is only used for documentation.
        If the server restarts, cleanup runs again on the first call.
        """
        if cls._cleanup_done:
            return
        cls._cleanup_done = True
        try:
            await cls.cleanup_old_runs(ttl_hours=ttl_hours, log=log)
        except Exception as e:
            if log:
                await log.log_warning(
                    target="llm.disp.runs",
                    message=f"cleanup_old_runs failed: {e}",
                )

    @classmethod
    async def cleanup_old_runs(
        cls,
        *,
        ttl_hours: int = 24,
        log: Optional[Log] = None,
    ) -> int:
        """Soft-delete old finished runs.

        Sets is_delete=1 for runs whose status is terminal
        (done / cancelled / failed) and whose updated_at is older
        than `ttl_hours`. Active runs are never touched.

        Returns the number of runs soft-deleted.
        """
        cutoff = datetime.now() - timedelta(hours=ttl_hours)
        total = 0
        try:
            async for session in get_db_sqlite():
                stmt = (
                    update(Run)
                    .where(
                        Run.is_delete == 0,
                        Run.status.in_(_TERMINAL_STATUSES),
                        Run.updated_at < cutoff,
                    )
                    .values(
                        is_delete=1,
                        updated_at=datetime.now(),
                    )
                )
                result = await session.execute(stmt)
                await session.commit()
                total = result.rowcount or 0
        except Exception as e:
            if log:
                await log.log_warning(
                    target="llm.disp.runs",
                    message=f"cleanup_old_runs: {e}",
                )
            return 0

        if log and total:
            await log.log_info(
                target="llm.disp.runs",
                message=(
                    f"cleanup: soft-deleted {total} runs "
                    f"(ttl={ttl_hours}h, cutoff={cutoff.isoformat()})"
                ),
            )
        return total