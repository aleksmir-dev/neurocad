# core/engine/lib/llm/agents/_05_create/state.py

"""PageState — single mutable state for the _05_create agent.

Unlike _04_personal (which has fixed sections and a simple
brief→base→effects pipeline), a landing page has 9 POSSIBLE
sections and the model picks 3–7 of them in the base stage. The
section stage then fills each chosen section one at a time.

Fields:

    html             — full page HTML (after base, grows section by
                       section? no — base returns all sections at
                       once, so html is the full page from the start;
                       section stage only replaces one section in it).
    css_by_section   — per-section CSS. Keys are section names
                       (hero, features, ...). Initialised by base.
    color_hint       — colors the user mentioned in the brief
                       (e.g. "синие и белые"). Optional.
    history          — dialog messages (role/content), replayed by
                       the service on every stage.
    sections         — ordered list of chosen sections (from base).
    section_status   — per-section status: "pending" | "done".
                       The service loops over `sections` until every
                       one is "done".
    brief_ready      — True when the brief stage has enough info
                       (the service moves on to base).
    base_ready       — True when base has produced HTML + CSS
                       (the service moves on to section).
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .constants import SECTION_NAMES


@dataclass
class PageState:
    """HTML + CSS-by-section + dialog history + section progress."""

    html: str = ""
    css_by_section: Dict[str, str] = field(default_factory=dict)
    color_hint: Optional[str] = None
    history: List[dict] = field(default_factory=list)

    sections: List[str] = field(default_factory=list)
    section_status: Dict[str, str] = field(default_factory=dict)

    brief_ready: bool = False
    base_ready: bool = False

    # ------------------------------------------------------------------ #
    # section helpers
    # ------------------------------------------------------------------ #
    def ensure_sections(self) -> None:
        """Make sure css_by_section has a key for every known section
        (empty string if not generated yet). Also normalises
        section_status for the chosen sections."""
        for name in SECTION_NAMES:
            self.css_by_section.setdefault(name, "")

        # Ensure every chosen section has a status.
        for name in self.sections:
            self.section_status.setdefault(name, "pending")

    def next_pending_section(self) -> Optional[str]:
        """Return the first chosen section whose status is not "done",
        or None if all sections are done."""
        for name in self.sections:
            if self.section_status.get(name) != "done":
                return name
        return None

    def mark_section_done(self, name: str) -> None:
        """Mark a section as done (after the section stage)."""
        self.section_status[name] = "done"

    def all_sections_done(self) -> bool:
        """True if every chosen section is done."""
        if not self.sections:
            return False
        return all(
            self.section_status.get(name) == "done"
            for name in self.sections
        )

    # ------------------------------------------------------------------ #
    # serialization
    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict:
        """Serialize for the API response / DB."""
        return {
            "html": self.html,
            "css_by_section": dict(self.css_by_section),
            "color_hint": self.color_hint,
            "history": list(self.history),
            "sections": list(self.sections),
            "section_status": dict(self.section_status),
            "brief_ready": self.brief_ready,
            "base_ready": self.base_ready,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "PageState":
        """Build from a dict (request.state or DB); never raises on None."""
        if not data:
            return cls()
        return cls(
            html=data.get("html") or "",
            css_by_section=dict(data.get("css_by_section") or {}),
            color_hint=data.get("color_hint"),
            history=list(data.get("history") or []),
            sections=list(data.get("sections") or []),
            section_status=dict(data.get("section_status") or {}),
            brief_ready=bool(data.get("brief_ready", False)),
            base_ready=bool(data.get("base_ready", False)),
        )