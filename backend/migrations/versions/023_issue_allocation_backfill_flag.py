"""mark allocations written by the one-time history backfill

Revision ID: 023_issue_alloc_backfill
Revises: 022_issue_lot_phase2
Create Date: 2026-12-03 18:00:00.000000

issue_line_allocations.is_backfill BOOLEAN NOT NULL DEFAULT false. The table is append-only and still empty in any
database where this phase has not been used, so this is a metadata-only change. Run before deploying the backend.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '023_issue_alloc_backfill'
down_revision: Union[str, None] = '022_issue_lot_phase2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('issue_line_allocations', sa.Column('is_backfill', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT COUNT(*) FROM issue_line_allocations")).scalar():
        raise RuntimeError("issue_line_allocations holds rows; dropping is_backfill would lose which rows are backfilled. Stop and review.")
    op.drop_column('issue_line_allocations', 'is_backfill')
