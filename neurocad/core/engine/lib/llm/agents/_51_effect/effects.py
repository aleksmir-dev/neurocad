# core/engine/lib/llm/agents/_51_effect/effects.py

"""Validation and normalization of the effect draft (_51_effect).

Used in service.py:
  - extract_json(text)             — pull JSON from the LLM response;
  - validate_draft(draft, taken)   — check id/label/css/media;
  - normalize_draft(draft, taken)  — bring to a safe form;
  - sample_effects(n)              — example effect ids (for the prompt).

All checks are "soft": if a field is broken, normalize tries to fix
it; if it can't — validate returns the reason, and the service retries.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    FORBIDDEN_PROPERTIES,
    FORBIDDEN_SELECTORS,
    FX_CLASS_PREFIX,
    ID_RE,
    MAX_CSS_LEN,
    MAX_ID_LEN,
    MAX_LABEL_LEN,
    MAX_MEDIA_LEN,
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


# ── Forbidden ────────────────────────────────────────────────────────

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


# ── Validation ───────────────────────────────────────────────────────

def validate_draft(
    draft: Dict[str, Any],
    taken_ids: Optional[List[str]] = None,
) -> Tuple[bool, str]:
    """Check draft. Returns (ok, reason)."""
    if not isinstance(draft, dict):
        return False, "draft не объект"

    did = draft.get("id")
    if not isinstance(did, str) or not did:
        return False, "id отсутствует или не строка"
    if len(did) > MAX_ID_LEN:
        return False, f"id длиннее {MAX_ID_LEN}"
    if not ID_RE.match(did):
        return False, f"id не соответствует {ID_RE.pattern}"

    taken = set((t or "").strip() for t in (taken_ids or []))
    if did in taken:
        return False, f"id '{did}' уже занят"

    label = draft.get("label")
    if not isinstance(label, str) or not label.strip():
        return False, "label отсутствует или пустой"
    if len(label) > MAX_LABEL_LEN:
        return False, f"label длиннее {MAX_LABEL_LEN}"

    css = draft.get("css")
    if not isinstance(css, str) or not css.strip():
        return False, "css отсутствует или пустой"
    if len(css) > MAX_CSS_LEN:
        return False, f"css длиннее {MAX_CSS_LEN}"
    if FORBIDDEN_SELECTORS and _has_forbidden_selector(css):
        return False, f"css содержит запрещённый селектор: {_has_forbidden_selector(css)}"
    if FORBIDDEN_PROPERTIES and _has_forbidden_property(css):
        return False, f"css содержит запрещённое свойство: {_has_forbidden_property(css)}"

    media = draft.get("media")
    if media is not None:
        if not isinstance(media, str):
            return False, "media не строка и не null"
        if len(media) > MAX_MEDIA_LEN:
            return False, f"media длиннее {MAX_MEDIA_LEN}"

    return True, ""


# ── Normalization ────────────────────────────────────────────────────

def _slugify_label(label: str) -> str:
    """label → kebab-case id (fallback if the LLM didn't give a valid id)."""
    s = (label or "").strip().lower()
    translit = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
        "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
    out = []
    for ch in s:
        if ch in translit:
            out.append(translit[ch])
        elif ch.isascii() and (ch.isalnum() or ch == "-"):
            out.append(ch)
        elif ch.isspace() or ch in "_.":
            out.append("-")
    s = "".join(out)
    s = re.sub(r"-+", "-", s).strip("-")
    if not s:
        s = "effect"
    if not s[0].isalpha():
        s = "fx-" + s
    return s[:MAX_ID_LEN]


def _ensure_fx_class(css: str, effect_id: str) -> str:
    """Ensure the css contains a .fx-<id> selector."""
    cls = f".{FX_CLASS_PREFIX}{effect_id}"
    if cls in css:
        return css
    return f"{cls} {{ {css.strip()} }}"


def normalize_draft(
    draft: Dict[str, Any],
    taken_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Bring the draft to a safe form (id / label / css / media)."""
    taken = set((t or "").strip() for t in (taken_ids or []))

    label = draft.get("label")
    label = label.strip() if isinstance(label, str) and label.strip() else "Эффект"
    label = label[:MAX_LABEL_LEN]

    did = draft.get("id")
    if not isinstance(did, str) or not ID_RE.match(did) or did in taken:
        did = _slugify_label(label)
        base = did
        n = 2
        while did in taken:
            suffix = f"-{n}"
            did = (base[: MAX_ID_LEN - len(suffix)] + suffix)
            n += 1

    css = draft.get("css")
    css = css.strip() if isinstance(css, str) else ""
    if not css:
        css = ".fx-effect { transition: opacity 0.2s ease; }"
    css = _ensure_fx_class(css, did)
    css = css[:MAX_CSS_LEN]

    media = draft.get("media")
    if media is not None:
        if not isinstance(media, str):
            media = None
        else:
            media = media.strip()[:MAX_MEDIA_LEN] or None

    return {
        "id": did,
        "label": label,
        "css": css,
        "media": media,
    }


# ── Examples (for the prompt) ────────────────────────────────────────

def sample_effects(n: int = 3) -> List[str]:
    """Return n example effect ids (for few-shot in the prompt, if needed)."""
    base = [
        "pulse", "neon-glow", "float", "shake", "fade-in",
        "slide-up", "rotate-slow", "gradient-border", "shadow-soft",
    ]
    return base[: max(0, n)]