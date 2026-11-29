# core/engine/lib/llm/websocket/auth.py

"""AuthMixin — WS authentication (cookie JWT → user dict).

One method:

  _authenticate_ws(websocket) -> Optional[dict]
      Read the access_token cookie, decode it, load the user from
      the DB. Returns the user dict ({id, login, is_superadmin, ...})
      or None on any failure (caller closes the socket with 4403).
"""

from typing import Optional

from fastapi import WebSocket


class AuthMixin:
    """WS authentication."""

    async def _authenticate_ws(
        self,
        websocket: WebSocket,
    ) -> Optional[dict]:
        """Read the access_token cookie and resolve the user.

        Returns the user dict on success, None on any failure.

        Auth is best-effort: a malformed cookie, an expired token,
        or a missing user row all fall through to None. The caller
        (endpoint) closes the socket with code=4403.
        """
        try:
            from neurocad.core.auth.service import CoreAuthService
            from neurocad.core.models.base import User
            from neurocad.utils.sqlite import get_db_sqlite
            from sqlalchemy import select
        except Exception:
            return None

        # ---- 1. Read the token from cookies ----
        token: Optional[str] = None
        try:
            token = websocket.cookies.get("access_token")
        except Exception:
            token = None

        if not token:
            return None

        # ---- 2. Decode the JWT ----
        # Same algorithm/key as core/auth/dependencies.get_current_user.
        payload = None
        try:
            import jwt as _jwt

            from neurocad.config import settings as _settings

            payload = _jwt.decode(
                token,
                _settings.SECRET_KEY,
                algorithms=[_settings.ALGORITHM],
            )
        except Exception:
            payload = None

        if not payload:
            return None

        user_id = payload.get("user_id") or payload.get("sub")
        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return None

        # ---- 3. Load the user from the DB ----
        try:
            async for session in get_db_sqlite():
                stmt = select(User).where(
                    User.id == user_id,
                    User.is_delete == 0,
                )
                user = (await session.execute(stmt)).scalar_one_or_none()
                if user is None or not user.is_active:
                    return None
                return {
                    "id": user.id,
                    "login": user.login,
                    "name": user.name,
                    "email": user.email,
                    "is_superadmin": bool(user.is_superadmin),
                }
        except Exception:
            return None

        return None

    # ------------------------------------------------------------------ #
    # Logging / safe send
    # ------------------------------------------------------------------ #
    @staticmethod
    async def _log(websocket, level: str, message: str) -> None:
        """Write a WS event to the app log (and to the server log).

        The mixin is used from the endpoint *before* the connection is
        accepted, so nothing here may raise: a broken log backend must
        not kill the handshake.
        """
        try:
            import logging

            logging.getLogger("llm.ws").log(
                {
                    "info": logging.INFO,
                    "warning": logging.WARNING,
                    "error": logging.ERROR,
                }.get(level, logging.INFO),
                message,
            )
        except Exception:
            pass

        try:
            log = getattr(getattr(websocket, "app", None), "state", None)
            log = getattr(log, "log", None)
            if log is None:
                return
            target = "llm.ws"

            if level == "error":
                await log.log_error(target=target, message=message)
            elif level == "warning":
                await log.log_warning(target=target, message=message)
            else:
                await log.log_info(target=target, message=message)
        except Exception:
            pass

    @staticmethod
    async def _safe_send(websocket, payload) -> bool:
        """Send a JSON frame; never raise.

        Returns False when the socket is already closed (the caller is
        usually inside a background task that should stop quietly).
        """
        try:
            await websocket.send_json(payload)
            return True
        except Exception:
            return False
