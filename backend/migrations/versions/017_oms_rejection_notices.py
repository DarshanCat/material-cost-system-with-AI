"""OMS rejection notices inbox

Revision ID: 017_oms_rejection_notices
Revises: 016_grn_qa_and_payment
Create Date: 2026-12-02 12:00:00.000000

Adds one new table. No existing table or column is touched, so the running application keeps working before and after.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '017_oms_rejection_notices'
down_revision: Union[str, None] = '016_grn_qa_and_payment'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'oms_rejection_notices',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('mrb_id', sa.String(length=64), nullable=False),
        sa.Column('mrb_number', sa.String(length=50), nullable=False),
        sa.Column('work_order_number', sa.String(length=100), nullable=True),
        sa.Column('part_number', sa.String(length=100), nullable=True),
        sa.Column('part_name', sa.String(length=255), nullable=True),
        sa.Column('heat_number', sa.String(length=100), nullable=True),
        sa.Column('pieces', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('defect_code', sa.String(length=100), nullable=True),
        sa.Column('reviewed_by', sa.String(length=100), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('payload_fingerprint', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='AWAITING_GRN'),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_oms_rejection_notices_mrb_id', 'oms_rejection_notices', ['mrb_id'], unique=True)
    op.create_index('ix_oms_rejection_notices_mrb_number', 'oms_rejection_notices', ['mrb_number'])
    op.create_index('ix_oms_rejection_notices_heat_number', 'oms_rejection_notices', ['heat_number'])
    op.create_index('ix_oms_rejection_notices_status', 'oms_rejection_notices', ['status'])


def downgrade() -> None:
    op.drop_table('oms_rejection_notices')
