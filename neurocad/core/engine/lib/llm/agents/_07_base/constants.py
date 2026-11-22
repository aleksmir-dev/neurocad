# core/engine/lib/llm/agents/_07_base/constants.py

"""Constants for the _07_base agent (base template / skeleton).

A base template is the frame of a site: header, optional sidebar,
content slot, footer. Child pages (e.g. _08_article) are inserted
into the `content` slot — the base itself does NOT contain the
actual article text.

Sections (in visual top-to-bottom order):
    header   — logo / site name / main navigation;
    sidebar  — optional left column with section links (for docs-
               style sites); may be omitted for simple sites;
    content  — the main content AREA. This is a SLOT, not a filled
               section: it contains a placeholder <main data-slot=
               "content">, into which a child page is inserted;
    footer   — contacts / links / copyright.

MIN_SECTIONS / MAX_SECTIONS bound the base stage output.
MIN_SECTIONS=2 because a minimal skeleton is just header + content.
"""

from typing import List


# Page sections in visual top-to-bottom order.
SECTIONS: List[dict] = [
    {"name": "header",  "tag": "header"},
    {"name": "sidebar", "tag": "aside"},
    {"name": "content", "tag": "main"},
    {"name": "footer",  "tag": "footer"},
]

SECTION_NAMES: List[str] = [s["name"] for s in SECTIONS]

# Bounds for the base stage: how many sections the model may pick.
MIN_SECTIONS = 2
MAX_SECTIONS = 4

# Server-only CSS markers around the effects block inside a section CSS string.
FX_MARKER_START = "/* fx:{section}:start */"
FX_MARKER_END   = "/* fx:{section}:end */"

# Effect class/keyframe names must start with fx-{section}-.
FX_PREFIX = "fx"


def fx_name(section: str, suffix: str) -> str:
    """Build fx-{section}-{suffix}."""
    return f"{FX_PREFIX}-{section}-{suffix}"


def is_fx_name(name: str, section: str) -> bool:
    """Check name starts with fx-{section}-."""
    return name.startswith(f"{FX_PREFIX}-{section}-")


# "replace" removes old effect block, "append" inserts inside it.
DEFAULT_EFFECTS_MODE = "replace"
VALID_EFFECTS_MODES = ("replace", "append")

# How many effects to sample per effects generation.
DEFAULT_N_EFFECTS = 4
MIN_N_EFFECTS = 1
MAX_N_EFFECTS = 8

# Retry budget for JSON responses (base / section).
DEFAULT_JSON_RETRIES = 3

#: The id/attribute used by child pages to find the content slot.
#: The base HTML contains <main data-slot="content">…</main>; the
#: front-end (GrapesJS template) inserts child content there.
CONTENT_SLOT_ATTR = "content"