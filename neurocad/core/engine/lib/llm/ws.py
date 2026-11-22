# core/engine/lib/llm/ws.py

"""Thin re-export for the LLM WebSocket endpoint.

The real code lives in `./websocket/`:

  websocket/base.py      — BaseMixin class (assembled from mixins)
  websocket/endpoint.py  — EndpointMixin: the main WS loop
  websocket/dispatch.py  — DispatchMixin: _run_agent (via BalanceMixin
                           + ChatMixin + FxMixin)
  websocket/runners.py   — run_continuation: dispatcher-level routing
                           by Run.agent
  websocket/provider.py  — ProviderMixin: _get_provider
  websocket/cancel.py    — CancelMixin: cancel events
  websocket/history.py   — HistoryMixin: _load_history /
                           _load_current_page_html / _load_current_page_css
  websocket/auth.py      — AuthMixin: _authenticate_ws / _log
  websocket/balance.py   — BalanceMixin: _check_balance / _charge_tokens /
                           _charge_gen / _send_balance_error
  websocket/fx.py        — FxMixin: _run_effect_edit / _run_effect_rename /
                           _run_create_effect
  websocket/agents.py    — AGENT_NAMES / AGENT_RUN_NAMES / AGENT_DESCRIPTIONS
  websocket/chat/        — ChatMixin + per-agent run methods

Why this file exists:
  `route.py` does `from .ws import llm_ws_endpoint` and passes it to
  `router.add_api_websocket_route(...)`.

  After the split into mixins, `llm_ws_endpoint` is a REGULAR async
  method on EndpointMixin — it takes `self` as its first parameter.

  If we exported `BaseMixin.llm_ws_endpoint`, that would be an
  UNBOUND function with signature `(self, websocket, page_id)`.
  FastAPI inspects the signature, cannot resolve `self`, and
  silently refuses to register the handler. The WebSocket handshake
  then fails with close code 1006.

  To avoid that, we instantiate the class once and export the BOUND
  method. Its signature becomes `(websocket, page_id)` — exactly what
  FastAPI expects.

  Do NOT replace this with `BaseMixin.llm_ws_endpoint`.
"""

from .websocket.base import BaseMixin


#: The class is stateless apart from class-level attributes
#: (HISTORY_LIMIT). A single instance is enough for the whole
#: application — all state shared across connections lives on the
#: class (via CancelMixin._cancel_events), not on the instance.
_ws_instance = BaseMixin()

#: Bound method. Signature: (websocket, page_id).
#: This is what route.py passes to add_api_websocket_route.
llm_ws_endpoint = _ws_instance.llm_ws_endpoint


__all__ = ["BaseMixin", "llm_ws_endpoint"]