# core/engine/lib/llm/agents/_05_create/constants.py

"""Constants for the _05_create agent (landing page generator).

Landing = a page about a business, product, service, or event.
Unlike _04_personal (which has fixed sections hero / projects /
footer), a landing has 9 POSSIBLE sections. The base stage asks
the model to pick 3–7 of them that fit the user's brief; the
section stage then fills each chosen section one at a time.

Sections (in visual top-to-bottom order):
    hero, features, benefits, about, pricing,
    testimonials, faq, cta, footer

MIN_SECTIONS / MAX_SECTIONS bound the base stage output.
DEFAULT_JSON_RETRIES is the same retry budget as in _04_personal.
"""

from typing import List


# Page sections in visual top-to-bottom order.
# name = CSS key + HTML hint; tag = expected root tag.
SECTIONS: List[dict] = [
    {"name": "hero",         "tag": "section"},
    {"name": "features",     "tag": "section"},
    {"name": "benefits",     "tag": "section"},
    {"name": "about",        "tag": "section"},
    {"name": "pricing",      "tag": "section"},
    {"name": "testimonials", "tag": "section"},
    {"name": "faq",          "tag": "section"},
    {"name": "cta",          "tag": "section"},
    {"name": "footer",       "tag": "footer"},
]

SECTION_NAMES: List[str] = [s["name"] for s in SECTIONS]

# Bounds for the base stage: how many sections the model may pick.
MIN_SECTIONS = 3
MAX_SECTIONS = 7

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