# core/engine/lib/llm/agents/_02_edit/constants.py

"""Constants for the _02_edit agent (edit the selected element).

The agent works in one of five modes (decided by the analysis stage):

    css    — change only the visual style of the selected element;
    html   — change only the structure / text of the selected element;
    svg    — draw an SVG inside the selected element;
    text   — change only the text content;
    mixed  — change both HTML and CSS.

Two sources:

    chat   — the user selected an element in the editor and asked to
             change it. Selection comes from the WS payload.
    panel  — the user edits a CSS effect in the effects palette.
             Effect id + CSS come from the WS payload.

VALID_MODES / VALID_SOURCES are used by the service for validation.
MAX_*_LEN bound the model output; oversized outputs raise ValueError
and the service retries (DEFAULT_JSON_RETRIES).
"""

# ---------- modes ----------
MODE_CSS = "css"
MODE_HTML = "html"
MODE_SVG = "svg"
MODE_TEXT = "text"
MODE_MIXED = "mixed"

VALID_MODES = (MODE_CSS, MODE_HTML, MODE_SVG, MODE_TEXT, MODE_MIXED)

# ---------- sources ----------
SOURCE_CHAT = "chat"
SOURCE_PANEL = "panel"

VALID_SOURCES = (SOURCE_CHAT, SOURCE_PANEL)

# ---------- output limits ----------
#: Max HTML length accepted from the model (chars).
MAX_HTML_LEN = 40000

#: Max CSS length accepted from the model (chars).
MAX_CSS_LEN = 20000

#: Max SVG length accepted from the model (chars).
MAX_SVG_LEN = 40000

# ---------- retry ----------
#: How many times to re-ask the model when its JSON is invalid.
DEFAULT_JSON_RETRIES = 3