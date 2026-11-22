# core/engine/lib/llm/agents/_52_effect_edit/effects.py

"""Validation and parsing helpers for _52_effect_edit.

Used in service.py:
  - extract_json(text)                     — pull JSON from the LLM response;
  - extract_css(text, current_id)          — pull (css, new_id, new_label)
                                             from JSON or raw CSS;
  - validate_css(css)                      — check length / forbidden patterns;
  - validate_new_id(new_id, current, all)  — check the proposed new id.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    CSS_FX_SELECTOR_RE,
    EFFECT_ID_RE,
    FORBIDDEN_PROPERTIES,
    FORBIDDEN_SELECTORS,
    MAX_CSS_LEN,
    MAX_LABEL_LEN,
)


# ── JSON ─────────────────────────────────────────────────────────────

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Pull a JSON object out of the LLM response.

    Order:
      1. If the response is wrapped in ```json ... ``` — strip the fence.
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


# ── Extract css + optional rename ────────────────────────────────────

def extract_css(
    text: str,
    current_id: str,
) -> Tuple[str, Optional[str], Optional[str]]:
    """Extract (css, new_id, new_label) from the model response.

    Handles three response shapes:

      A. JSON object with a "css" field (and optional new_id /
         new_label fields) — the shape we ask for.

      B. Raw CSS that uses the CURRENT id in its outer selector —
         no rename. new_id = None.

      C. Raw CSS that uses a NEW id in its outer selector — extract
         the new id from the selector and return it as new_id, so
         the client can do the rename.

    Returns (css, new_id, new_label). css is "" if nothing usable
    was found.
    """
    if not text:
        return ("", None, None)

    s = text.strip()

    # ---- strip markdown fence ----
    if s.startswith("```"):
        nl = s.find("\n")
        if nl != -1:
            s = s[nl + 1:]
        if s.endswith("```"):
            s = s[:-3]
        s = s.strip()

    # ---- try JSON with a "css" field ----
    try:
        data = json.loads(s)
        if isinstance(data, dict):
            css = data.get("css")
            if css:
                return (
                    str(css).strip(),
                    data.get("new_id"),
                    data.get("new_label"),
                )
    except Exception:
        pass

    # ---- try the first {...} JSON block ----
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        head = s[start:start + 40]
        if '"' in head:
            try:
                data = json.loads(s[start:end + 1])
                if isinstance(data, dict):
                    css = data.get("css")
                    if css:
                        return (
                            str(css).strip(),
                            data.get("new_id"),
                            data.get("new_label"),
                        )
            except Exception:
                pass

    # ---- fallback: raw CSS ----
    if "{" not in s or "}" not in s:
        return ("", None, None)

    m = CSS_FX_SELECTOR_RE.search(s)
    if not m:
        return ("", None, None)

    selector_slug = m.group(1)

    # Case B: raw CSS with the CURRENT id → in-place edit.
    if selector_slug == current_id:
        return (s, None, None)

    # Case C: raw CSS with a NEW id → rename.
    return (s, selector_slug, None)


# ── Validation ───────────────────────────────────────────────────────

def _has_forbidden_selector(css: str) -> Optional[str]:
    """Return the first forbidden selector in css, or None."""
    low = css.lower()
    for sel in FORBIDDEN_SELECTORS:
        pattern = re.compile(
            rf"(?:^|[\s,{{}}>+~]){re.escape(sel)}(?:[\s,{{}}>+~:.#]|$)",
            re.IGNORECASE,
        )
        if pattern.search(low):
            return sel
    return None


def _has_forbidden_property(css: str) -> Optional[str]:
    """Return the first forbidden property in css, or None."""
    low = css.lower()
    for prop in FORBIDDEN_PROPERTIES:
        pattern = re.compile(rf"(?:^|[;{{\s]){re.escape(prop)}\s*:", re.IGNORECASE)
        if pattern.search(low):
            return prop
    return None


def validate_css(css: str) -> Tuple[bool, str]:
    """Check the effect CSS. Returns (ok, reason)."""
    if not isinstance(css, str) or not css.strip():
        return False, "css отсутствует или пустой"
    if len(css) > MAX_CSS_LEN:
        return False, f"css длиннее {MAX_CSS_LEN}"

    sel = _has_forbidden_selector(css)
    if sel:
        return False, f"css содержит запрещённый селектор: {sel}"

    prop = _has_forbidden_property(css)
    if prop:
        return False, f"css содержит запрещённое свойство: {prop}"

    return True, ""


def validate_new_id(
    raw_new_id: Any,
    raw_new_label: Any,
    current_id: str,
    existing_ids: List[str],
) -> Tuple[Optional[str], Optional[str]]:
    """Sanitize the optional new id / label proposed by the model.

    Returns (new_id, new_label), or (None, None) if:
      - new_id is missing or empty;
      - new_id equals current_id (no actual rename);
      - new_id does not match EFFECT_ID_RE;
      - new_id is in existing_ids (would collide with another effect).

    In every rejection case the caller falls back to an in-place
    PUT — the user keeps their current effect name.
    """
    if not raw_new_id:
        return (None, None)

    new_id = str(raw_new_id).strip()
    if not new_id:
        return (None, None)

    if new_id == current_id:
        return (None, None)

    if not EFFECT_ID_RE.match(new_id):
        return (None, None)

    if new_id in existing_ids:
        return (None, None)

    new_label = (str(raw_new_label).strip() if raw_new_label else "")
    if not new_label:
        new_label = new_id
    if len(new_label) > MAX_LABEL_LEN:
        new_label = new_label[: MAX_LABEL_LEN - 3] + "..."

    return (new_id, new_label)