"""conversion material: item flag, GRN line weight, OMS part link (step 1, nothing reads them for issuing)

Revision ID: 021_conversion_material
Revises: 020_issue_method_lot_alloc
Create Date: 2026-12-03 15:00:00.000000

* material_items.is_conversion_material  BOOLEAN NOT NULL DEFAULT false (every existing row false)
* grn_line_items.weight_kg               NUMERIC(15,3) NULL, informational only
* oms_part_links                         NEW: MMS item <-> OMS part number
* oms_conversion_reservations            NEW: pieces held for an OMS work order / OAR, issued by Stores
Deploy order: run this migration BEFORE deploying the backend that maps these columns.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '021_conversion_material'
down_revision: Union[str, None] = '020_issue_method_lot_alloc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('material_items', sa.Column('is_conversion_material', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('grn_line_items', sa.Column('weight_kg', sa.Numeric(15, 3), nullable=True))
    op.create_table(
        'oms_part_links',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('material_item_id', sa.Integer(), sa.ForeignKey('material_items.id'), nullable=False),
        sa.Column('oms_part_number', sa.String(length=100), nullable=False),
        sa.Column('created_by', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('material_item_id', name=op.f('uq_oms_part_links_material_item_id')),
    )
    op.create_table(
        'oms_conversion_reservations',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('oms_wo_id', sa.String(length=64), nullable=False),
        sa.Column('oms_wo_number', sa.String(length=100), nullable=True),
        sa.Column('oar_reference', sa.String(length=100), nullable=True),
        sa.Column('material_item_id', sa.Integer(), sa.ForeignKey('material_items.id'), nullable=False),
        sa.Column('lot_entry_id', sa.Integer(), sa.ForeignKey('stock_ledger_entries.id'), nullable=False),
        sa.Column('pieces', sa.Numeric(15, 4), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('issue_id', sa.Integer(), sa.ForeignKey('material_issue_headers.id'), nullable=True),
        sa.Column('created_by', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('issued_by', sa.String(length=100), nullable=True),
        sa.Column('issued_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_by', sa.String(length=100), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancel_reason', sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('RESERVED', 'ISSUED', 'CANCELLED')", name=op.f('ck_oms_conversion_reservations_status_valid')),
        sa.CheckConstraint("pieces > 0", name=op.f('ck_oms_conversion_reservations_pieces_positive')),
    )
    for col in ('oms_wo_id', 'oar_reference', 'material_item_id', 'lot_entry_id', 'status'):
        op.create_index(f'ix_oms_conversion_reservations_{col}', 'oms_conversion_reservations', [col])
    op.create_index('ix_oms_part_links_oms_part_number', 'oms_part_links', ['oms_part_number'], unique=True)


def downgrade() -> None:
    op.drop_table('oms_conversion_reservations')
    op.drop_table('oms_part_links')
    op.drop_column('grn_line_items', 'weight_kg')
    op.drop_column('material_items', 'is_conversion_material')
