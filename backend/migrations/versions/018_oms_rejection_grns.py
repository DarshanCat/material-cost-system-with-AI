"""OMS rejection GRNs

Revision ID: 018_oms_rejection_grns
Revises: 017_oms_rejection_notices
Create Date: 2026-12-02 15:00:00.000000

Adds one new table (the goods receipt of an OMS rejected lot). No existing table or column is touched, and the
table has no link to the stock ledger or costing.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '018_oms_rejection_grns'
down_revision: Union[str, None] = '017_oms_rejection_notices'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'oms_rejection_grns',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('grn_number', sa.String(length=50), nullable=False),
        sa.Column('notice_id', sa.Integer(), sa.ForeignKey('oms_rejection_notices.id'), nullable=False),
        sa.Column('pieces_received', sa.Integer(), nullable=False),
        sa.Column('weight_kg', sa.Numeric(15, 4), nullable=False),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('created_by', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('oms_sync_status', sa.String(length=10), nullable=False, server_default='PENDING'),
        sa.Column('oms_sync_attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('oms_sync_error', sa.String(length=500), nullable=True),
        sa.Column('oms_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('pieces_received > 0', name=op.f('ck_oms_rejection_grns_pieces_positive')),
        sa.CheckConstraint('weight_kg > 0', name=op.f('ck_oms_rejection_grns_weight_positive')),
    )
    op.create_index('ix_oms_rejection_grns_grn_number', 'oms_rejection_grns', ['grn_number'], unique=True)
    op.create_index('ix_oms_rejection_grns_notice_id', 'oms_rejection_grns', ['notice_id'], unique=True)
    op.create_index('ix_oms_rejection_grns_oms_sync_status', 'oms_rejection_grns', ['oms_sync_status'])


def downgrade() -> None:
    op.drop_table('oms_rejection_grns')
