# core/engine/lib/llm/agents/_09_update/constants.py

"""Constants for the _09_update agent (update the whole page).

Pipeline (one LLM call per step, each step is one layer + one
section — the model is never overloaded):

    brief   — collect what to change (palette, fonts, effects,
              content, illustrations);
    detect  — read the current page and pick the layers + sections
              that need changes;
    styles  — rewrite the global page CSS (palette / fonts);
    effects — add visual effects to one section at a time (× N);
    content — rewrite the text of one section at a time (× N);
    svg     — replace placeholder images with inline SVG (× N);
    done    — nothing to generate; assemble final HTML + CSS.

State (`UpdateState`) holds:

    current_html / current_css — the page's original HTML / CSS
                                 (snapshot at run start);
    new_html / new_css         — accumulated new HTML / CSS after
                                 each step;
    layers                     — ordered list of layers to process
                                 (subset of: styles / effects /
                                 content / svg);
    sections                   — ordered list of sections to process;
    layer_status               — per-layer status (pending / done);
    brief_ready                — brief stage is done;
    detect_done                — detect stage is done.

Layers:
    styles   — global CSS (palette, fonts, spacing). One step,
               applies to the whole page.
    effects  — per-section visual effects (one step per section).
    content  — per-section text rewrite (one step per section).
    svg      — per-section SVG illustrations (one step per section).

VALID_LAYERS bounds the layer list.
"""

from typing import List


# ── Layers ───────────────────────────────────────────────────────────

LAYER_STYLES = "styles"
LAYER_EFFECTS = "effects"
LAYER_CONTENT = "content"
LAYER_SVG = "svg"

VALID_LAYERS = (
    LAYER_STYLES,
    LAYER_EFFECTS,
    LAYER_CONTENT,
    LAYER_SVG,
)

# ── Section markers ──────────────────────────────────────────────────

#: Server-only CSS markers around the effects block inside a section
#: CSS string. The same convention as in _04_personal / _05_create /
#: _06_doc / _07_base / _08_article.
FX_MARKER_START = "/* fx:{section}:start */"
FX_MARKER_END = "/* fx:{section}:end */"

#: Effect class / keyframe names must start with fx-{section}-.
FX_PREFIX = "fx"


def fx_name(section: str, suffix: str) -> str:
    """Build fx-{section}-{suffix}."""
    return f"{FX_PREFIX}-{section}-{suffix}"


def is_fx_name(name: str, section: str) -> bool:
    """Check name starts with fx-{section}-."""
    return name.startswith(f"{FX_PREFIX}-{section}-")


# ── Effects tuning ───────────────────────────────────────────────────

#: "replace" removes old effect block, "append" inserts inside it.
DEFAULT_EFFECTS_MODE = "replace"
VALID_EFFECTS_MODES = ("replace", "append")

#: How many effects to sample per effects generation.
DEFAULT_N_EFFECTS = 4
MIN_N_EFFECTS = 1
MAX_N_EFFECTS = 8

#: Short aliases used by effects.py.
MIN_EFFECTS = MIN_N_EFFECTS
MAX_EFFECTS = MAX_N_EFFECTS

# ── Retry ────────────────────────────────────────────────────────────

#: How many times to re-ask the model when its JSON is invalid.
DEFAULT_JSON_RETRIES = 3

# ── Content limits ───────────────────────────────────────────────────

#: Max HTML length accepted from the model (chars).
MAX_HTML_LEN = 40000

#: Max CSS length accepted from the model (chars).
MAX_CSS_LEN = 20000