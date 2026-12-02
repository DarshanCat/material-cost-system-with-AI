"""OMS rejection decisions and melting stock

Revision ID: 019_oms_rejection_decisions
Revises: 018_oms_rejection_grns
Create Date: 2026-12-03 10:00:00.000000

Two new tables: the Planner's decision for a rejected lot, and the link from a MELTING lot to its stock ledger entry.
No existing table or column is touched.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '019_oms_rejection_decisions'
down_revision: Union[str, None] = '018_oms_rejection_grns'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'oms_rejection_decisions',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('notice_id', sa.Integer(), sa.ForeignKey('oms_rejection_notices.id'), nullable=False),
        sa.Column('decision', sa.String(length=12), nullable=False),
        sa.Column('decided_by', sa.String(length=100), nullable=False),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('conversion_wo_number', sa.String(length=100), nullable=True),
        sa.Column('destination_part_number', sa.String(length=100), nullable=True),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("decision IN ('CONVERSION', 'MELTING')", name=op.f('ck_oms_rejection_decisions_decision_valid')),
    )
    op.create_index('ix_oms_rejection_decisions_notice_id', 'oms_rejection_decisions', ['notice_id'], unique=True)

    op.create_table(
        'oms_melting_stock',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('notice_id', sa.Integer(), sa.ForeignKey('oms_rejection_notices.id'), nullable=False),
        sa.Column('grn_id', sa.Integer(), sa.ForeignKey('oms_rejection_grns.id'), nullable=False),
        sa.Column('material_item_id', sa.Integer(), sa.ForeignKey('material_items.id'), nullable=False),
        sa.Column('ledger_entry_id', sa.Integer(), sa.ForeignKey('stock_ledger_entries.id'), nullable=False),
        sa.Column('weight_kg', sa.Numeric(15, 4), nullable=False),
        sa.Column('pieces', sa.Integer(), nullable=False),
        sa.Column('posted_by', sa.String(length=100), nullable=False),
        sa.Column('posted_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('weight_kg > 0', name=op.f('ck_oms_melting_stock_weight_positive')),
        sa.UniqueConstraint('grn_id', name='uq_oms_melting_stock_grn_id'),
        sa.UniqueConstraint('ledger_entry_id', name='uq_oms_melting_stock_ledger_entry_id'),
    )
    op.create_index('ix_oms_melting_stock_notice_id', 'oms_melting_stock', ['notice_id'], unique=True)
    op.create_index('ix_oms_melting_stock_material_item_id', 'oms_melting_stock', ['material_item_id'])


def downgrade() -> None:
    op.drop_table('oms_melting_stock')
    op.drop_table('oms_rejection_decisions')
