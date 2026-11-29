# core/engine/lib/llm/agents/_08_article/html_ops.py

"""HTML helpers: extract / replace a section by name.

Copy of _04_personal/html_ops.py — self-contained so _08_article does
not depend on another agent.

A "section" is identified by its class name: `<article class="article">`
or `<footer class="footer">`. The tag is guessed from the section
name (article → <article>, footer → <footer>, header → <header>, …;
otherwise <section>).

`extract_section(html, name)` returns the outer HTML of the section
(with its tag), or None if it is not found. Nesting depth is tracked
so a section containing other nested tags is captured whole.

`replace_section(html, name, new_html)` replaces the section in the
page. Raises ValueError if the section is not found — the caller
(service) turns that into a stage error.
"""

import re
from typing import Optional


# Section names that are rendered with a non-<section> root tag.
_TAG_BY_NAME = {
    "footer":  "footer",
    "header":  "header",
    "nav":     "nav",
    "aside":   "aside",
    "main":    "main",
    "article": "article",
}


def _guess_tag(section: str) -> str:
    """Return the expected root tag for a section name."""
    return _TAG_BY_NAME.get(section, "section")


def _open_tag_re(section: str, tag: str) -> re.Pattern:
    """Match an opening tag whose class attribute contains the section name."""
    return re.compile(
        rf"<{tag}\b[^>]*\bclass\s*=\s*(['\"])(?:(?!\1).)*\b{re.escape(section)}\b(?:(?!\1).)*\1[^>]*>",
        re.IGNORECASE,
    )


def _tag_open_re(tag: str) -> re.Pattern:
    """Match any opening tag of the given name."""
    return re.compile(rf"<{tag}\b", re.IGNORECASE)


def _tag_close_re(tag: str) -> re.Pattern:
    """Match any closing tag of the given name."""
    return re.compile(rf"</{tag}\s*>", re.IGNORECASE)


def _extract_with_tag(html: str, section: str, tag: str) -> Optional[str]:
    """Try to extract a section assuming the given root tag."""
    m = _open_tag_re(section, tag).search(html)
    if not m:
        return None

    open_re = _tag_open_re(tag)
    close_re = _tag_close_re(tag)

    depth = 1
    pos = m.end()
    while depth > 0:
        nxt_close = close_re.search(html, pos)
        if nxt_close is None:
            return None
        nxt_open = open_re.search(html, pos)
        if nxt_open is not None and nxt_open.start() < nxt_close.start():
            depth += 1
            pos = nxt_open.end()
        else:
            depth -= 1
            pos = nxt_close.end()
            if depth == 0:
                return html[m.start():pos]
    return None


def extract_section(
    html: str,
    section: str,
    tag: Optional[str] = None,
) -> Optional[str]:
    """Return outer HTML of the section, or None.

    `tag` is optional. When omitted, the tag is guessed from the
    section name (article/footer/header/nav/aside/main → same tag,
    else 'section'). If the guessed tag does not match, both
    'section' and 'footer' are tried as a fallback, so a model that
    wrapped a footer into a plain <section> is still handled.
    """
    if not html:
        return None

    candidates = []
    if tag:
        candidates.append(tag)
    else:
        candidates.append(_guess_tag(section))
        # Agents emit <main>, <aside>, <header> etc. for some sections
        # ("content" → <main data-slot="content">, "sidebar" → <aside>).
        for fallback in ("section", "footer", "main", "aside", "header", "nav"):
            if fallback not in candidates:
                candidates.append(fallback)

    for t in candidates:
        found = _extract_with_tag(html, section, t)
        if found is not None:
            return found
    return None


def replace_section(
    html: str,
    section: str,
    new_html: str,
    tag: Optional[str] = None,
) -> str:
    """Replace the section in `html`; raise ValueError if not found."""
    old = extract_section(html, section, tag=tag)
    if old is None:
        raise ValueError(f"Секция '{section}' не найдена в текущем HTML")
    return html.replace(old, new_html, 1)