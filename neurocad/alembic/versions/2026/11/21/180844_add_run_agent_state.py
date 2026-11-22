"""add run.agent / is_delete / version / state_json

Revision ID: 2d50d947e5af
Revises: 15be507934bc
Create Date: 2026-11-21 18:08:44.359541

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "2d50d947e5af"
down_revision: Union[str, Sequence[str], None] = "15be507934bc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    Extends `runs` with four columns used by the post-22.10
    lib/llm/agents pipeline:

    - `agent` (String(64), nullable) — folder name of the owning
      agent ("_02_edit", "_04_personal", …). NULL for legacy runs
      created by word/llm/agent/*. The dispatcher uses it to route
      continuations: a client message with run_id is sent to the
      agent that owns the run, without re-running the router.

    - `version` (Integer, NOT NULL, default 0) — optimistic lock.
      Every successful save increments it (UPDATE ... WHERE
      version = :expected). A rowcount of 0 means CONFLICT and
      aborts the save, so two concurrent saves cannot overwrite
      each other.

    - `is_delete` (Integer, NOT NULL, default 0) — soft delete.
      Cleanup (cleanup_old_runs / _supersede_active_run) sets it
      to 1 instead of DELETE. Queries filter WHERE is_delete = 0.

    - `state_json` (Text, nullable) — agent-specific JSON state
      (EditState, UpdateState, …). The model layer treats it as an
      opaque blob; only the owning agent interprets it. Legacy
      `brief` stays for the old pipeline.

    SQLite specifics:

    1. NOT NULL columns on a non-empty table require a
       server_default. We set `server_default="0"` for version /
       is_delete. SQLite cannot DROP DEFAULT afterwards, but
       leaving it is harmless — the ORM always sets the value on
       INSERT, so the default is only a migration-time safety net.

    2. The `runs` table is not rebuilt (no constraint changes), so
       plain `op.add_column` is enough — no batch_alter_table
       needed.

    3. `op.create_index` works normally on SQLite.
    """

    op.add_column(
        "runs",
        sa.Column("agent", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "runs",
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "runs",
        sa.Column(
            "is_delete",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "runs",
        sa.Column("state_json", sa.Text(), nullable=True),
    )

    op.create_index("idx_runs_agent", "runs", ["agent"], unique=False)
    op.create_index(
        "idx_runs_is_delete", "runs", ["is_delete"], unique=False,
    )
    op.create_index(
        "idx_runs_agent_status", "runs", ["agent", "status"], unique=False,
    )


def downgrade() -> None:
    """Downgrade schema.

    Reverses the upgrade: drops the indexes and the four columns.
    The data (agent names, state blobs, version counters) is lost —
    downgrade is intended for development rollbacks only.
    """
    op.drop_index("idx_runs_agent_status", table_name="runs")
    op.drop_index("idx_runs_is_delete", table_name="runs")
    op.drop_index("idx_runs_agent", table_name="runs")

    op.drop_column("runs", "state_json")
    op.drop_column("runs", "is_delete")
    op.drop_column("runs", "version")
    op.drop_column("runs", "agent")