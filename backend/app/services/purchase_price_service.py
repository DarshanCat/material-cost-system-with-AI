"""
Purchase price (per kg) lookups for inward receipts.

A GRN line stores the commercial rate per UOM (ex GST). Raw materials are normally received in KG, so the
rate is already per kg. For an item received in another unit (NOS, SET ...), a per-kg price is derived only
when the GRN line carries its weight in kg: value (qty x rate) / weight_kg. Otherwise the per-kg price is
unknown and is returned as None; nothing is guessed.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Iterable, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.grn import GRNHeader, GRNLineItem, GRNStatus
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry

RATE_Q = Decimal("0.0001")


def rate_per_kg(line: GRNLineItem, uom_code: Optional[str]) -> Optional[Decimal]:
    """Per-kg price of one GRN line, or None when it cannot be known."""
    if line.rate_ex_gst is None:
        return None
    if (uom_code or "").upper() == "KG":
        return Decimal(line.rate_ex_gst).quantize(RATE_Q, rounding=ROUND_HALF_UP)
    if line.weight_kg and Decimal(line.weight_kg) > 0 and line.quantity:
        value = Decimal(line.rate_ex_gst) * Decimal(line.quantity)
        return (value / Decimal(line.weight_kg)).quantize(RATE_Q, rounding=ROUND_HALF_UP)
    return None


def receipt_prices_for_entries(db: Session, entries: Iterable[StockLedgerEntry]) -> Dict[int, dict]:
    """Price details keyed by ledger entry id, for inward receipts that came from a GRN line."""
    inward = [
        e for e in entries
        if e.movement_type == MovementType.INWARD_RECEIPT.value
        and e.source_document_type == SourceDocumentType.GRN.value
    ]
    if not inward:
        return {}
    line_ids = {e.source_line_id for e in inward}
    lines = db.execute(
        select(GRNLineItem)
        .options(joinedload(GRNLineItem.header).joinedload(GRNHeader.vendor), joinedload(GRNLineItem.uom))
        .where(GRNLineItem.id.in_(line_ids))
    ).scalars().unique().all()
    by_id = {ln.id: ln for ln in lines}
    out: Dict[int, dict] = {}
    for e in inward:
        ln = by_id.get(e.source_line_id)
        if ln is None:
            continue
        uom_code = ln.uom.code if ln.uom else None
        out[e.id] = {
            "rate_per_uom": ln.rate_ex_gst,
            "rate_per_kg": rate_per_kg(ln, uom_code),
            "vendor_name": ln.header.vendor.name if ln.header and ln.header.vendor else None,
            "po_reference": ln.header.reference_document if ln.header else None,
        }
    return out


def purchase_price_history(db: Session, material_item_id: int) -> List[dict]:
    """Every approved receipt of the item, oldest first, with its per-kg price. Reversed GRNs are excluded."""
    rows = db.execute(
        select(GRNLineItem)
        .join(GRNHeader, GRNHeader.id == GRNLineItem.grn_id)
        .options(joinedload(GRNLineItem.header).joinedload(GRNHeader.vendor), joinedload(GRNLineItem.uom))
        .where(
            GRNLineItem.material_item_id == material_item_id,
            GRNHeader.status == GRNStatus.APPROVED.value,
        )
        .order_by(GRNHeader.receipt_date.asc(), GRNHeader.id.asc(), GRNLineItem.line_number.asc())
    ).scalars().unique().all()
    points = []
    for ln in rows:
        uom_code = ln.uom.code if ln.uom else None
        points.append({
            "grn_id": ln.grn_id,
            "grn_number": ln.header.grn_number,
            "receipt_date": ln.header.receipt_date,
            "vendor_name": ln.header.vendor.name if ln.header.vendor else None,
            "po_reference": ln.header.reference_document,
            "quantity": ln.quantity,
            "uom_code": uom_code,
            "rate_per_uom": ln.rate_ex_gst,
            "rate_per_kg": rate_per_kg(ln, uom_code),
        })
    return points
