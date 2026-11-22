# core/engine/lib/llm/agents/_52_effect_edit/constants.py

"""Constants for the _52_effect_edit agent (edit an existing CSS effect).

The agent is called from the WS type `effect_edit` (websocket/fx.py →
_run_effect_edit). Input:

  - user_message        — what the user wants changed;
  - effect_id           — e.g. "fx-shadow-top-n";
  - effect_css          — current CSS of that effect (the draft);
  - effect_label        — current human label (optional);
  - existing_effect_ids — every id currently registered in the palette.

Output — new full CSS of the same effect (in-place edit), or a rename
(if the edit changes the MEANING of the effect):

  {
    "message":   "Готово.",
    "css":       ".core-engine-lib-word-blocks .fx-shadow-top-n { ... }",
    "effect_id": "fx-shadow-top-n",
    "new_id":    "fx-new-slug" | None,
    "new_label": "Новое название" | None,
  }

`new_id`, when present, must:
  - match EFFECT_ID_RE;
  - NOT be present in existing_effect_ids.

If either condition fails, new_id / new_label are dropped and the
agent falls back to an in-place edit.
"""

from __future__ import annotations

import re

# ── Limits ───────────────────────────────────────────────────────────

#: Max CSS length accepted from the model (chars).
MAX_CSS_LEN = 8000

#: Max label length (human-readable name).
MAX_LABEL_LEN = 80

#: Max length of the id (kebab-case, with the fx- prefix).
MAX_ID_LEN = 67  # "fx-" + 64

#: Allowed id format: "fx-" + lowercase latin / digits / hyphen.
EFFECT_ID_RE = re.compile(r"^fx-[a-z0-9][a-z0-9-]{0,63}$")

#: Extract the FIRST `.fx-<slug>` selector from a CSS string.
#: The slug is a sequence of lowercase letters, digits and dashes.
CSS_FX_SELECTOR_RE = re.compile(r"\.(fx-[a-z0-9][a-z0-9-]{0,63})(?![\w-])")

# ── Retry ────────────────────────────────────────────────────────────

#: How many times to re-ask the LLM if the response is invalid.
DEFAULT_JSON_RETRIES = 2

# ── Prompt context ───────────────────────────────────────────────────

#: How many already-taken ids to show the LLM in the prompt
#: (to avoid bloating the context).
MAX_EXISTING_IDS_IN_PROMPT = 80

# ── Forbidden (safety) ───────────────────────────────────────────────

#: Selectors the effect must NOT touch (global / dangerous).
FORBIDDEN_SELECTORS = (
    "html",
    "body",
    "*",
    ":root",
)

#: Properties the effect must NOT change (they break layout / scroll).
#: NOTE: for effect CSS this list is shorter than for the element
#: edit agent — effects may legitimately animate transform, opacity,
#: filter, box-shadow. We only forbid the properties that would
#: reflow the page layout.
FORBIDDEN_PROPERTIES = (
    "position",
    "z-index",
    "width",
    "height",
    "overflow",
)