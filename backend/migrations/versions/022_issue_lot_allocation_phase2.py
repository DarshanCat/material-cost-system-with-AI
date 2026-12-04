"""Phase 2 of Issue Method & GRN Lots: lot choice on issue lines, allocations keyed by the consuming ledger entry

Revision ID: 022_issue_lot_phase2
Revises: 021_conversion_material
Create Date: 2026-12-03 15:00:00.000000

* material_issue_line_items: + method_applied, method_override_reason, lot_selection (all nullable, nothing backfilled).
* issue_line_allocations: issue_line_id becomes nullable (waste and audit decreases have no issue line) and a new
  column consumer_entry_id (the outward / reversal ledger entry) is added. The table must still be EMPTY: nothing
  wrote to it before this phase (the migration refuses to run otherwise rather than guess values).

Nothing existing is changed in meaning. Run before deploying the backend that maps these columns.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '022_issue_lot_phase2'
down_revision: Union[str, None] = '021_conversion_material'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "issue_line_allocations"


def upgrade() -> None:
    op.add_column('material_issue_line_items', sa.Column('method_applied', sa.String(length=4), nullable=True))
    op.add_column('material_issue_line_items', sa.Column('method_override_reason', sa.Text(), nullable=True))
    op.add_column('material_issue_line_items', sa.Column('lot_selection', sa.Text(), nullable=True))

    bind = op.get_bind()
    if bind.execute(sa.text(f"SELECT COUNT(*) FROM {TABLE}")).scalar():
        raise RuntimeError(f"{TABLE} already holds rows; consumer_entry_id cannot be derived safely. Stop and review.")
    op.alter_column(TABLE, 'issue_line_id', existing_type=sa.Integer(), nullable=True)
    op.add_column(TABLE, sa.Column(
        'consumer_entry_id', sa.Integer(), sa.ForeignKey('stock_ledger_entries.id'), nullable=False))
    op.create_index('ix_issue_line_allocations_consumer_entry_id', TABLE, ['consumer_entry_id'])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text(f"SELECT COUNT(*) FROM {TABLE}")).scalar():
        raise RuntimeError(f"{TABLE} holds rows; downgrading would lose lot allocations. Stop and review.")
    op.drop_index('ix_issue_line_allocations_consumer_entry_id', table_name=TABLE)
    op.drop_column(TABLE, 'consumer_entry_id')
    op.alter_column(TABLE, 'issue_line_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('material_issue_line_items', 'lot_selection')
    op.drop_column('material_issue_line_items', 'method_override_reason')
    op.drop_column('material_issue_line_items', 'method_applied')
