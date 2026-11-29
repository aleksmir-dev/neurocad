# core/engine/lib/llm/websocket/balance.py

"""BalanceMixin — balance guard + token/gen charging for the WS chat.

Used by DispatchMixin (via MRO). Four public methods:

  _send_balance_error(websocket, run_id, err, user_id=None)
      Send an error frame + done, mark the run as failed.

  _check_balance(websocket, run_id) -> Balance | None
      Check llm_allowed. On failure — send the error frame and
      return None. Callers stop if None.

  _check_generation(websocket, run_id) -> bool
      Additional guard for the create agent (logo_allowed):
      on pro also requires gen > 0. Returns False on failure.

  _charge_tokens(websocket, provider)
      Subtract provider.tokens_used from the user's Balance.

  _charge_gen(websocket, agent_name)
      Subtract 1 gen for the create agent on pro.

Balance error codes (see BalanceChecked):
  llm_not_available — free tariff; LLM is disabled.
  tokens_exhausted  — pro / llm; tokens have run out.
  gen_exhausted     — pro; gen has run out (generation request).
  no_balance        — no Balance row for this user.
"""

from datetime import datetime
from typing import Any, Optional

from fastapi import WebSocket
from sqlalchemy import select


# Human-readable messages for balance errors. Kept next to the
# guard so the wording lives in one place.
_BALANCE_ERROR_MESSAGES = {
    "llm_not_available": (
        "LLM-чат недоступен на тарифе Free. "
        "Перейдите на тариф Pro или LLM, чтобы пользоваться чатом."
    ),
    "tokens_exhausted": (
        "Закончились токены LLM на этот месяц. "
        "Они восстановятся в расчётный день или при смене тарифа."
    ),
    "gen_exhausted": (
        "Закончились генерации страниц на этот месяц. "
        "Они восстановятся в расчётный день или при смене тарифа."
    ),
    "no_balance": (
        "Не удалось определить ваш тариф. "
        "Обратитесь к администратору."
    ),
}


