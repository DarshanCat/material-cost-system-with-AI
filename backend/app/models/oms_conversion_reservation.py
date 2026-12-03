"""
Pieces of conversion material held for an OMS work order. OMS (the Planner) creates the reservation, Stores issues it.
A reservation never changes the ledger; the issue does. OAR and work order are references owned by OMS.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

RESERVED, ISSUED, CANCELLED = "RESERVED", "ISSUED", "CANCELLED"


class OmsConversionReservation(Base):
    __tablename__ = "oms_conversion_reservations"
    __table_args__ = (
        CheckConstraint("status IN ('RESERVED', 'ISSUED', 'CANCELLED')", name="status_valid"),
        CheckConstraint("pieces > 0", name="pieces_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    oms_wo_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    oms_wo_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    oar_reference: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    material_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("material_items.id"), index=True, nullable=False)
    lot_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("stock_ledger_entries.id"), index=True, nullable=False)
    pieces: Mapped[Decimal] = mapped_column(Numeric(15, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default=RESERVED, index=True)
    issue_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("material_issue_headers.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    issued_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
