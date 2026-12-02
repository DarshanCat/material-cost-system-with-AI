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
