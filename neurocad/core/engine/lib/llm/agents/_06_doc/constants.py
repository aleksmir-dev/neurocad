# core/engine/lib/llm/agents/_06_doc/constants.py

"""Constants for the _06_doc agent (documentation page).

Documentation = a reference page with a table of contents and
sections: an instruction, API reference, FAQ, or user guide.

Sections (in visual top-to-bottom order):
    hero     — title + one-paragraph description of what this
               documentation covers;
    toc      — table of contents: a list of links to the sections
               below;
    content  — the actual documentation body: subsections with
               headings, paragraphs, code snippets, lists;
    footer   — contacts, links to related docs, copyright.

MIN_SECTIONS / MAX_SECTIONS bound the base stage output.
DEFAULT_JSON_RETRIES is the same retry budget as in _04_personal /
_05_create.
"""

from typing import List


# Page sections in visual top-to-bottom order.
SECTIONS: List[dict] = [
    {"name": "hero",    "tag": "section"},
    {"name": "toc",     "tag": "section"},
    {"name": "content", "tag": "section"},
    {"name": "footer",  "tag": "footer"},
]

SECTION_NAMES: List[str] = [s["name"] for s in SECTIONS]

# Bounds for the base stage: how many sections the model may pick.
# Documentation almost always uses all four, so the bounds are tight.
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