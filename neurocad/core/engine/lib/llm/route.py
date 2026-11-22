# core/engine/lib/llm/route.py

"""
Aggregator router for the LLM layer.

Mounted under /core/engine/lib/llm (the parent lib/route.py includes
this with prefix="/llm").

Structure:
  llm/route.py            ← this file
  llm/ws.py               ← thin re-export of the WS endpoint
  llm/agents/route.py     ← aggregates all agent routers
  llm/agents/_NN_<name>/route.py
  llm/disp/route.py       ← HTTP dispatcher (router)
  llm/websocket/          ← WS endpoint + mixins

Two transports:

  HTTP  POST /core/engine/lib/llm/agents/_NN_*/generate
  HTTP  POST /core/engine/lib/llm/disp/chat
  WS    /core/engine/lib/llm/ws/{page_id}

The WS endpoint is the main transport of the LLM editor (chat panel).
The HTTP agents and the dispatcher are for testing / direct calls.
"""

from fastapi import APIRouter

from .agents.route import router as agents_router
from .disp.route import router as disp_router
from .ws import llm_ws_endpoint

router = APIRouter(prefix="/llm", tags=["core/engine/lib/llm"])

# ── HTTP ─────────────────────────────────────────────────────────────
router.include_router(agents_router)
router.include_router(disp_router)

# ── WebSocket (chat panel) ───────────────────────────────────────────
router.add_api_websocket_route("/ws/{page_id}", llm_ws_endpoint)