# core/engine/lib/llm/agents/_53_effect_rename/effects.py

"""Validation and parsing helpers for _53_effect_rename.

Used in service.py:
  - extract_json(text)          — pull JSON from the LLM response;
  - parse_response(text)        — pull (new_label, new_media) out of JSON;
  - validate_label(raw_label)   — sanitize the required label;
  - validate_media(raw_media)   — sanitize the optional SVG icon.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Tuple

from .constants import MAX_LABEL_LEN, MAX_MEDIA_LEN, SVG_HINT_RE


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


# ── Parse ────────────────────────────────────────────────────────────

def parse_response(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract (new_label, new_media) from the model response.

    Tolerates an accidental "css" / "new_id" field — they are ignored,
    we never use the model's CSS or id in this agent.
    """
    if not text:
        return (None, None)

    s = text.strip()

    # strip markdown fence
    if s.startswith("```"):
        nl = s.find("\n")
        if nl != -1:
            s = s[nl + 1:]
        if s.endswith("```"):
            s = s[:-3]
        s = s.strip()

    data = extract_json(s)
    if not isinstance(data, dict):
        return (None, None)

    return (data.get("new_label"), data.get("new_media"))


# ── Validation: label ────────────────────────────────────────────────

def validate_label(raw_label: Any) -> str:
    """Sanitize the required `new_label` field.

    Rules:
      - must be non-empty after stripping;
      - must not exceed MAX_LABEL_LEN chars (cut off with "...");
      - surrounding quotes (single, double, « », “ ”) are stripped —
        models sometimes wrap the label in them.

    Returns the clean label, or "" if the payload is unusable.
    """
    if not raw_label:
        return ""

    s = str(raw_label).strip()
    if not s:
        return ""

    # Strip a matching pair of quotes at both ends.
    pairs = [('"', '"'), ("'", "'"), ("«", "»"), ("“", "”")]
    for open_q, close_q in pairs:
        if s.startswith(open_q) and s.endswith(close_q) and len(s) >= 2:
            s = s[1:-1].strip()
            break

    if not s:
        return ""

    if len(s) > MAX_LABEL_LEN:
        s = s[: MAX_LABEL_LEN - 3] + "..."

    return s


# ── Validation: media ────────────────────────────────────────────────

def validate_media(raw_media: Any) -> str:
    """Sanitize the optional `new_media` field.

    The client can survive without a fresh miniature: if we return an
    empty string, it will reuse the OLD SVG from the previous block.
    So this function is intentionally lax — it only checks that the
    payload looks like an SVG at all.

    Returns the SVG as a string, or "" if the payload is not usable.
    """
    if not raw_media:
        return ""

    s = str(raw_media).strip()
    if not s:
        return ""

    if not SVG_HINT_RE.search(s):
        return ""

    # Collapse internal newlines — the prompt asks for a one-liner but
    # models occasionally emit multi-line SVG.
    s = " ".join(s.split())

    if len(s) > MAX_MEDIA_LEN:
        return ""

    return s