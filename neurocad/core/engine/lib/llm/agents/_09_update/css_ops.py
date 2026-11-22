# core/engine/lib/llm/agents/_09_update/css_ops.py

"""CSS helpers: marker-based effect blocks, strip, collect, upsert.

Copy of _05_create/css_ops.py with one important extension:
  strip_effects(css, section=None)

  - section=None  → strip ALL fx-blocks (behaviour of _05_create);
  - section="hero" → strip ONLY the fx-block of that section
                    (for _09_update, where the effects stage needs
                    the "clean" CSS of the section being edited,
                    not of the whole page).

Used in _09_update/service.py:
  - upsert_effects(css, section, new_css, mode) — insert / replace
    the effects block for a section;
  - strip_effects(css, section) — remove the effects block (of the
    given section, or all if section=None);
  - collect_css(css_by_section, order) — join per-section CSS into
    one string (used only by the styles stage as a fallback when
    there is no `new_css` yet — normally the styles stage returns
    the whole CSS directly).
"""

import re
from typing import Dict, Iterable, List, Optional

from .constants import FX_MARKER_START, FX_MARKER_END


def _start(section: str) -> str:
    """Render the start marker for a section."""
    return FX_MARKER_START.format(section=section)


def _end(section: str) -> str:
    """Render the end marker for a section."""
    return FX_MARKER_END.format(section=section)


def _block_re(section: str) -> re.Pattern:
    """Regex matching the whole effects block of a section."""
    s = re.escape(section)
    return re.compile(rf"/\* fx:{s}:start \*/.*?/\* fx:{s}:end \*/", re.DOTALL)


def upsert_effects(
    css: str,
    section: str,
    new_css: str,
    mode: str = "replace",
) -> str:
    """Insert or replace the effects block for a section.

    - mode="replace": the whole fx-block of the section is replaced
      with the new one;
    - mode="append":  the new CSS is inserted inside the existing
      block, before the :end marker.
    """
    current = css or ""
    new_css = (new_css or "").strip()
    start, end = _start(section), _end(section)

    if start in current:
        if mode == "replace":
            block = f"{start}\n{new_css}\n{end}"
            return _block_re(section).sub(block, current, count=1)
        # append — insert inside the existing block, before :end
        return current.replace(end, f"{new_css}\n{end}", 1)

    block = f"{start}\n{new_css}\n{end}"
    if not current.strip():
        return block
    return current.rstrip() + "\n\n" + block


def strip_effects(
    css: str,
    section: Optional[str] = None,
) -> str:
    """Return section CSS without effects blocks (base only).

    - section=None  → strip ALL fx-blocks (behaviour of _05_create);
    - section="hero" → strip ONLY the fx-block of that section
                      (for _09_update, where the effects stage
                      needs the "clean" CSS of the section being
                      edited, not of the whole page).
    """
    if not css:
        return ""
    if section:
        s = re.escape(section)
        return re.sub(
            rf"/\* fx:{s}:start \*/.*?/\* fx:{s}:end \*/",
            "",
            css,
            flags=re.DOTALL,
        ).strip()
    return re.sub(
        r"/\* fx:[\w-]+:start \*/.*?/\* fx:[\w-]+:end \*/",
        "",
        css,
        flags=re.DOTALL,
    ).strip()


def collect_css(
    css_by_section: Dict[str, str],
    order: Iterable[str],
) -> str:
    """Join per-section CSS into one string, in the given order.

    Used by the styles stage as a fallback when there is no
    `new_css` yet. Normally the styles stage returns the whole
    page CSS directly, so this helper is rarely called.
    """
    parts: List[str] = []
    for name in order:
        chunk = (css_by_section or {}).get(name, "")
        if chunk and chunk.strip():
            parts.append(chunk.strip())
    return "\n\n".join(parts)