"""
Pydantic Schemas for Material Issues.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.issue import IssueStatus


class MaterialIssueLineItemBase(BaseModel):
    line_number: int = Field(..., ge=1)
    material_item_id: int
    uom_id: int
    quantity: Decimal = Field(..., gt=0)
    remarks: Optional[str] = None


class IssueLotPick(BaseModel):
    """Stores' choice of how much to take from one GRN lot (an inward ledger entry from GET /items/{id}/lots)."""
    lot_entry_id: int
    quantity: Decimal = Field(..., gt=0)


class MaterialIssueLineItemCreate(MaterialIssueLineItemBase):
    # All optional and only accepted when GRN lot selection is switched on (ISSUE_LOT_ALLOCATION_ENABLED).
    # Leave them out to take the proposal of the item's FIFO/LIFO method.
    method: Optional[str] = Field(None, max_length=4, description="FIFO or LIFO for this line; default is the item's method")
    override_reason: Optional[str] = Field(None, max_length=1000, description="Required when the lots differ from the master method's proposal")
    allocations: Optional[List[IssueLotPick]] = Field(None, description="Lots to take from; quantities must add up to the line quantity")


class IssueLineLotRead(BaseModel):
    lot_entry_id: int
    source_document_number: str          # the GRN number (or the source document of a return / melting lot)
    quantity: Decimal
    rank: Optional[int] = None
    is_deviation: Optional[bool] = None
    recorded: bool                       # false = still only Stores' choice on a draft; true = saved when posted


class MaterialIssueLineItemResponse(MaterialIssueLineItemBase):
    id: int
    issue_id: int
    method_applied: Optional[str] = None
    method_override_reason: Optional[str] = None
    lots: List[IssueLineLotRead] = []
    item_code: Optional[str] = None
    item_name: Optional[str] = None
    uom_code: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class IssueAuditLogResponse(BaseModel):
    id: int
    action: str
    from_status: Optional[str] = None
    to_status: str
    actor_id: str
    comments: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class MaterialIssueCreate(BaseModel):
    issue_date: date
    issuing_department_id: int
    receiving_department_id: int
    heat_reference_number: Optional[str] = None
    notes: Optional[str] = None
    lines: List[MaterialIssueLineItemCreate] = Field(..., min_length=1)

    @field_validator("heat_reference_number")
    @classmethod
    def normalize_heat_number(cls, v: Optional[str]) -> Optional[str]:
        if v:
            clean = v.strip().upper()
            if not clean.startswith("H-") and not clean.startswith("HEAT-"):
                return f"H-{clean}"
            return clean
        return None


class MaterialIssueUpdate(BaseModel):
    issue_date: Optional[date] = None
    issuing_department_id: Optional[int] = None
    receiving_department_id: Optional[int] = None
    heat_reference_number: Optional[str] = None
    notes: Optional[str] = None
    lines: Optional[List[MaterialIssueLineItemCreate]] = None


class MaterialIssueResponse(BaseModel):
    id: int
    issue_slip_number: str
    issue_date: date
    issuing_department_id: int
    issuing_department_name: Optional[str] = None
    receiving_department_id: int
    receiving_department_name: Optional[str] = None
    heat_reference_number: Optional[str] = None
    notes: Optional[str] = None
    status: str
    created_by: str
    created_at: datetime
    updated_at: datetime
    lines: List[MaterialIssueLineItemResponse] = []
    audit_logs: List[IssueAuditLogResponse] = []
    validation_warnings: List[str] = []

    model_config = ConfigDict(from_attributes=True)


class IssueStatusAction(BaseModel):
    comments: Optional[str] = None


class IssueDeviationRow(BaseModel):
    issue_id: int
    issue_slip_number: str
    issue_date: date
    status: str                        # a REVERSED slip stays listed, marked as such
    issued_by: str
    line_number: int
    item_id: int
    item_code: str
    item_name: str
    uom_code: Optional[str] = None
    lot_entry_id: int
    lot_number: str                    # the GRN (or other source document) the stock was taken from
    quantity: Decimal
    method_applied: Optional[str] = None
    master_method: str                 # the item's method today
    reason: Optional[str] = None
    recorded_at: datetime


class IssueDeviationReport(BaseModel):
    rows: List[IssueDeviationRow]
    slips: int
    lines: int
    total_quantity: Decimal
    truncated: bool = False


class HeatGrnTraceRow(BaseModel):
    issue_id: int
    issue_slip_number: str
    issue_date: date
    line_number: int
    item_id: int
    item_code: str
    item_name: str
    uom_code: Optional[str] = None
    lot_entry_id: int
    lot_number: str                      # GRN number (or the source document of a return / melting lot)
    lot_source_type: str                 # GRN, OMS_REJECTION, OPENING_BALANCE, ...
    received_date: date
    supplier: Optional[str] = None       # GRN lots only
    vendor_invoice_no: Optional[str] = None
    quantity: Decimal                    # net of reversals
    rate_ex_gst: Optional[Decimal] = None
    lot_value: Optional[Decimal] = None  # quantity x rate; empty when the lot has no rate
    qa_result: Optional[str] = None
    is_deviation: bool = False
    is_backfill: bool = False


class HeatUntracedLine(BaseModel):
    issue_slip_number: str
    issue_date: date
    item_code: str
    item_name: str
    quantity: Decimal
    uom_code: Optional[str] = None


class HeatGrnTrace(BaseModel):
    heat_number: str
    rows: List[HeatGrnTraceRow]
    untraced: List[HeatUntracedLine]     # issued to this heat but no GRN lot recorded (before lot tracking, not backfilled)
    traced_value: Decimal                # sum of lot_value over rows that have a rate
    rows_without_rate: int
