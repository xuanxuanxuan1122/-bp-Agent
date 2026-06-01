"""add performance test runs

Revision ID: 0004_performance_test_runs
Revises: 0003_temporary_conversations
Create Date: 2026-06-01
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0004_performance_test_runs"
down_revision: str | None = "0003_temporary_conversations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "performance_test_runs",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=True),
        sa.Column("scenario", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("total_requests", sa.Integer(), nullable=False),
        sa.Column("concurrency", sa.Integer(), nullable=False),
        sa.Column("auto_cleanup", sa.Boolean(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_performance_test_runs_user_id", "performance_test_runs", ["user_id"])
    op.create_index("ix_performance_test_runs_scenario", "performance_test_runs", ["scenario"])
    op.create_index("ix_performance_test_runs_status", "performance_test_runs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_performance_test_runs_status", table_name="performance_test_runs")
    op.drop_index("ix_performance_test_runs_scenario", table_name="performance_test_runs")
    op.drop_index("ix_performance_test_runs_user_id", table_name="performance_test_runs")
    op.drop_table("performance_test_runs")
