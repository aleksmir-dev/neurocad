# core/engine/lib/llm/agents/_09_update/state.py

"""UpdateState — mutable state for the _09_update agent.

Unlike _05_create / _06_doc / _07_base / _08_article (which work with
per-section `css_by_section`), _09_update works with TWO documents:

    current_html / current_css — the page as it was at the moment
                                 the update started. Never mutated.

    new_html / new_css         — the accumulated result of the
                                 update: after each step (styles /
                                 effects / content / svg) these are
                                 replaced with the new value. When
                                 the pipeline is done, `new_html` /
                                 `new_css` are the final result.

Layers and sections (chosen by the detect stage):

    layers       — ordered list of layers to process (subset of
                   VALID_LAYERS: styles / effects / content / svg);
    sections     — ordered list of sections to process (from the
                   page, in visual order);
    layer_status — per-layer status:
                     "pending" — not started;
                     "running" — in progress (some sections done);
                     "done"    — fully processed.

Per-section progress is derived, not stored: for effects / content
/ svg, the loop in `disp/pages.py._run_update` walks `sections` in
order, and marks the layer "done" when the last section is
finished.

Stage flags:

    brief_ready  — True when the brief stage has enough info to
                   proceed to detect;
    detect_done  — True when the detect stage has chosen the layers
                   and sections to work with.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .constants import VALID_LAYERS


@dataclass
class UpdateState:
    """Two-document state for the whole-page update agent."""

    # ---- original page (never mutated) ----
    current_html: str = ""
    current_css: str = ""

    # ---- accumulated result (starts as a copy of the original) ----
    new_html: str = ""
    new_css: str = ""

    # ---- detect stage output ----
    layers: List[str] = field(default_factory=list)
    sections: List[str] = field(default_factory=list)

    # ---- per-layer status ----
    layer_status: Dict[str, str] = field(default_factory=dict)

    # ---- per-section status (effects / content / svg) ----
    section_status: Dict[str, str] = field(default_factory=dict)

    # ---- stage flags ----
    brief_ready: bool = False
    detect_done: bool = False

    # ---- dialog history (same convention as other agents) ----
    history: List[dict] = field(default_factory=list)

    # ---- misc carried from the brief ----
    color_hint: Optional[str] = None

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    def ensure_layers(self) -> None:
        """Make sure layer_status has a key for every chosen layer.

        Unknown layers (not in VALID_LAYERS) are ignored.
        """
        for name in self.layers:
            if name in VALID_LAYERS:
                self.layer_status.setdefault(name, "pending")

    def next_pending_layer(self) -> Optional[str]:
        """Return the first chosen layer whose status is not "done".

        A layer with status "pending" or "running" is returned — the
        caller (disp/pages.py) decides what to do next based on
        `sections` for that layer.

        `styles` has no sections — it is a single step. Once it is
        marked "done", it is skipped.
        """
        for name in self.layers:
            if name not in VALID_LAYERS:
                continue
            status = self.layer_status.get(name, "pending")
            if status != "done":
                return name
        return None

    def mark_layer_done(self, name: str) -> None:
        """Mark a layer as done."""
        self.layer_status[name] = "done"

    def mark_layer_running(self, name: str) -> None:
        """Mark a layer as running (some sections done)."""
        if self.layer_status.get(name) != "done":
            self.layer_status[name] = "running"

    def all_layers_done(self) -> bool:
        """True if every chosen layer is done."""
        if not self.layers:
            return False
        for name in self.layers:
            if name not in VALID_LAYERS:
                continue
            if self.layer_status.get(name, "pending") != "done":
                return False
        return True

    def set_new_html(self, html: Optional[str]) -> None:
        """Replace new_html with the given value (None → no-op)."""
        if html is not None:
            self.new_html = html

    def set_new_css(self, css: Optional[str]) -> None:
        """Replace new_css with the given value (None → no-op)."""
        if css is not None:
            self.new_css = css

    def reset_to_current(self) -> None:
        """Reset new_html / new_css to the original page.

        Called on the first step of a new run (in service.generate),
        so the accumulated result starts as a copy of the original.
        """
        self.new_html = self.current_html
        self.new_css = self.current_css

    # ------------------------------------------------------------------ #
    # serialization
    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict:
        """Serialize for the API response / DB."""
        return {
            "current_html": self.current_html,
            "current_css": self.current_css,
            "new_html": self.new_html,
            "new_css": self.new_css,
            "layers": list(self.layers),
            "sections": list(self.sections),
            "layer_status": dict(self.layer_status),
            "section_status": dict(self.section_status),
            "brief_ready": self.brief_ready,
            "detect_done": self.detect_done,
            "history": list(self.history),
            "color_hint": self.color_hint,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "UpdateState":
        """Build from a dict (request.state or DB); never raises on None."""
        if not data:
            return cls()
        return cls(
            current_html=data.get("current_html") or "",
            current_css=data.get("current_css") or "",
            new_html=data.get("new_html") or "",
            new_css=data.get("new_css") or "",
            layers=list(data.get("layers") or []),
            sections=list(data.get("sections") or []),
            layer_status=dict(data.get("layer_status") or {}),
            section_status=dict(data.get("section_status") or {}),
            brief_ready=bool(data.get("brief_ready", False)),
            detect_done=bool(data.get("detect_done", False)),
            history=list(data.get("history") or []),
            color_hint=data.get("color_hint"),
        )

    # ------------------------------------------------------------------ #
    # PageState-compatible surface (used by disp/pages.py)
    # ------------------------------------------------------------------ #
    #: ``_run_stateful_agent`` passes stage="base" where this agent
    #: calls it "detect"; the alias keeps both conventions working.
    @property
    def base_ready(self) -> bool:
        """Alias of detect_done (the dispatcher's name for it)."""
        return self.detect_done

    @base_ready.setter
    def base_ready(self, value: bool) -> None:
        self.detect_done = bool(value)

    @property
    def html(self) -> str:
        """The accumulated page HTML (dispatcher's name for new_html)."""
        return self.new_html or self.current_html

    @html.setter
    def html(self, value: str) -> None:
        self.new_html = value or ""

    @property
    def css_by_section(self) -> Dict[str, str]:
        """Per-key view of the page CSS.

        The update agent works with ONE global CSS document, while
        ``_run_stateful_agent`` reads CSS per section name. The whole
        document is exposed under every chosen section key (the
        dispatcher's ``final_css`` join de-duplicates by falling back
        to ``new_css`` when the join is empty or by taking the first
        non-empty chunk).

        Callers that need the real CSS use ``new_css``.
        """
        css = self.new_css or ""
        if not css.strip():
            return {}
        # Only the first key carries the document: the same CSS is
        # global, and repeating it per section would duplicate it in
        # the dispatcher's join.
        keys = list(self.sections or [""])
        return {keys[0]: css} if keys else {}

    @css_by_section.setter
    def css_by_section(self, value: Dict[str, str]) -> None:
        self.new_css = "\n\n".join(
            chunk for chunk in (value or {}).values() if chunk and chunk.strip()
        )

    def next_pending_section(self) -> Optional[str]:
        """Return the first unfinished step key ("<layer>:<section>")."""
        for step in self._step_queue():
            layer, sep, _section = step.partition(":")
            if self.layer_status.get(layer, "pending") == "done":
                continue
            if sep and self.section_status.get(step) == "done":
                continue
            return step
        return None

    def mark_section_done(self, name: str) -> None:
        """Mark a step key ("effects:hero") as done.

        Progress is tracked per (layer, section) pair, because the same
        section is processed by several layers (effects → content → svg).
        A bare section name marks every layer step of that section.
        A bare layer name is ignored — layers are advanced by the
        service via ``mark_layer_done``.
        """
        if not name:
            return
        layer, sep, section = name.partition(":")
        if sep and layer and section:
            self.section_status[name] = "done"
            return
        if name in VALID_LAYERS:
            return
        for item in self._step_queue():
            if item.endswith(f":{name}"):
                self.section_status[item] = "done"
        self.section_status.setdefault(name, "done")

    def all_sections_done(self) -> bool:
        """True when every step of the queue is finished."""
        if not self._step_queue():
            return False
        return self.next_pending_section() is None

    def _step_queue(self) -> List[str]:
        """Flat step queue: "styles" or "<layer>:<section>"."""
        steps: List[str] = []
        for layer in self.layers:
            if layer not in VALID_LAYERS:
                continue
            if layer == "styles":
                steps.append("styles")
                continue
            for section in self.sections:
                steps.append(f"{layer}:{section}")
        return steps
