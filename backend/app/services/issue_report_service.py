"""Issue Method & GRN Lots: deviation report (read only)."""
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import MaterialItem
from app.models.grn import GRNLineItem
from app.models.ledger import StockLedgerEntry
from app.models.uom import UOM
from app.models.grn import GRNHeader
from app.models.vendor import Vendor
from app.schemas.issue import (
    HeatGrnTrace, HeatGrnTraceRow, HeatUntracedLine, IssueDeviationReport, IssueDeviationRow,
)


def deviation_report(
    db: Session,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    item_id: Optional[int] = None,
    limit: int = 1000,
) -> IssueDeviationReport:
    """Every lot taken differently from the item's master-method proposal: who, which item, which GRN, why, when."""
    q = (
        select(IssueLineAllocation, MaterialIssueLineItem, MaterialIssueHeader, MaterialItem, UOM.code, StockLedgerEntry.source_document_number)
        .join(MaterialIssueLineItem, MaterialIssueLineItem.id == IssueLineAllocation.issue_line_id)
        .join(MaterialIssueHeader, MaterialIssueHeader.id == MaterialIssueLineItem.issue_id)
        .join(MaterialItem, MaterialItem.id == MaterialIssueLineItem.material_item_id)
        .join(UOM, UOM.id == MaterialIssueLineItem.uom_id)
        .join(StockLedgerEntry, StockLedgerEntry.id == IssueLineAllocation.lot_entry_id)
        .where(IssueLineAllocation.kind == "ISSUE", IssueLineAllocation.is_deviation.is_(True))
        .order_by(MaterialIssueHeader.issue_date.desc(), MaterialIssueHeader.id.desc(), MaterialIssueLineItem.line_number, IssueLineAllocation.rank_in_order)
        .limit(limit + 1)
    )
    if date_from:
        q = q.where(MaterialIssueHeader.issue_date >= date_from)
    if date_to:
        q = q.where(MaterialIssueHeader.issue_date <= date_to)
    if item_id:
        q = q.where(MaterialIssueLineItem.material_item_id == item_id)
    fetched = db.execute(q).all()
    truncated = len(fetched) > limit
    rows = []
    for alloc, line, header, item, uom_code, lot_number in fetched[:limit]:
        rows.append(IssueDeviationRow(
            issue_id=header.id, issue_slip_number=header.issue_slip_number, issue_date=header.issue_date,
            status=header.status, issued_by=header.created_by, line_number=line.line_number, item_id=item.id,
            item_code=item.item_code, item_name=item.name, uom_code=uom_code, lot_entry_id=alloc.lot_entry_id,
            lot_number=lot_number, quantity=alloc.quantity, method_applied=line.method_applied,
            master_method=item.issue_method, reason=line.method_override_reason, recorded_at=alloc.created_at,
        ))
    # Reversed slips stay listed (marked) but do not count towards the totals: that stock went back to the lots.
    live = [r for r in rows if r.status != "REVERSED"]
    return IssueDeviationReport(
        rows=rows,
        slips=len({r.issue_id for r in live}),
        lines=len({(r.issue_id, r.line_number) for r in live}),
        total_quantity=sum((r.quantity for r in live), Decimal("0")),
        truncated=truncated,
    )


def normalise_heat(value: str) -> str:
    """Same rule as the issue slip: upper case, always prefixed H- (or HEAT-)."""
    clean = (value or "").strip().upper()
    return clean if clean.startswith("H-") or clean.startswith("HEAT-") else f"H-{clean}"


