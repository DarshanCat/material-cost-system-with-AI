from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class ConversionLot(BaseModel):
    lot_entry_id: int
    grn_number: str
    received_date: date
    pieces_in: Decimal
    pieces_remaining: Decimal
    pieces_reserved: Decimal = Decimal("0")
    pieces_available: Decimal = Decimal("0")     # remaining minus reserved
    weight_kg_on_grn: Optional[Decimal] = None   # for the whole GRN line, information only
    rate_ex_gst: Optional[Decimal] = None


class ConversionStockItem(BaseModel):
    item_id: int
    item_code: str
    item_name: str
    oms_part_number: Optional[str] = None
    uom_code: Optional[str] = None
    pieces_available: Decimal
    lots: List[ConversionLot]


class ConversionStockResponse(BaseModel):
    items: List[ConversionStockItem]


class ReservationLineIn(BaseModel):
    oms_part_number: str
    lot_entry_id: int
    pieces: int = Field(..., gt=0)


class ReservationIn(BaseModel):
    oms_wo_id: str = Field(..., min_length=1, max_length=64)
    oms_wo_number: Optional[str] = Field(None, max_length=100)
    oar_reference: Optional[str] = Field(None, max_length=100)
    lines: List[ReservationLineIn] = Field(..., min_length=1)


class ReservationOut(BaseModel):
    id: int
    oms_wo_id: str
    oms_wo_number: Optional[str] = None
    oar_reference: Optional[str] = None
    material_item_id: int
    item_code: Optional[str] = None
    item_name: Optional[str] = None
    lot_entry_id: int
    grn_number: Optional[str] = None
    pieces: Decimal
    status: str
    issue_id: Optional[int] = None
    issue_slip_number: Optional[str] = None
    issued_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    created_at: datetime


class ReservationCancelIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class ReservationIssueIn(BaseModel):
    receiving_department_id: int
    issue_date: Optional[date] = None
