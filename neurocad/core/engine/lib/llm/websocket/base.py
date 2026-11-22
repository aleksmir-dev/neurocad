# core/engine/lib/llm/websocket/base.py

"""BaseMixin — aggregate all WS mixins into one class.

This class combines:

    EndpointMixin  — llm_ws_endpoint (main loop), small helpers
    DispatchMixin  — _run_agent (via BalanceMixin + ChatMixin + FxMixin)
    ProviderMixin  — _get_provider
    CancelMixin    — _get_cancel_event / _clear_cancel_event / _cancel_events
    HistoryMixin   — _load_history / _load_current_page_html /
                     _load_current_page_css
    AuthMixin      — _authenticate_ws / _log

DispatchMixin itself aggregates BalanceMixin + ChatMixin + FxMixin:

    BalanceMixin  — _check_balance / _check_generation / _charge_tokens /
                    _charge_gen / _send_balance_error
    ChatMixin     — _run_agent_02_edit / _run_agent_04_personal /
                    _run_agent_05_create / _run_agent_06_doc /
                    _run_agent_07_base / _run_agent_08_article /
                    _run_agent_09_update
    FxMixin       — _run_effect_edit / _run_effect_rename /
                    _run_create_effect

MRO is linear and has no method-name collisions — each mixin owns a
distinct set of methods.

Class-level state:

    HISTORY_LIMIT — how many previous chat messages to feed back into
                    an agent as `history`.
    _cancel_events — {run_id: asyncio.Event}. Defined in CancelMixin;
                     do not redeclare here.

Used by ws.py:

    from .websocket.base import CoreEngineLibLlmWS
    _ws_instance = CoreEngineLibLlmWS()
    llm_ws_endpoint = _ws_instance.llm_ws_endpoint
"""

from .auth import AuthMixin
from .history import HistoryMixin
from .cancel import CancelMixin
from .provider import ProviderMixin
from .dispatch import DispatchMixin
from .endpoint import EndpointMixin


class BaseMixin(
    EndpointMixin,
    DispatchMixin,
    ProviderMixin,
    CancelMixin,
    HistoryMixin,
    AuthMixin,
):
    """WebSocket endpoint + agent dispatcher for the LLM editor."""

    #: How many previous messages (user + assistant) to include as
    #: context when an agent runs. Read by HistoryMixin._load_history.
    HISTORY_LIMIT = 20

    #: _cancel_events — defined in CancelMixin, not here.