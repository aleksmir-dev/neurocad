# core/engine/lib/llm/agents/_02_edit/state.py

"""EditState — mutable state for the _02_edit agent.

The state lives in Run.state_json and is injected by the dispatcher
(disp/pages.py._run_edit) on every step. The agent itself is
stateless: it reads the state from the request, updates it, and
returns it in the result.

Pipeline flags (in order):

    brief_ready     — the dialog stage has enough info to proceed.
    analysis_done   — the analysis stage has chosen a mode.
    patch_done      — the patch stage has produced HTML / CSS.

Selection fields (source="chat"):

    selector, tag, classes, outer_html — from the WS selection payload.
    before_html — the selected element's original outer HTML
                  (for diff / rollback).
    after_html  — the selected element's new outer HTML (patch result).
    css_patch   — the CSS patch (mode="css" / "mixed") or new effect
                  CSS (source="panel").

Effect fields (source="panel"):

    effect_id, effect_css, effect_label — from the WS payload.

Context:

    current_html, current_css — the page's current HTML/CSS
                                (snapshot at run start).
    history — dialog messages (role/content).

Mode / reason (set by analysis):

    mode   — css / html / svg / text / mixed.
    reason — short debug reason.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .constants import (
    MODE_MIXED,
    SOURCE_CHAT,
    VALID_MODES,
    VALID_SOURCES,
)


@dataclass
class EditState:
    """HTML + CSS + selection + dialog for one edit run."""

    # ---- pipeline flags ----
    brief_ready: bool = False
    analysis_done: bool = False
    patch_done: bool = False

    # ---- mode / reason ----
    mode: str = MODE_MIXED
    reason: Optional[str] = None

    # ---- source ----
    source: str = SOURCE_CHAT

    # ---- selection (source="chat") ----
    selector: Optional[str] = None
    tag: Optional[str] = None
    classes: List[str] = field(default_factory=list)
    outer_html: Optional[str] = None

    before_html: Optional[str] = None
    after_html: Optional[str] = None
    css_patch: Optional[str] = None

    # ---- effect (source="panel") ----
    effect_id: Optional[str] = None
    effect_css: Optional[str] = None
    effect_label: Optional[str] = None

    # ---- context ----
    current_html: Optional[str] = None
    current_css: Optional[str] = None
    history: List[dict] = field(default_factory=list)

    # ------------------------------------------------------------------ #
    # setters
    # ------------------------------------------------------------------ #
    def set_source(self, source: Optional[str]) -> None:
        """Set the source, falling back to chat on unknown values."""
        s = (source or "").strip().lower()
        self.source = s if s in VALID_SOURCES else SOURCE_CHAT

    def set_mode(self, mode: Optional[str]) -> None:
        """Set the mode, falling back to mixed on unknown values."""
        m = (mode or "").strip().lower()
        self.mode = m if m in VALID_MODES else MODE_MIXED

    def set_selection(self, selection: Optional[Dict[str, Any]]) -> None:
        """Populate selection fields from the WS payload."""
        if not selection:
            return
        self.selector = selection.get("selector") or self.selector
        self.tag = selection.get("tag") or self.tag
        classes = selection.get("classes") or []
        if isinstance(classes, list):
            self.classes = [str(c) for c in classes if c]
        self.outer_html = selection.get("outer_html") or self.outer_html

    def has_selection(self) -> bool:
        """True if a selection marker is present."""
        return bool(self.selector) and bool(self.outer_html)

    # ------------------------------------------------------------------ #
    # serialization
    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict:
        """Serialize for the API response / DB."""
        return {
            "brief_ready": self.brief_ready,
            "analysis_done": self.analysis_done,
            "patch_done": self.patch_done,
            "mode": self.mode,
            "reason": self.reason,
            "source": self.source,
            "selector": self.selector,
            "tag": self.tag,
            "classes": list(self.classes),
            "outer_html": self.outer_html,
            "before_html": self.before_html,
            "after_html": self.after_html,
            "css_patch": self.css_patch,
            "effect_id": self.effect_id,
            "effect_css": self.effect_css,
            "effect_label": self.effect_label,
            "current_html": self.current_html,
            "current_css": self.current_css,
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "EditState":
        """Build from a dict (request.state or DB); never raises on None."""
        if not data:
            return cls()
        return cls(
            brief_ready=bool(data.get("brief_ready", False)),
            analysis_done=bool(data.get("analysis_done", False)),
            patch_done=bool(data.get("patch_done", False)),
            mode=data.get("mode") or MODE_MIXED,
            reason=data.get("reason"),
            source=data.get("source") or SOURCE_CHAT,
            selector=data.get("selector"),
            tag=data.get("tag"),
            classes=list(data.get("classes") or []),
            outer_html=data.get("outer_html"),
            before_html=data.get("before_html"),
            after_html=data.get("after_html"),
            css_patch=data.get("css_patch"),
            effect_id=data.get("effect_id"),
            effect_css=data.get("effect_css"),
            effect_label=data.get("effect_label"),
            current_html=data.get("current_html"),
            current_css=data.get("current_css"),
            history=list(data.get("history") or []),
        )