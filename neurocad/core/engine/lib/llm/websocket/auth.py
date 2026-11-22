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
        payload = None
        try:
            payload = CoreAuthService.decode_token(token)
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