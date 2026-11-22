# core/engine/lib/llm/agents/_53_effect_rename/constants.py

"""Constants for the _53_effect_rename agent (rename a CSS effect).

The agent is called from the WS type `effect_rename`
(websocket/fx.py → _run_effect_rename). Unlike _52_effect_edit, this
agent does NOT change the effect id or the CSS — it only proposes a
new human-readable label and a new SVG miniature. Both the id and
the CSS are returned unchanged.

Why the id is not changed:
  Renaming by changing the id would require rewriting the CSS
  selector, re-registering the block under the new id, deleting the
  old effect and replacing the class on every element that uses it.
  Any failure along that chain leaves the canvas broken. Keeping the
  id intact means the effect keeps its class `.fx-<id>`, its .css
  file, and every element that uses it keeps working — only the name
  in the palette and the icon change.

Input:
  - message              — system-generated, kept for logging;
  - effect_id            — current id (returned unchanged);
  - effect_css           — current CSS (returned unchanged);
  - effect_label         — current human label (optional).

Output:
  - message              — "Готово.";
  - css                  — the same CSS received;
  - effect_id            — the same id received;
  - new_label            — new short label (required);
  - new_media            — new SVG miniature (optional, "" if none).
"""

from __future__ import annotations

import re

#: Max label length (chars). Longer → cut off at 77 + "...".
MAX_LABEL_LEN = 80

#: Max SVG length (chars). Very generous — a 24x24 icon is tiny.
MAX_MEDIA_LEN = 4000

#: How many times to re-ask the LLM if the response is invalid.
DEFAULT_JSON_RETRIES = 2

#: A very cheap sanity check for the SVG media. The prompt asks for
#: a 24x24 <svg> one-liner; we only need to be sure it's an SVG at
#: all — the client will fall back to the old miniature if not.
SVG_HINT_RE = re.compile(r"<\s*svg\b", re.IGNORECASE)