class BalanceMixin:
    """Balance guard + charging for the WS chat."""

    # ============================================
    # ERROR FRAME
    # ============================================

    async def _send_balance_error(
        self,
        websocket: WebSocket,
        run_id: int,
        err: str,
        user_id: Optional[int] = None,
    ) -> None:
        """Send a balance error frame + done, update the run status."""
        from neurocad.core.engine.lib.llm.disp.service import (
            CoreEngineLibLlmDispService,
        )

        message = _BALANCE_ERROR_MESSAGES.get(err, "Лимит исчерпан.")

        # Mark the run as failed. Best-effort.
        try:
            from neurocad.core.models.base import Run
            from neurocad.utils.sqlite import get_db_sqlite

            async for session in get_db_sqlite():
                stmt = select(Run).where(Run.id == run_id)
                run = (await session.execute(stmt)).scalar_one_or_none()
                if run is not None:
                    run.status = "failed"
                    run.message = "Лимит исчерпан"
                    run.error = err
                    run.updated_at = datetime.now()
                    await session.commit()
                break
        except Exception:
            pass

        await self._safe_send(
            websocket,
            {"type": "error", "code": err, "message": message},
        )
        await self._safe_send(
            websocket, {"type": "done", "run_id": run_id}
        )

    # ============================================
    # RUN TERMINATION (error / cancelled)
    # ============================================
    @staticmethod
    async def _mark_run(run_id, status: str, message: str = "", error: str = "") -> None:
        """Persist a terminal Run status. Best-effort."""
        if run_id is None:
            return
        try:
            from neurocad.core.models.base import Run
            from neurocad.utils.sqlite import get_db_sqlite

            async for session in get_db_sqlite():
                stmt = select(Run).where(Run.id == run_id)
                run = (await session.execute(stmt)).scalar_one_or_none()
                if run is not None:
                    run.status = status
                    if message:
                        run.message = message
                    if error:
                        run.error = error
                    run.updated_at = datetime.now()
                    await session.commit()
                break
        except Exception:
            pass

    async def _finish_error(self, websocket, run_id, message: str) -> None:
        """Send an error frame + done and mark the run as failed."""
        await self._mark_run(run_id, "failed", error=message)
        await self._safe_send(
            websocket, {"type": "error", "message": message},
        )
        await self._safe_send(
            websocket, {"type": "done", "run_id": run_id},
        )

    async def _finish_cancelled(self, websocket, run_id) -> None:
        """Send a cancelled frame + done and mark the run as cancelled."""
        await self._mark_run(run_id, "cancelled", message="Отменено")
        await self._safe_send(
            websocket,
            {"type": "assistant_message", "content": "Отменено."},
        )
        await self._safe_send(
            websocket, {"type": "done", "run_id": run_id},
        )

    # ============================================
    # BALANCE GUARD
    # ============================================

    async def _check_balance(
        self,
        websocket: WebSocket,
        run_id: int,
    ) -> Optional[Any]:
        """Check whether the current user may run an LLM request.

        Uses BalanceChecked.llm_allowed — blocks free users and
        users with no tokens left.

        Returns the Balance object on success, or None if blocked
        (error frame already sent).
        """
        from neurocad.core.engine.lib.balance.checked import BalanceChecked

        user_id = getattr(websocket.state, "user_id", None)
        if not user_id:
            await self._log(
                websocket, "warning",
                f"[balance] run {run_id}: no user_id on websocket.state",
            )
            await self._send_balance_error(
                websocket, run_id, "no_balance", user_id=None,
            )
            return None

        log = getattr(websocket.app.state, "log", None)

        bal, err = await BalanceChecked.llm_allowed(user_id, log=log)
        if err:
            await self._log(
                websocket, "info",
                f"[balance] run {run_id} blocked for user {user_id}: {err}",
            )
            await self._send_balance_error(
                websocket, run_id, err, user_id=user_id,
            )
            return None

        return bal

    async def _check_generation(
        self,
        websocket: WebSocket,
        run_id: int,
    ) -> bool:
        """Additional guard for generation requests (create-agent).

        Uses BalanceChecked.logo_allowed — on pro also requires
        gen > 0. Returns True if the request may proceed, False if
        blocked (error frame already sent).
        """
        from neurocad.core.engine.lib.balance.checked import BalanceChecked

        user_id = getattr(websocket.state, "user_id", None)
        if not user_id:
            return False

        log = getattr(websocket.app.state, "log", None)

        _bal, err = await BalanceChecked.logo_allowed(user_id, log=log)
        if err:
            await self._log(
                websocket, "info",
                f"[balance] run {run_id} generation blocked "
                f"for user {user_id}: {err}",
            )
            await self._send_balance_error(
                websocket, run_id, err, user_id=user_id,
            )
            return False

        return True

    # ============================================
    # CHARGE
    # ============================================

    async def _charge_tokens(
        self,
        websocket: WebSocket,
        provider: Any,
    ) -> None:
        """Charge `provider.tokens_used` to the current user's Balance.

        Called after the agent returns successfully. If the provider
        has no `tokens_used` (0), nothing happens.

        Updates Balance.tokens (clamped at 0) and updated_at.
        """
        from neurocad.core.models.balance import Balance
        from neurocad.utils.sqlite import get_db_sqlite

        user_id = getattr(websocket.state, "user_id", None)
        usage = int(getattr(provider, "tokens_used", 0) or 0)

        if not user_id or usage <= 0:
            return

        try:
            async for session in get_db_sqlite():
                stmt = select(Balance).where(
                    Balance.user_id == user_id,
                    Balance.is_delete.is_(False),
                )
                bal = (await session.execute(stmt)).scalar_one_or_none()
                if bal is None:
                    return
                bal.tokens = max(0, (bal.tokens or 0) - usage)
                bal.updated_at = datetime.now()
                await session.commit()
                await self._log(
                    websocket, "info",
                    f"[balance] user {user_id} charged {usage} tokens "
                    f"(left {bal.tokens})",
                )
                return
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[balance] charge tokens failed for user {user_id}: {e}",
            )

    async def _charge_gen(
        self,
        websocket: WebSocket,
        agent_name: str,
    ) -> None:
        """Charge 1 generation for the create-agent on pro.

        Free / llm — no charge (free is blocked earlier; llm is
        unlimited). Only runs when agent_name == "create".

        Called after agent.run() returns, so an LLM failure costs
        nothing.
        """
        from neurocad.core.models.balance import Balance
        from neurocad.utils.sqlite import get_db_sqlite

        if agent_name != "create":
            return

        user_id = getattr(websocket.state, "user_id", None)
        if not user_id:
            return

        try:
            async for session in get_db_sqlite():
                stmt = select(Balance).where(
                    Balance.user_id == user_id,
                    Balance.is_delete.is_(False),
                )
                bal = (await session.execute(stmt)).scalar_one_or_none()
                if bal is None:
                    return
                # Only pro pays with gen.
                if bal.tarif != 1:
                    return
                bal.gen = max(0, (bal.gen or 0) - 1)
                bal.updated_at = datetime.now()
                await session.commit()
                await self._log(
                    websocket, "info",
                    f"[balance] user {user_id} charged 1 gen "
                    f"(left {bal.gen})",
                )
                return
        except Exception as e:
            await self._log(
                websocket, "warning",
                f"[balance] charge gen failed for user {user_id}: {e}",
            )