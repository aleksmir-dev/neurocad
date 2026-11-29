"""add page_chat run_id

Revision ID: 1627a4bdd39f
Revises: a9eb5bb9226e
Create Date: 2026-11-28 22:58:59.000000

Chat messages now remember which Run they belong to. The LLM editor
uses this to resume a multi-step dialog (create / personal / doc /
base / article / update) and to tell a Run marker from a plain
assistant message. NULL means "not tied to a run" (user text, canned
replies) — so the column is nullable and existing rows stay valid.

The index on run_id matches the model declaration
(`mapped_column(..., index=True)`): _find_active_run_id scans the tail
of the history by run_id.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "1627a4bdd39f"
down_revision: Union[str, Sequence[str], None] = "a9eb5bb9226e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "page_chat",
        sa.Column("run_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_page_chat_run_id",
        "page_chat",
        ["run_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_page_chat_run_id", table_name="page_chat")
    op.drop_column("page_chat", "run_id")
