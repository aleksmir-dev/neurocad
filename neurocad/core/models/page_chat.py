# neurocad/core/models/page_chat.py

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Text, Integer, DateTime, ForeignKey, Index
from datetime import datetime as dt
from typing import Optional
from .base import Base


class PageChat(Base):
    """
    Chat history with the LLM for a specific page.

    Each row is one message: role + content. Tied to a page
    (page_id). Used in the right-hand panel of the LLM editor.
    """
    __tablename__ = "page_chat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # FK to pages.id — which page this message belongs to.
    page_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pages.id"),
        nullable=False,
    )

    # Sender role:
    #   'user'      — user message
    #   'assistant' — LLM reply
    #   'system'    — system prompt
    role: Mapped[str] = mapped_column(String(20), nullable=False)

    # Message text. Always CLEAN — no technical markers, no
    # prefixes. The user sees exactly this string in the chat.
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Flag: this is a clarifying question from the router
    # (the "administrator" agent).
    #
    #   0 — a regular assistant message (an agent's reply,
    #       a greeting, a result summary, etc.).
    #   1 — the router asked a clarifying question and is
    #       waiting for the user's answer.
    #
    # Purpose: on the NEXT user message, the router reads the
    # recent history and needs to know whether the current
    # message is a REPLY to a previous question or a NEW
    # request. If the last assistant message has is_quest=1,
    # the router treats the incoming text as an answer.
    #
    # The content field stays clean on purpose — we do NOT
    # embed a marker like "[ROUTE-QUESTION]" into the text,
    # because the user would see it as garbage. The flag
    # lives in this separate column instead.
    is_quest: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    # Hypothesis about which agent the router is asking the
    # question FOR. Set on clarifying questions (is_quest=1)
    # and on every assistant message that belongs to an active
    # Run (continuation markers).
    #
    #   "create"       — _05_create (landing page)
    #   "personal"     — _04_personal (portfolio)
    #   "edit"         — _02_edit (selected element)
    #   "doc"          — _06_doc (documentation)
    #   "base"         — _07_base (base template)
    #   "article"      — _08_article (longread)
    #   "update"       — _09_update (whole-page update)
    #   "create-step"  — intermediate steps of _05_create
    #   "none"         — router's canned reply (not a Run)
    #   NULL           — a plain message, not tied to an agent
    #
    # Purpose: _find_active_run_id scans the tail of the history
    # for the last assistant message with a run_id and a known
    # hypothesis. If the hypothesis is one of the above, that
    # run_id is treated as an active Run continuation. If it is
    # something else (e.g. "none"), the message is not a Run
    # marker and the scan continues deeper.
    hypothesis: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
    )

    # Run this message belongs to (Run.id). NULL for messages that
    # are not tied to an agent run (the user's own text, canned
    # replies). Used by _find_active_run_id to resume a multi-step
    # dialog (create / personal / doc / base / article / update).
    run_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        index=True,
    )

    # Model that generated the reply (for assistant messages),
    # e.g. 'deepseek-chat'.
    model: Mapped[Optional[str]] = mapped_column(String(50))

    # Token accounting (for assistant messages).
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer)

    created_at: Mapped[dt] = mapped_column(DateTime, default=dt.now)

    __table_args__ = (
        Index('idx_page_chat_page_id', 'page_id'),
        Index('idx_page_chat_created_at', 'created_at'),
        Index('idx_page_chat_page_created', 'page_id', 'created_at'),
    )