def heat_grn_trace(db: Session, heat_number: str) -> HeatGrnTrace:
    """Which GRN lots the material issued to this heat came from. Reversed issues are netted out. Read only."""
    heat = normalise_heat(heat_number)
    headers = db.execute(
        select(MaterialIssueHeader).where(MaterialIssueHeader.heat_reference_number == heat, MaterialIssueHeader.status.in_(("APPROVED", "REVERSED")))
    ).scalars().all()
    header_ids = [h.id for h in headers]
    rows, untraced = [], []
    if header_ids:
        net = (
            select(
                IssueLineAllocation.issue_line_id.label("line_id"), IssueLineAllocation.lot_entry_id.label("lot_id"),
                func.sum(IssueLineAllocation.quantity).label("qty"), func.max(IssueLineAllocation.is_deviation.cast(Integer)).label("dev"),
                func.max(IssueLineAllocation.is_backfill.cast(Integer)).label("bf"),
            )
            .where(IssueLineAllocation.issue_line_id.is_not(None))
            .group_by(IssueLineAllocation.issue_line_id, IssueLineAllocation.lot_entry_id)
            .subquery()
        )
        q = (
            select(net.c.qty, net.c.dev, net.c.bf, MaterialIssueLineItem, MaterialIssueHeader, MaterialItem, UOM.code,
                   StockLedgerEntry, GRNLineItem.rate_ex_gst, GRNHeader.quality_inspection_status, GRNHeader.vendor_invoice_no, Vendor.name)
            .join(MaterialIssueLineItem, MaterialIssueLineItem.id == net.c.line_id)
            .join(MaterialIssueHeader, MaterialIssueHeader.id == MaterialIssueLineItem.issue_id)
            .join(MaterialItem, MaterialItem.id == MaterialIssueLineItem.material_item_id)
            .join(UOM, UOM.id == MaterialIssueLineItem.uom_id)
            .join(StockLedgerEntry, StockLedgerEntry.id == net.c.lot_id)
            .outerjoin(GRNLineItem, (StockLedgerEntry.source_document_type == "GRN") & (GRNLineItem.id == StockLedgerEntry.source_line_id))
            .outerjoin(GRNHeader, GRNHeader.id == GRNLineItem.grn_id)
            .outerjoin(Vendor, Vendor.id == GRNHeader.vendor_id)
            .where(MaterialIssueHeader.id.in_(header_ids), net.c.qty > 0)
            .order_by(MaterialIssueHeader.issue_date, MaterialIssueHeader.id, MaterialIssueLineItem.line_number, StockLedgerEntry.transaction_date, StockLedgerEntry.id)
        )
        for qty, dev, bf, line, header, item, uom, lot, rate, qa, inv, vendor in db.execute(q).all():
            qty = Decimal(str(qty))
            rate_d = Decimal(str(rate)) if rate is not None else None
            rows.append(HeatGrnTraceRow(
                issue_id=header.id, issue_slip_number=header.issue_slip_number, issue_date=header.issue_date,
                line_number=line.line_number, item_id=item.id, item_code=item.item_code, item_name=item.name, uom_code=uom,
                lot_entry_id=lot.id, lot_number=lot.source_document_number, lot_source_type=lot.source_document_type,
                received_date=lot.transaction_date, supplier=vendor, vendor_invoice_no=inv, quantity=qty, rate_ex_gst=rate_d,
                lot_value=(qty * rate_d).quantize(Decimal("0.01")) if rate_d is not None else None, qa_result=qa,
                is_deviation=bool(dev), is_backfill=bool(bf),
            ))
        # approved lines of this heat that carry no lot at all
        have_any = {x for (x,) in db.execute(select(IssueLineAllocation.issue_line_id).where(IssueLineAllocation.issue_line_id.is_not(None)).distinct())}
        for h in headers:
            if h.status != "APPROVED":
                continue
            for ln in h.lines:
                if ln.id not in have_any:
                    item = db.get(MaterialItem, ln.material_item_id)
                    uom = db.get(UOM, ln.uom_id)
                    untraced.append(HeatUntracedLine(
                        issue_slip_number=h.issue_slip_number, issue_date=h.issue_date, item_code=item.item_code,
                        item_name=item.name, quantity=ln.quantity, uom_code=uom.code if uom else None))
    return HeatGrnTrace(
        heat_number=heat, rows=rows, untraced=untraced,
        traced_value=sum((r.lot_value for r in rows if r.lot_value is not None), Decimal("0")),
        rows_without_rate=sum(1 for r in rows if r.lot_value is None),
    )
