# core/engine/lib/llm/agents/_51_effect/constants.py

"""Constants for the _51_effect agent (generate a CSS effect draft).

The agent is called from the WS type `create_effect`
(websocket/fx.py → _run_create_effect). Input:

  - user_message        — what the user wants ("пульсация", "неон", ...);
  - previous_draft      — previous draft (if the user asks to refine);
  - existing_effect_ids — effect ids already used on the page (no duplicates).

Output — draft:

  {
    "id":    "pulse-glow",     # unique, kebab-case, [a-z0-9-]
    "label": "Пульсация",      # human-readable name (for the palette)
    "css":   ".fx-pulse-glow { ... }",  # CSS rules (.fx-<id> class)
    "media": "@media (prefers-reduced-motion: reduce) { ... }"  # optional
  }
"""

from __future__ import annotations

import re

# ── Draft field limits ───────────────────────────────────────────────

#: Max CSS length of one effect (chars).
MAX_CSS_LEN = 4000

#: Max label length (human-readable name).
MAX_LABEL_LEN = 60

#: Max id length (kebab-case, without the fx- prefix).
MAX_ID_LEN = 40

#: Max media-block length (chars). 0 = media is forbidden.
MAX_MEDIA_LEN = 800

#: Allowed id format: lowercase latin, digits, hyphen; not starting
#: with a digit/hyphen.
ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,%d}$" % (MAX_ID_LEN - 1))

#: CSS class prefix of the effect. The final class = FX_CLASS_PREFIX + id.
FX_CLASS_PREFIX = "fx-"

#: How many times to re-ask the LLM if the JSON is invalid / the draft
#: fails validation.
DEFAULT_JSON_RETRIES = 2

#: How many already-taken ids to show the LLM in the prompt (to avoid
#: bloating the context).
MAX_EXISTING_IDS_IN_PROMPT = 80

# ── Forbidden selectors / properties (safety) ────────────────────────

#: Selectors the effect must NOT touch (global/dangerous).
FORBIDDEN_SELECTORS = (
    "html",
    "body",
    "*",
    ":root",
)

#: Properties the effect must NOT change (they break layout / scroll).
FORBIDDEN_PROPERTIES = (
    "position",
    "top",
    "left",
    "right",
    "bottom",
    "z-index",
    "width",
    "height",
    "margin",
    "padding",
    "display",
    "overflow",
)

#: Allowed @-rules inside media (for validation).
ALLOWED_AT_RULES = (
    "@media",
    "@keyframes",
    "@supports",
)