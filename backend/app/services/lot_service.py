"""
GRN lot balances (Issue Method & GRN Lots design, Sheets 2 and 4). READ ONLY: nothing is written.

A lot is an inward stock ledger entry: positive quantity and not a REVERSAL entry. REVERSAL entries are not lots,
because an issue reversal gives quantity back to the lot it came from through allocations (a later phase).

    remaining = quantity_in + (reversal entries pointing at the lot, negative) - (allocations: issue positive, reversal negative)

Order is by transaction (receipt) date, then posted time, then entry id. FIFO is ascending, LIFO is descending.
"""
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.grn import GRNHeader, GRNLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import ISSUE_METHODS, MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry
from app.models.oms_notice import OmsMeltingStock, OmsRejectionGrn, OmsRejectionNotice
from app.schemas.lot import ItemLotsResponse, LotOmsDetail, StockLot
from app.services.grn_service import QA_CONDITIONAL
from app.services.ledger_service import get_material_stock_balance

ZERO = Decimal("0.0000")


def _q(v) -> Decimal:
    return Decimal(str(v if v is not None else 0)).quantize(Decimal("0.0001"))


def list_item_lots(
    db: Session,
    item_id: int,
    method: Optional[str] = None,
    include_empty: bool = False,
) -> ItemLotsResponse:
    item = db.get(MaterialItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material item not found.")
    method = (method or item.issue_method or "FIFO").strip().upper()
    if method not in ISSUE_METHODS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"method must be one of: {', '.join(ISSUE_METHODS)}.",
        )

    entries: List[StockLedgerEntry] = list(
        db.execute(
            select(StockLedgerEntry).where(
                StockLedgerEntry.material_item_id == item_id,
                StockLedgerEntry.quantity_delta > 0,
                StockLedgerEntry.movement_type != MovementType.REVERSAL.value,
            )
        ).scalars()
    )
    lot_ids = [e.id for e in entries]

    reversed_by_lot: Dict[int, Decimal] = {}
    allocated_by_lot: Dict[int, Decimal] = {}
    if lot_ids:
        for lot_id, total in db.execute(
            select(StockLedgerEntry.reversal_of_entry_id, func.sum(StockLedgerEntry.quantity_delta))
            .where(StockLedgerEntry.reversal_of_entry_id.in_(lot_ids))
            .group_by(StockLedgerEntry.reversal_of_entry_id)
        ):
            reversed_by_lot[lot_id] = _q(total)
        for lot_id, total in db.execute(
            select(IssueLineAllocation.lot_entry_id, func.sum(IssueLineAllocation.quantity))
            .where(IssueLineAllocation.lot_entry_id.in_(lot_ids))
            .group_by(IssueLineAllocation.lot_entry_id)
        ):
            allocated_by_lot[lot_id] = _q(total)

    # GRN rate and QA result, one query for all GRN lots
    grn_line_ids = [e.source_line_id for e in entries if e.source_document_type == SourceDocumentType.GRN.value]
    grn_info: Dict[int, tuple] = {}
    if grn_line_ids:
        for line_id, rate, qa in db.execute(
            select(GRNLineItem.id, GRNLineItem.rate_ex_gst, GRNHeader.quality_inspection_status)
            .join(GRNHeader, GRNHeader.id == GRNLineItem.grn_id)
            .where(GRNLineItem.id.in_(grn_line_ids))
        ):
            grn_info[line_id] = (rate, qa)

    # Rejected-casting melting stock: details of the rejection GRN it came from
    oms_by_entry: Dict[int, LotOmsDetail] = {}
    if lot_ids:
        for ms, rgrn, notice in db.execute(
            select(OmsMeltingStock, OmsRejectionGrn, OmsRejectionNotice)
            .join(OmsRejectionGrn, OmsRejectionGrn.id == OmsMeltingStock.grn_id)
            .join(OmsRejectionNotice, OmsRejectionNotice.id == OmsMeltingStock.notice_id)
            .where(OmsMeltingStock.ledger_entry_id.in_(lot_ids))
        ):
            oms_by_entry[ms.ledger_entry_id] = LotOmsDetail(
                rejection_grn_number=rgrn.grn_number,
                mrb_number=notice.mrb_number,
                work_order_number=notice.work_order_number,
                part_number=notice.part_number,
                heat_number=notice.heat_number,
                pieces=ms.pieces,
            )

    rows = []
    for e in entries:
        q_in = _q(e.quantity_delta)
        q_rev = reversed_by_lot.get(e.id, ZERO)
        q_alloc = allocated_by_lot.get(e.id, ZERO)
        remaining = q_in + q_rev - q_alloc
        rate, qa = grn_info.get(e.source_line_id, (None, None)) if e.source_document_type == SourceDocumentType.GRN.value else (None, None)
        rows.append((e, q_in, q_rev, q_alloc, remaining, rate, qa))

    rows.sort(key=lambda r: (r[0].transaction_date, r[0].posted_at, r[0].id), reverse=(method == "LIFO"))

    lots: List[StockLot] = []
    total_remaining = ZERO
    for e, q_in, q_rev, q_alloc, remaining, rate, qa in rows:
        if remaining > 0:
            total_remaining += remaining
        elif not include_empty:
            continue
        lots.append(
            StockLot(
                lot_entry_id=e.id,
                entry_number=e.entry_number,
                source_document_type=e.source_document_type,
                source_document_number=e.source_document_number,
                movement_type=e.movement_type,
                received_date=e.transaction_date,
                posted_at=e.posted_at,
                quantity_in=q_in,
                quantity_reversed=q_rev,
                quantity_allocated=q_alloc,
                quantity_remaining=remaining,
                rate_ex_gst=_q(rate) if rate is not None else None,
                qa_result=qa,
                qa_warning=qa == QA_CONDITIONAL,
                rank=len(lots) + 1,
                oms=oms_by_entry.get(e.id),
            )
        )

    balance, _init, _last, _count = get_material_stock_balance(db, item_id)
    return ItemLotsResponse(
        item_id=item.id,
        item_code=item.item_code,
        item_name=item.name,
        uom_code=item.base_uom.code if item.base_uom else None,
        master_method=item.issue_method,
        lots_required=bool(settings.ISSUE_LOT_ALLOCATION_ENABLED),
        method=method,
        lots=lots,
        lots_remaining_total=total_remaining,
        item_balance=_q(balance),
        lots_match_balance=(total_remaining == _q(balance)),
        unallocated_quantity=total_remaining - _q(balance),
    )
