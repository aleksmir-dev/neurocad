# core/engine/lib/llm/websocket/cancel.py

"""CancelMixin — per-run cancel events.

The server never aborts an in-flight LLM request. Instead, each run
gets an asyncio.Event. When the client sends `{"type": "cancel"}`,
the event is set; the dispatcher checks it after the current call
finishes and stops cleanly.

Three methods, one class-level dict:

  _cancel_events            — class-level dict {run_id: asyncio.Event}
                              (shared across connections — one run is
                              cancelled once, whichever tab set it)
  _get_cancel_event(run_id) — get or create the event for run_id
  _clear_cancel_event(run_id) — drop the event (end of run / disconnect)

The dict is class-level (not per-instance) on purpose: the same
run_id may be handled by a different connection after a reconnect.
A per-instance dict would lose the flag.
"""

import asyncio
from typing import Dict


class CancelMixin:
    """Per-run cancel events (class-level, shared across connections)."""

    #: {run_id: asyncio.Event}. Class-level so a reconnect to the
    #: same run sees the same event.
    _cancel_events: Dict[int, asyncio.Event] = {}

    def _get_cancel_event(self, run_id: int) -> asyncio.Event:
        """Return the cancel event for run_id, creating it if missing."""
        ev = self._cancel_events.get(run_id)
        if ev is None:
            ev = asyncio.Event()
            self._cancel_events[run_id] = ev
        return ev

    def _clear_cancel_event(self, run_id: int) -> None:
        """Drop the cancel event for run_id (end of run)."""
        self._cancel_events.pop(run_id, None)