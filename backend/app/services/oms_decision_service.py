"""The OMS Planner's decision for a rejected lot, and (for MELTING) the posting of the lot into the MMS stock ledger.

CONVERSION: the pieces become a new work order in OMS. MMS only records the decision; nothing moves in the ledger.
MELTING:    the weight Stores booked on the rejection GRN is added to the "Rejected Castings for Melting" item (kg) as one
            positive ledger entry, exactly like Return to Store does for returned material. Stores can then issue it to a
            department with the normal Material Issue slip, which writes the matching negative entry.

Rules
  * the lot must exist and Stores must already have booked its GRN (the weight is known only then)
  * one decision per lot; the same decision sent again is stored once, a different one is refused (409)
  * the posting is all-or-nothing with the decision: if the stock item is missing nothing is saved and OMS keeps the decision
    queued until it is fixed
"""

import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional, Tuple

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.item import MaterialItem
from app.models.ledger import MovementType, StockLedgerEntry
from app.models.oms_notice import OmsMeltingStock, OmsRejectionDecision, OmsRejectionNotice
from app.services.document_number_service import DocumentType, execute_with_document_number_retry, generate_posting_group_id
from app.services.posting_guard import ledger_write_guard

logger = logging.getLogger("vspl.oms_decision")

SOURCE_DOCUMENT_TYPE = "OMS_REJECTION"


class RejectionDecisionIn(BaseModel):
    mrb_id: str = Field(min_length=1, max_length=64)
    decision: Literal["CONVERSION", "MELTING"]
    decided_by: str = Field(min_length=1, max_length=100)
    decided_at: Optional[datetime] = None
    conversion_wo_number: Optional[str] = Field(default=None, max_length=100)
    destination_part_number: Optional[str] = Field(default=None, max_length=100)
    remarks: Optional[str] = Field(default=None, max_length=1000)


def _melting_item(db: Session) -> MaterialItem:
    code = (settings.OMS_MELTING_ITEM_CODE or "").strip()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The 'Rejected Castings for Melting' stock item is not configured in MMS (OMS_MELTING_ITEM_CODE). Nothing was saved.",
        )
    item = db.execute(select(MaterialItem).where(MaterialItem.item_code == code)).scalar_one_or_none()
    if item is None or not item.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Stock item '{code}' for rejected castings does not exist or is inactive in the item master. Nothing was saved.",
        )
    uom = item.base_uom
    if uom is None or (uom.code or "").upper() != "KG":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Stock item '{code}' must be measured in KG to hold rejected castings by weight. Nothing was saved.",
        )
    return item


def post_melting_stock(db: Session, notice: OmsRejectionNotice, decided_by: str) -> OmsMeltingStock:
    """Add one lot to stock. Idempotent: a lot is posted at most once (unique per GRN in the ledger and in oms_melting_stock)."""
    grn = notice.grn
    if grn is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stores has not booked the rejection GRN for this lot yet.")
    existing = notice.melting_stock
    if existing is not None:
        return existing

    item = _melting_item(db)
    today = date.today()
    detail = " · ".join(x for x in (
        f"OMS lot {notice.mrb_number}", f"WO {notice.work_order_number}" if notice.work_order_number else None,
        notice.part_number, f"heat {notice.heat_number}" if notice.heat_number else None, f"{grn.pieces_received} pcs",
    ) if x)

    with ledger_write_guard(db):
        group = generate_posting_group_id("RGM", grn.id)

        def _create(entry_num: str) -> StockLedgerEntry:
            entry = StockLedgerEntry(
                entry_number=entry_num,
                posting_group_id=group,
                material_item_id=item.id,
                uom_id=item.base_uom_id,
                transaction_date=today,
                movement_type=MovementType.INTERNAL_INWARD.value,
                quantity_delta=abs(Decimal(grn.weight_kg)),     # strictly positive: material comes into the store
                source_document_type=SOURCE_DOCUMENT_TYPE,
                source_document_id=grn.id,
                source_line_id=grn.id,                           # one posting per GRN (unique with the document type)
                source_document_number=grn.grn_number,
                reference_number=(notice.heat_number or None),
                reason=f"Rejected casting for melting ({detail}); decided by {decided_by}",
                posted_by=decided_by[:100],
            )
            db.add(entry)
            return entry

        entry = execute_with_document_number_retry(db=db, doc_type=DocumentType.LEDGER, create_fn=_create, target_date=today)
        row = OmsMeltingStock(
            notice_id=notice.id, grn_id=grn.id, material_item_id=item.id, ledger_entry_id=entry.id,
            weight_kg=grn.weight_kg, pieces=grn.pieces_received, posted_by=decided_by[:100],
        )
        db.add(row)
        db.flush()
    return row


def receive_decision(db: Session, body: RejectionDecisionIn) -> Tuple[OmsRejectionDecision, bool]:
    """Returns (decision, created). Raises 404 / 409 / 503 and saves nothing when the decision cannot be applied."""
    notice = db.query(OmsRejectionNotice).filter(OmsRejectionNotice.mrb_id == body.mrb_id).first()
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="MMS has no rejected lot with this MRB id.")
    if notice.grn is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stores has not booked the rejection GRN for this lot yet. Book it first.")

    existing = notice.decision
    if existing is not None:
        if existing.decision != body.decision:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This lot was already decided as {existing.decision}; the decision cannot be changed. Nothing was saved.",
            )
        if body.decision == "MELTING" and notice.melting_stock is None:
            post_melting_stock(db, notice, existing.decided_by)     # a lot decided earlier but not yet in stock: finish the job
            db.commit()
        return existing, False

    row = OmsRejectionDecision(
        notice_id=notice.id, decision=body.decision, decided_by=body.decided_by.strip(), decided_at=body.decided_at,
        conversion_wo_number=(body.conversion_wo_number or None), destination_part_number=(body.destination_part_number or None),
        remarks=(body.remarks or None),
    )
    db.add(row)
    try:
        db.flush()
        if body.decision == "MELTING":
            post_melting_stock(db, notice, row.decided_by)
        db.commit()
    except Exception:
        db.rollback()          # all or nothing: no decision without its stock posting
        raise
    db.refresh(row)
    return row, True
