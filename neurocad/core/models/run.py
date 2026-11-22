# neurocad/core/models/run.py

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey, Index
from datetime import datetime as dt
from typing import Optional
from .base import Base


class Run(Base):
    """
    One multi-step LLM generation run.

    Lifecycle:
      pending         → created, nothing started
      planning        → step 1 (plan) is running
      awaiting_answer → the agent (or the router) asked a
                        clarifying question and is waiting for
                        the user's reply
      filling         → step 2 (fill) is running
      effects         → step 3 (effects) is running
      done            → finished successfully, final_html is set
      cancelled       → user pressed Stop
      failed          → error during any step, `error` is set

    Agent ownership
    ---------------
    Every run created by a `lib/llm/agents/_NN_*` agent stores its
    folder name in `agent` (e.g. "_02_edit", "_04_personal").
    Runs created by the legacy `word/llm/agent/*` pipeline leave
    `agent` NULL. The dispatcher uses `agent` to route
    continuations: when the client sends a message and the
    endpoint finds an active run_id in the chat, the dispatcher
    looks up `Run.agent` and calls the corresponding `_run_*`.

    Soft delete
    -----------
    `is_delete` = 0 for live runs, 1 for soft-deleted. Cleanup
    (cleanup_old_runs / _supersede_active_run) sets it to 1
    instead of DELETE, so runs stay inspectable.

    Optimistic lock
    ---------------
    `version` is incremented on every successful save (see
    `_save_run` in the agents). A save that finds
    `WHERE id = :id AND version = :expected` affects 0 rows →
    RuntimeError("CONFLICT"). This prevents two concurrent
    saves from overwriting each other.

    Agent state
    -----------
    `state_json` is the agent's own JSON state — not interpreted
    here. _02_edit stores EditState (brief_ready, analysis_done,
    patch_done, mode, selector, html_patch, css_patch, …);
    _09_update stores UpdateState (layers, sections, new_html,
    new_css, current_html, current_css, …). Every agent owns
    its own shape. The dispatcher treats it as an opaque blob.

    Brief
    -----
    `brief` is a JSON blob collected during the clarification
    dialog of an agent that asks questions before doing work
    (legacy create_page). New agents (post-22.10) store their
    clarification state in `state_json`, not `brief`. `brief` is
    kept for backward compatibility with the legacy pipeline.
    """
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Which page this run belongs to
    page_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pages.id"),
        nullable=False,
    )

    # Who started it (superadmin)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    )

    # Which agent owns this run: "_02_edit", "_04_personal", …
    # NULL for legacy runs created by word/llm/agent/*.
    agent: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Lifecycle
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Optimistic lock — incremented on every successful save.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Soft delete — 1 = deleted, 0 = live.
    is_delete: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Input
    user_message: Mapped[str] = mapped_column(Text, nullable=False)
    block_catalog: Mapped[Optional[str]] = mapped_column(Text)  # JSON

    # Intermediate results
    plan: Mapped[Optional[str]] = mapped_column(Text)           # JSON
    filled: Mapped[Optional[str]] = mapped_column(Text)         # JSON
    effects: Mapped[Optional[str]] = mapped_column(Text)        # JSON

    # Agent-specific JSON state (EditState, UpdateState, …).
    # Opaque to the model layer — the owning agent interprets it.
    state_json: Mapped[Optional[str]] = mapped_column(Text)     # JSON

    # Clarification dialog (legacy create_page). New agents use
    # state_json instead.
    brief: Mapped[Optional[str]] = mapped_column(Text)          # JSON

    # Final result
    final_html: Mapped[Optional[str]] = mapped_column(Text)
    message: Mapped[Optional[str]] = mapped_column(Text)
    error: Mapped[Optional[str]] = mapped_column(Text)

    # Audit
    created_at: Mapped[dt] = mapped_column(DateTime, default=dt.now)
    updated_at: Mapped[dt] = mapped_column(
        DateTime, default=dt.now, onupdate=dt.now
    )

    __table_args__ = (
        Index('idx_runs_page_id', 'page_id'),
        Index('idx_runs_user_id', 'user_id'),
        Index('idx_runs_agent', 'agent'),
        Index('idx_runs_is_delete', 'is_delete'),
        Index('idx_runs_status', 'status'),
        Index('idx_runs_page_status', 'page_id', 'status'),
        Index('idx_runs_agent_status', 'agent', 'status'),
    )