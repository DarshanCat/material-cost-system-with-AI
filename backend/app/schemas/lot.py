from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel


class LotOmsDetail(BaseModel):
    """Only for melting stock that came from an OMS rejection lot (Sheet 8)."""
    rejection_grn_number: str
    mrb_number: str
    work_order_number: Optional[str] = None
    part_number: Optional[str] = None
    heat_number: Optional[str] = None
    pieces: int


class StockLot(BaseModel):
    lot_entry_id: int
    entry_number: str
    # GRN number for GRN lots; the source document number for returns, melting stock, opening balances and so on.
    source_document_type: str
    source_document_number: str
    movement_type: str
    received_date: date
    posted_at: datetime
    quantity_in: Decimal
    quantity_reversed: Decimal      # negative or zero: a reversed GRN closes its lot
    quantity_allocated: Decimal     # net of issue reversals
    quantity_remaining: Decimal
    rate_ex_gst: Optional[Decimal] = None   # GRN lots only; None means "no rate"
    qa_result: Optional[str] = None         # GRN lots only
    qa_warning: bool = False                # true when accepted with conditions
    rank: int                               # position in the method's order, starting at 1
    oms: Optional[LotOmsDetail] = None


class ItemLotsResponse(BaseModel):
    item_id: int
    item_code: str
    item_name: str
    uom_code: Optional[str] = None
    master_method: str
    method: str
    # True when issuing must name GRN lots (the server switch is on); the screen shows the lot picker only then.
    lots_required: bool = False
    lots: List[StockLot]
    lots_remaining_total: Decimal
    item_balance: Decimal
    # Stock issued before this feature carries no lot, so until the history backfill (Phase 4) lot totals can be
    # higher than the real balance. False means: do not treat lot remaining as authoritative yet.
    lots_match_balance: bool
    unallocated_quantity: Decimal   # lots_remaining_total - item_balance
