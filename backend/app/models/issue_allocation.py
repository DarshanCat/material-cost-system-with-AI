"""
Issue line allocations: which GRN lot (inward ledger entry) an issue line took its stock from.

APPEND-ONLY, like the stock ledger. A lot is an inward stock ledger entry (a GRN line, an opening balance,
a return, melting stock ...). ISSUE rows take quantity from a lot (positive); REVERSAL rows give it back
(negative) when the issue is reversed. Nothing is ever edited or deleted.

Phase 1 of the Issue Method & GRN Lots design only creates this table; nothing writes to it yet.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

ALLOCATION_KINDS = ("ISSUE", "REVERSAL")


class IssueLineAllocation(Base):
    __tablename__ = "issue_line_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Set for stock taken by a material issue line; empty for waste / audit decreases.
    issue_line_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("material_issue_line_items.id"), nullable=True, index=True
    )
    # The outward (or reversal) stock ledger entry that took / gave back the stock. Always set.
    consumer_entry_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("stock_ledger_entries.id"), nullable=False, index=True
    )
    lot_entry_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("stock_ledger_entries.id"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 4), nullable=False)
    rank_in_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_deviation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # True for rows written by the one-time history backfill (past stock decreases assigned to lots by FIFO).
    is_backfill: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        CheckConstraint("kind IN ('ISSUE', 'REVERSAL')", name="kind_valid"),
        CheckConstraint(
            "(kind = 'ISSUE' AND quantity > 0) OR (kind = 'REVERSAL' AND quantity < 0)",
            name="quantity_sign",
        ),
        Index("ix_issue_line_allocations_line_lot", "issue_line_id", "lot_entry_id"),
    )
