"""OMS rejection notices and their goods receipt (rejection GRN).

A notice (from OMS) only records that a rejected lot is on its way. Stores then books the lot by a rejection GRN, typing in
the pieces they counted and the weight. The GRN is a record only: it never posts to the stock ledger or to costing.
"""

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.oms_notice import OmsNoticeStatus, OmsRejectionGrn, OmsRejectionNotice
from app.services.document_number_service import DocumentType, execute_with_document_number_retry


class RejectionNoticeIn(BaseModel):
    mrb_id: str = Field(min_length=1, max_length=64)
    mrb_number: str = Field(min_length=1, max_length=50)
    work_order_number: Optional[str] = Field(default=None, max_length=100)
    part_number: Optional[str] = Field(default=None, max_length=100)
    part_name: Optional[str] = Field(default=None, max_length=255)
    heat_number: Optional[str] = Field(default=None, max_length=100)
    pieces: int = Field(gt=0, le=1_000_000)
    reason: Optional[str] = Field(default=None, max_length=2000)
    defect_code: Optional[str] = Field(default=None, max_length=100)
    reviewed_by: Optional[str] = Field(default=None, max_length=100)
    reviewed_at: Optional[datetime] = None


class RejectionGrnIn(BaseModel):
    """What Stores types in by hand. Nothing is pre-filled from OMS, so a missed count cannot slip through."""
    pieces_received: int = Field(gt=0, le=1_000_000, description="Pieces Stores physically counted")
    weight_kg: Decimal = Field(gt=0, le=Decimal("10000000"), max_digits=15, decimal_places=4, description="Weight in kg")
    remarks: Optional[str] = Field(default=None, max_length=1000)


class RejectionGrnOut(BaseModel):
    id: int
    grn_number: str
    pieces_received: int
    weight_kg: Decimal
    remarks: Optional[str]
    created_by: str
    created_at: datetime
    oms_sync_status: str
    oms_sync_attempts: int
    oms_sync_error: Optional[str]
    oms_synced_at: Optional[datetime]

    model_config = {"from_attributes": True}


class RejectionDecisionOut(BaseModel):
    decision: str
    decided_by: str
    decided_at: Optional[datetime]
    conversion_wo_number: Optional[str]
    destination_part_number: Optional[str]
    remarks: Optional[str]

    model_config = {"from_attributes": True}


class MeltingStockOut(BaseModel):
    weight_kg: Decimal
    pieces: int
    posted_at: datetime
    item_code: Optional[str] = None
    item_name: Optional[str] = None
    ledger_entry_number: Optional[str] = None

    model_config = {"from_attributes": True}


class RejectionNoticeOut(BaseModel):
    id: int
    mrb_id: str
    mrb_number: str
    work_order_number: Optional[str]
    part_number: Optional[str]
    part_name: Optional[str]
    heat_number: Optional[str]
    pieces: int
    reason: Optional[str]
    defect_code: Optional[str]
    reviewed_by: Optional[str]
    reviewed_at: Optional[datetime]
    status: str
    received_at: datetime
    grn: Optional[RejectionGrnOut] = None
    decision: Optional[RejectionDecisionOut] = None
    melting_stock: Optional[MeltingStockOut] = None

    model_config = {"from_attributes": True}


def _fingerprint(n: RejectionNoticeIn) -> str:
    data = n.model_dump(mode="json")
    data.pop("reviewed_at", None)  # a resend may carry a fresh timestamp; the lot itself must not change
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def receive_notice(db: Session, n: RejectionNoticeIn) -> Tuple[OmsRejectionNotice, bool]:
    """Returns (notice, created). Same MRB id and same lot -> stored once. Same MRB id, different numbers -> 409."""
    fp = _fingerprint(n)
    existing = db.query(OmsRejectionNotice).filter(OmsRejectionNotice.mrb_id == n.mrb_id).first()
    if existing is not None:
        if existing.payload_fingerprint != fp:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This MRB id was already received with different details. Raise it with Stores; nothing was changed.",
            )
        return existing, False
    row = OmsRejectionNotice(
        mrb_id=n.mrb_id, mrb_number=n.mrb_number, work_order_number=n.work_order_number, part_number=n.part_number,
        part_name=n.part_name, heat_number=n.heat_number, pieces=n.pieces, reason=n.reason, defect_code=n.defect_code,
        reviewed_by=n.reviewed_by, reviewed_at=n.reviewed_at, payload_fingerprint=fp,
        status=OmsNoticeStatus.AWAITING_GRN.value,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, True


def list_notices(db: Session, notice_status: Optional[str], limit: int) -> List[OmsRejectionNotice]:
    q = db.query(OmsRejectionNotice).options(
        joinedload(OmsRejectionNotice.grn), joinedload(OmsRejectionNotice.decision), joinedload(OmsRejectionNotice.melting_stock),
    )
    if notice_status:
        q = q.filter(OmsRejectionNotice.status == notice_status)
    return q.order_by(OmsRejectionNotice.received_at.desc(), OmsRejectionNotice.id.desc()).limit(limit).all()


def create_rejection_grn(db: Session, notice_id: int, data: RejectionGrnIn, created_by: str) -> OmsRejectionGrn:
    """Book the goods receipt of one rejected lot. Exactly one GRN per notice.

    Rules (each refused with a clear message, nothing saved):
      * the notice must exist and still be AWAITING_GRN                                   (404 / 409)
      * pieces counted cannot be more than OMS reported                                   (422)
      * if the count differs from what OMS reported, remarks must explain the difference  (422)
    """
    notice = db.query(OmsRejectionNotice).filter(OmsRejectionNotice.id == notice_id).first()
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OMS rejection notice not found.")
    if notice.status != OmsNoticeStatus.AWAITING_GRN.value or notice.grn is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A rejection GRN already exists for this lot.")
    if data.pieces_received > notice.pieces:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Pieces counted ({data.pieces_received}) cannot be more than the {notice.pieces} OMS reported.",
        )
    remarks = (data.remarks or "").strip() or None
    if data.pieces_received != notice.pieces and remarks is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"You counted {data.pieces_received} but OMS reported {notice.pieces}. Say why in Remarks.",
        )

    def _create(grn_number: str) -> OmsRejectionGrn:
        grn = OmsRejectionGrn(
            grn_number=grn_number, notice_id=notice.id, pieces_received=data.pieces_received, weight_kg=data.weight_kg,
            remarks=remarks, created_by=created_by, oms_sync_status="PENDING", oms_sync_attempts=0,
        )
        db.add(grn)
        notice.status = OmsNoticeStatus.GRN_DONE.value
        return grn

    try:
        grn = execute_with_document_number_retry(db=db, doc_type=DocumentType.REJECTION_GRN, create_fn=_create)
        db.commit()
    except IntegrityError:
        # Two Stores users pressed Create at the same moment: the unique link notice -> GRN lets only one through.
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A rejection GRN already exists for this lot.")
    db.refresh(grn)
    return grn
