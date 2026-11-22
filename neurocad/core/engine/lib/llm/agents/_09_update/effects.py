# core/engine/lib/llm/agents/_09_update/effects.py

"""Validation and parsing helpers for _09_update.

Used in service.py:
  - extract_json(text)       — pull a JSON object out of the LLM
                               response;
  - sample_effects(n, seed)  — pick n random effect hints from the
                               catalog (for the effects prompt);
  - validate_effects_payload — check the effects stage output;
  - validate_content_payload — check the content stage output;
  - validate_svg_payload     — check the svg stage output;
  - validate_styles_payload  — check the styles stage output.

All validators are "soft": they return (ok, reason), and the
service retries on (False, reason). normalize_* helpers are not
used here — the service prefers strict validation + retry, because
each stage produces a well-defined payload (CSS / HTML / SVG) that
is easier to reject than to fix silently.

`sample_effects` mirrors _04_personal/effects.py: a ~60 effect
base, expanded with 6 modifiers, so the effects prompt gets a
varied short-list of hints (not a rigid catalog).
"""

import json
import random
import re
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    DEFAULT_N_EFFECTS,
    MAX_EFFECTS,
    MAX_CSS_LEN,
    MAX_HTML_LEN,
    MIN_EFFECTS,
)


# ── JSON ─────────────────────────────────────────────────────────────

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Pull a JSON object out of the LLM response.

    Order:
      1. If the response is wrapped in ```json ... ``` — strip the
         fence.
      2. Otherwise find the first { ... } (respecting nested braces).
    Returns a dict or None.
    """
    if not text:
        return None

    raw = text.strip()

    m = _JSON_FENCE_RE.search(raw)
    if m:
        raw = m.group(1).strip()

    start = raw.find("{")
    if start == -1:
        return None

    depth = 0
    in_str = False
    esc = False
    end = -1
    for i, ch in enumerate(raw[start:], start=start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i
                break

    if end == -1:
        return None

    try:
        obj = json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None

    return obj if isinstance(obj, dict) else None


# ── Effects catalog (same convention as _04_personal) ────────────────

_BASE: List[str] = [
    "hover:scale",
    "hover:lift",
    "hover:glow",
    "hover:border",
    "hover:underline",
    "hover:shine",
    "hover:slide",
    "hover:tilt",
    "hover:blur",
    "shadow:soft",
    "shadow:hard",
    "shadow:inset",
    "shadow:colored",
    "shadow:long",
    "text:gradient",
    "text:outline",
    "text:shadow",
    "text:highlight",
    "icon:rotate",
    "icon:pulse",
    "icon:bounce",
    "icon:flip",
    "icon:spin",
    "button:fill",
    "button:outline",
    "button:ripple",
    "button:gradient",
    "bg:pattern",
    "bg:stripes",
    "bg:dots",
    "bg:grid",
    "border:animated",
    "border:dashed",
    "border:gradient",
    "border:double",
    "transition:fade",
    "transition:slide",
    "transition:zoom",
    "transition:flip",
    "cursor:pointer",
    "focus:ring",
    "focus:outline",
    "focus:glow",
    "filter:sepia",
    "filter:contrast",
    "filter:saturate",
    "filter:hue",
    "overlay:darken",
    "overlay:lighten",
]

_MODIFIERS: List[str] = [
    "slow",
    "fast",
    "reverse",
    "alternate",
    "soft",
    "bold",
]


def _build_catalog() -> List[str]:
    """Expand base effects with modifiers into a flat catalog."""
    out: List[str] = list(_BASE)
    for eff in _BASE:
        for mod in _MODIFIERS:
            out.append(f"{eff}:{mod}")
    return out


#: Built once at module level.
EFFECT_CATALOG: List[str] = _build_catalog()


def sample_effects(
    n: Optional[int] = None,
    seed: Optional[int] = None,
) -> List[str]:
    """Pick n random effects from the catalog (default 4)."""
    count = n if n is not None else DEFAULT_N_EFFECTS
    count = max(MIN_EFFECTS, min(MAX_EFFECTS, count))
    rnd = random.Random(seed)
    return rnd.sample(EFFECT_CATALOG, count)


# ── Payload validation ──────────────────────────────────────────────

def validate_styles_payload(
    css: Any,
) -> Tuple[bool, str, str]:
    """Check the styles stage output.

    Expected: {"css": "..."}.
    Returns (ok, reason, css).
    """
    if not isinstance(css, str) or not css.strip():
        return False, "css отсутствует или пустой", ""
    css = css.strip()
    if len(css) > MAX_CSS_LEN:
        return False, f"css длиннее {MAX_CSS_LEN}", ""
    return True, "", css


def validate_effects_payload(
    html: Any,
    css: Any,
) -> Tuple[bool, str, str, str]:
    """Check the effects stage output.

    Expected: {"html": "<section>...</section>", "css": "..."}.
    Returns (ok, reason, html, css).
    """
    if not isinstance(html, str) or not html.strip():
        return False, "html отсутствует или пустой", "", ""
    html = html.strip()
    if len(html) > MAX_HTML_LEN:
        return False, f"html длиннее {MAX_HTML_LEN}", "", ""

    if not isinstance(css, str) or not css.strip():
        return False, "css отсутствует или пустой", "", ""
    css = css.strip()
    if len(css) > MAX_CSS_LEN:
        return False, f"css длиннее {MAX_CSS_LEN}", "", ""

    return True, "", html, css


def validate_content_payload(
    html: Any,
) -> Tuple[bool, str, str]:
    """Check the content stage output.

    Expected: {"html": "<section>...</section>"}.
    Returns (ok, reason, html).
    """
    if not isinstance(html, str) or not html.strip():
        return False, "html отсутствует или пустой", ""
    html = html.strip()
    if len(html) > MAX_HTML_LEN:
        return False, f"html длиннее {MAX_HTML_LEN}", ""
    return True, "", html


def validate_svg_payload(
    html: Any,
) -> Tuple[bool, str, str]:
    """Check the svg stage output.

    Expected: {"html": "<section>...</section>"} where the section
    contains inline <svg> instead of placeholder <img>.
    Returns (ok, reason, html).
    """
    if not isinstance(html, str) or not html.strip():
        return False, "html отсутствует или пустой", ""
    html = html.strip()
    if len(html) > MAX_HTML_LEN:
        return False, f"html длиннее {MAX_HTML_LEN}", ""
    if "<svg" not in html.lower():
        return False, "html не содержит <svg>", ""
    return True, "", html