"""issue method on items and issue line allocations (Phase 1 of Issue Method & GRN Lots)

Revision ID: 020_issue_method_lot_alloc
Revises: 019_oms_rejection_decisions
Create Date: 2026-12-03 12:00:00.000000

* material_items.issue_method  FIFO | LIFO, NOT NULL, DEFAULT 'FIFO' (every existing row becomes FIFO; one fast
  metadata-only column add on PostgreSQL 11+). Nothing reads it for issuing yet.
* issue_line_allocations       NEW table, append-only (PostgreSQL triggers below; SQL frozen inline, a test asserts it
  matches app.db.item_code_guard). Nothing writes to it yet.

No existing row, constraint or ledger table is changed. Deploy order: run this migration BEFORE deploying the backend
that maps material_items.issue_method.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '020_issue_method_lot_alloc'
down_revision: Union[str, None] = '019_oms_rejection_decisions'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "issue_line_allocations"


def _pg_upgrade_sql(table: str) -> list[str]:
    return [
        f"""
    CREATE OR REPLACE FUNCTION {table}_append_only() RETURNS trigger AS $$
    BEGIN
        RAISE EXCEPTION '{table} is append-only: UPDATE, DELETE and TRUNCATE are not permitted (attempted: %)', TG_OP
            USING ERRCODE = 'restrict_violation';
    END;
    $$ LANGUAGE plpgsql
    """,
        f"""
    CREATE TRIGGER trg_{table}_no_update_delete
    BEFORE UPDATE OR DELETE ON {table}
    FOR EACH ROW EXECUTE FUNCTION {table}_append_only()
    """,
        f"""
    CREATE TRIGGER trg_{table}_no_truncate
    BEFORE TRUNCATE ON {table}
    FOR EACH STATEMENT EXECUTE FUNCTION {table}_append_only()
    """,
    ]


def _pg_downgrade_sql(table: str) -> list[str]:
    return [
        f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate ON {table}",
        f"DROP TRIGGER IF EXISTS trg_{table}_no_update_delete ON {table}",
        f"DROP FUNCTION IF EXISTS {table}_append_only()",
    ]


def upgrade() -> None:
    op.add_column(
        'material_items',
        sa.Column('issue_method', sa.String(length=4), nullable=False, server_default='FIFO'),
    )
    op.create_check_constraint(
        op.f('ck_material_items_issue_method_valid'), 'material_items', "issue_method IN ('FIFO', 'LIFO')"
    )

    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('issue_line_id', sa.Integer(), sa.ForeignKey('material_issue_line_items.id'), nullable=False),
        sa.Column('lot_entry_id', sa.Integer(), sa.ForeignKey('stock_ledger_entries.id'), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('quantity', sa.Numeric(15, 4), nullable=False),
        sa.Column('rank_in_order', sa.Integer(), nullable=False),
        sa.Column('is_deviation', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind IN ('ISSUE', 'REVERSAL')", name=op.f('ck_issue_line_allocations_kind_valid')),
        sa.CheckConstraint(
            "(kind = 'ISSUE' AND quantity > 0) OR (kind = 'REVERSAL' AND quantity < 0)",
            name=op.f('ck_issue_line_allocations_quantity_sign'),
        ),
    )
    op.create_index('ix_issue_line_allocations_issue_line_id', TABLE, ['issue_line_id'])
    op.create_index('ix_issue_line_allocations_lot_entry_id', TABLE, ['lot_entry_id'])
    op.create_index('ix_issue_line_allocations_line_lot', TABLE, ['issue_line_id', 'lot_entry_id'])

    if op.get_bind().dialect.name == "postgresql":
        for statement in _pg_upgrade_sql(TABLE):
            op.execute(statement)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for statement in _pg_downgrade_sql(TABLE):
            op.execute(statement)
    op.drop_table(TABLE)
    op.drop_constraint(op.f('ck_material_items_issue_method_valid'), 'material_items', type_='check')
    op.drop_column('material_items', 'issue_method')
