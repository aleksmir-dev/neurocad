# core/engine/lib/llm/agents/_08_article/constants.py

"""Constants for the _08_article agent (article / longread).

An article is a text-heavy page: a longread with a title, paragraphs,
subheadings, lists, quotes, and images. It has exactly ONE section —
`article` — but that section is the whole page.

This agent is a CHILD page of _07_base: it is inserted into the
`content` slot (<main data-slot="content">) of a base template. It
does NOT generate header / footer / sidebar — only the article body.

Sections:
    article  — the whole article body: <article class="article">
               with <h1>, <p>, <h2>/<h3>, <ul>/<ol>, <blockquote>,
               <figure>/<figcaption>, inline SVG illustrations.

MIN_SECTIONS = MAX_SECTIONS = 1 (always exactly one article).
"""

from typing import List


# Page sections in visual top-to-bottom order.
SECTIONS: List[dict] = [
    {"name": "article", "tag": "article"},
]

SECTION_NAMES: List[str] = [s["name"] for s in SECTIONS]

# Bounds for the base stage: exactly one section (the article).
MIN_SECTIONS = 1
MAX_SECTIONS = 1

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