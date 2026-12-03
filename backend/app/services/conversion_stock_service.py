"""
Conversion material stock for OMS (read only). Lists, per flagged item, the pieces still available in each GRN lot,
with the weight typed on that GRN line. Nothing is written. Quantities come from the lot balances (lot_service).
"""

from decimal import Decimal
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.grn import GRNLineItem
from app.models.item import MaterialItem
from app.models.ledger import SourceDocumentType, StockLedgerEntry
from app.models.oms_part_link import OmsPartLink
from app.models.oms_conversion_reservation import OmsConversionReservation, RESERVED
from app.schemas.conversion_stock import ConversionLot, ConversionStockItem, ConversionStockResponse
from app.services.lot_service import list_item_lots


def get_conversion_stock(db: Session) -> ConversionStockResponse:
    items = list(
        db.execute(
            select(MaterialItem).where(MaterialItem.is_conversion_material.is_(True), MaterialItem.is_active.is_(True))
            .order_by(MaterialItem.item_code)
        ).scalars()
    )
    links: Dict[int, str] = {
        l.material_item_id: l.oms_part_number for l in db.execute(select(OmsPartLink)).scalars()
    }
    out: List[ConversionStockItem] = []
    for item in items:
        lots_resp = list_item_lots(db, item.id)
        entry_ids = [l.lot_entry_id for l in lots_resp.lots]
        weights: Dict[int, Decimal | None] = {}
        if entry_ids:
            for entry_id, w in db.execute(
                select(StockLedgerEntry.id, GRNLineItem.weight_kg)
                .join(GRNLineItem, GRNLineItem.id == StockLedgerEntry.source_line_id)
                .where(
                    StockLedgerEntry.id.in_(entry_ids),
                    StockLedgerEntry.source_document_type == SourceDocumentType.GRN.value,
                )
            ):
                weights[entry_id] = w
        reserved: Dict[int, Decimal] = {}
        if entry_ids:
            for lot_id, total in db.execute(
                select(OmsConversionReservation.lot_entry_id, func.sum(OmsConversionReservation.pieces))
                .where(OmsConversionReservation.lot_entry_id.in_(entry_ids), OmsConversionReservation.status == RESERVED)
                .group_by(OmsConversionReservation.lot_entry_id)
            ):
                reserved[lot_id] = Decimal(str(total))
        lots = [
            ConversionLot(
                lot_entry_id=l.lot_entry_id,
                grn_number=l.source_document_number,
                received_date=l.received_date,
                pieces_in=l.quantity_in,
                pieces_remaining=l.quantity_remaining,
                pieces_reserved=reserved.get(l.lot_entry_id, Decimal("0")),
                pieces_available=l.quantity_remaining - reserved.get(l.lot_entry_id, Decimal("0")),
                weight_kg_on_grn=weights.get(l.lot_entry_id),
                rate_ex_gst=l.rate_ex_gst,
            )
            for l in lots_resp.lots
        ]
        out.append(
            ConversionStockItem(
                item_id=item.id,
                item_code=item.item_code,
                item_name=item.name,
                oms_part_number=links.get(item.id),
                uom_code=lots_resp.uom_code,
                pieces_available=sum((l.pieces_available for l in lots), Decimal("0")),
                lots=lots,
            )
        )
    return ConversionStockResponse(items=out)
