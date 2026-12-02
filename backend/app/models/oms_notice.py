"""
OMS rejection notices (OMS -> MMS, step 1).

When OMS's Material Review Board confirms rejected pieces, OMS sends one notice per MRB ticket. A notice only records
that the lot is coming: it never changes stock. Stores books it later by a GRN (a later step). The MRB id is the
idempotency key, so a notice sent twice is stored once.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class OmsNoticeStatus(str, Enum):
    AWAITING_GRN = "AWAITING_GRN"  # notice received, Stores has not booked the rejection GRN yet
    GRN_DONE = "GRN_DONE"          # Stores booked the rejection GRN (see OmsRejectionGrn)


class OmsRejectionNotice(Base):
    __tablename__ = "oms_rejection_notices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mrb_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    mrb_number: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    work_order_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    part_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    part_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    heat_number: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    pieces: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    defect_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)  # detects "same MRB, different numbers"
    status: Mapped[str] = mapped_column(String(30), nullable=False, default=OmsNoticeStatus.AWAITING_GRN.value, index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    grn: Mapped[Optional["OmsRejectionGrn"]] = relationship("OmsRejectionGrn", back_populates="notice", uselist=False)
    decision: Mapped[Optional["OmsRejectionDecision"]] = relationship("OmsRejectionDecision", back_populates="notice", uselist=False)
    melting_stock: Mapped[Optional["OmsMeltingStock"]] = relationship("OmsMeltingStock", back_populates="notice", uselist=False)


class OmsRejectionGrn(Base):
    """
    Goods receipt of one OMS rejected lot, entered by Stores (pieces counted and weight, both typed by hand).
    One GRN per notice. It is a RECORD ONLY: it does not post to the stock ledger or to costing (a later step adds the
    separate Conversion stock bucket). It is sent to OMS so OMS can show "GRN done"; oms_sync_* tracks that delivery.
    """
    __tablename__ = "oms_rejection_grns"
    __table_args__ = (
        CheckConstraint("pieces_received > 0", name="pieces_positive"),
        CheckConstraint("weight_kg > 0", name="weight_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grn_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    notice_id: Mapped[int] = mapped_column(Integer, ForeignKey("oms_rejection_notices.id"), unique=True, index=True, nullable=False)
    pieces_received: Mapped[int] = mapped_column(Integer, nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    oms_sync_status: Mapped[str] = mapped_column(String(10), nullable=False, default="PENDING", index=True)  # PENDING / SENT
    oms_sync_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    oms_sync_error: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    oms_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    notice: Mapped["OmsRejectionNotice"] = relationship("OmsRejectionNotice", back_populates="grn")


class OmsRejectionDecision(Base):
    """
    What the OMS Planner decided to do with a rejected lot: CONVERSION (pieces become a new work order in OMS) or MELTING
    (the weight goes into MMS stock as rejected material for melting). Sent by OMS once Stores has booked the GRN; one
    decision per lot, never changed afterwards.
    """
    __tablename__ = "oms_rejection_decisions"
    __table_args__ = (CheckConstraint("decision IN ('CONVERSION', 'MELTING')", name="decision_valid"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notice_id: Mapped[int] = mapped_column(Integer, ForeignKey("oms_rejection_notices.id"), unique=True, index=True, nullable=False)
    decision: Mapped[str] = mapped_column(String(12), nullable=False)
    decided_by: Mapped[str] = mapped_column(String(100), nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    conversion_wo_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    destination_part_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    notice: Mapped["OmsRejectionNotice"] = relationship("OmsRejectionNotice", back_populates="decision")


class OmsMeltingStock(Base):
    """
    The posting of a MELTING lot into the MMS stock ledger (one positive ledger entry, in kg, on the configured
    "Rejected Castings for Melting" item). This row exists exactly once per lot and links the lot to its ledger entry, so
    Stores can always trace a kilogram of rejected material back to the OMS work order it came from.
    """
    __tablename__ = "oms_melting_stock"
    __table_args__ = (CheckConstraint("weight_kg > 0", name="weight_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notice_id: Mapped[int] = mapped_column(Integer, ForeignKey("oms_rejection_notices.id"), unique=True, index=True, nullable=False)
    grn_id: Mapped[int] = mapped_column(Integer, ForeignKey("oms_rejection_grns.id"), unique=True, nullable=False)
    material_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("material_items.id"), index=True, nullable=False)
    ledger_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("stock_ledger_entries.id"), unique=True, nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(15, 4), nullable=False)
    pieces: Mapped[int] = mapped_column(Integer, nullable=False)
    posted_by: Mapped[str] = mapped_column(String(100), nullable=False)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    notice: Mapped["OmsRejectionNotice"] = relationship("OmsRejectionNotice", back_populates="melting_stock")
    material_item = relationship("MaterialItem")
    ledger_entry = relationship("StockLedgerEntry")

    @property
    def item_code(self) -> Optional[str]:
        return self.material_item.item_code if self.material_item is not None else None

    @property
    def item_name(self) -> Optional[str]:
        return self.material_item.name if self.material_item is not None else None

    @property
    def ledger_entry_number(self) -> Optional[str]:
        return self.ledger_entry.entry_number if self.ledger_entry is not None else None
