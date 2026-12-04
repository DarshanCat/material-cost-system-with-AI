"""
Reservations of conversion material for OMS work orders.

OMS (Planner) reserves pieces of one GRN lot for a work order and OAR. The reservation only holds the pieces: it never
touches the ledger. Stores then issues exactly those pieces from the Stores screen, which posts a normal issue slip.
Stores can only issue what is reserved for conversion material; OMS can cancel (reason required) until it is issued.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.issue_allocation import IssueLineAllocation
from app.services.lot_allocation_service import is_enabled as lot_selection_enabled
from app.models.item import MaterialItem
from app.models.issue import MaterialIssueHeader
from app.models.ledger import StockLedgerEntry
from app.models.oms_conversion_reservation import CANCELLED, ISSUED, RESERVED, OmsConversionReservation
from app.models.oms_part_link import OmsPartLink
from app.schemas.conversion_stock import ReservationIn, ReservationOut
from app.schemas.issue import IssueLotPick, MaterialIssueCreate, MaterialIssueLineItemCreate
from app.services.issue_service import create_material_issue
from app.services.lot_service import list_item_lots


def _lot_state(db: Session, item_id: int, lot_entry_id: int):
    resp = list_item_lots(db, item_id, include_empty=True)
    lot = next((l for l in resp.lots if l.lot_entry_id == lot_entry_id), None)
    reserved = sum(
        (r.pieces for r in db.execute(
            select(OmsConversionReservation).where(
                OmsConversionReservation.lot_entry_id == lot_entry_id, OmsConversionReservation.status == RESERVED)
        ).scalars()),
        Decimal("0"),
    )
    return lot, reserved


def create_reservations(db: Session, body: ReservationIn, caller: str) -> tuple[List[OmsConversionReservation], bool]:
    """Returns (rows, created). Safe to resend: the same work order + lot + pieces returns the stored row."""
    rows: List[OmsConversionReservation] = []
    created_any = False
    seen = set()
    for line in body.lines:
        if line.lot_entry_id in seen:
            raise HTTPException(status_code=422, detail="A lot may appear only once per reservation.")
        seen.add(line.lot_entry_id)
        link = db.execute(select(OmsPartLink).where(OmsPartLink.oms_part_number == line.oms_part_number)).scalar_one_or_none()
        item = db.get(MaterialItem, link.material_item_id) if link else None
        if not item or not item.is_conversion_material or not item.is_active:
            raise HTTPException(status_code=404, detail=f"OMS part {line.oms_part_number} is not a linked conversion material.")
        entry = db.get(StockLedgerEntry, line.lot_entry_id)
        if not entry or entry.material_item_id != item.id:
            raise HTTPException(status_code=404, detail=f"Lot {line.lot_entry_id} does not belong to {line.oms_part_number}.")

        existing = db.execute(
            select(OmsConversionReservation).where(
                OmsConversionReservation.oms_wo_id == body.oms_wo_id,
                OmsConversionReservation.lot_entry_id == line.lot_entry_id,
                OmsConversionReservation.status != CANCELLED,
            )
        ).scalar_one_or_none()
        if existing:
            if existing.pieces != Decimal(line.pieces):
                raise HTTPException(status_code=409, detail="This work order already holds a different number of pieces from that lot.")
            rows.append(existing)
            continue

        lot, reserved = _lot_state(db, item.id, line.lot_entry_id)
        available = (lot.quantity_remaining if lot else Decimal("0")) - reserved
        if available < Decimal(line.pieces):
            raise HTTPException(status_code=409, detail=f"Only {available} pieces are available in lot {line.lot_entry_id}.")
        row = OmsConversionReservation(
            oms_wo_id=body.oms_wo_id, oms_wo_number=body.oms_wo_number, oar_reference=body.oar_reference,
            material_item_id=item.id, lot_entry_id=line.lot_entry_id, pieces=Decimal(line.pieces),
            status=RESERVED, created_by=caller,
        )
        db.add(row)
        db.flush()
        rows.append(row)
        created_any = True
    db.commit()
    return rows, created_any


def _get(db: Session, reservation_id: int) -> OmsConversionReservation:
    row = db.get(OmsConversionReservation, reservation_id, with_for_update=True)
    if not row:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    return row


def cancel_reservation(db: Session, reservation_id: int, reason: str, actor: str) -> OmsConversionReservation:
    row = _get(db, reservation_id)
    if row.status == CANCELLED:
        return row
    if row.status == ISSUED:
        raise HTTPException(status_code=409, detail="Already issued by Stores; a reversal of the issue is needed instead.")
    row.status = CANCELLED
    row.cancelled_by, row.cancel_reason = actor, reason
    row.cancelled_at = datetime.now(timezone.utc)
    db.commit()
    return row


def issue_reservation(db: Session, reservation_id: int, receiving_department_id: int, issue_date: Optional[date],
                      actor: str) -> OmsConversionReservation:
    row = _get(db, reservation_id)
    if row.status == ISSUED:
        return row
    if row.status != RESERVED:
        raise HTTPException(status_code=409, detail=f"Reservation is {row.status}; it cannot be issued.")
    item = db.get(MaterialItem, row.material_item_id)
    lot, _reserved = _lot_state(db, item.id, row.lot_entry_id)
    if not lot or lot.quantity_remaining < row.pieces:
        raise HTTPException(status_code=409, detail="The lot no longer holds the reserved pieces (stock changed). Ask the Planner to re-plan.")
    remark = f"WO {row.oms_wo_number or row.oms_wo_id}" + (f" / OAR {row.oar_reference}" if row.oar_reference else "") \
        + f" / {lot.source_document_number}"
    # When GRN lot selection is switched on, the normal issue posting records the lots itself, so hand it the RESERVED lot
    # (the Planner's choice, not necessarily FIFO) and do not add a second allocation below.
    lots_on = lot_selection_enabled()
    pieces = Decimal(int(row.pieces))
    data = MaterialIssueCreate(
        issue_date=issue_date or date.today(),
        issuing_department_id=item.department_id,
        receiving_department_id=receiving_department_id,
        notes=f"Conversion material issued against reservation {row.id}: {remark}",
        lines=[MaterialIssueLineItemCreate(
            line_number=1, material_item_id=item.id, uom_id=item.base_uom_id, quantity=pieces, remarks=remark,
            allocations=[IssueLotPick(lot_entry_id=row.lot_entry_id, quantity=pieces)] if lots_on else None,
            override_reason=f"Reserved lot for {remark}" if lots_on else None,
        )],
    )
    header, _warn = create_material_issue(db, data, actor, auto_commit=False, direct_issue=True)
    if not lots_on:
        # Record which GRN lot the pieces came from, so the lot's remaining pieces go down (append-only allocation).
        outward = db.execute(select(StockLedgerEntry).where(
            StockLedgerEntry.source_document_type == "ISSUE", StockLedgerEntry.source_line_id == header.lines[0].id,
        )).scalars().one()
        db.add(IssueLineAllocation(issue_line_id=header.lines[0].id, lot_entry_id=row.lot_entry_id,
                                   consumer_entry_id=outward.id, kind="ISSUE", quantity=pieces, rank_in_order=1,
                                   is_deviation=False))
    row.status = ISSUED
    row.issue_id = header.id
    row.issued_by, row.issued_at = actor, datetime.now(timezone.utc)
    db.commit()
    return row


def serialize(db: Session, row: OmsConversionReservation) -> ReservationOut:
    item = db.get(MaterialItem, row.material_item_id)
    entry = db.get(StockLedgerEntry, row.lot_entry_id)
    slip = db.get(MaterialIssueHeader, row.issue_id) if row.issue_id else None
    return ReservationOut(
        id=row.id, oms_wo_id=row.oms_wo_id, oms_wo_number=row.oms_wo_number, oar_reference=row.oar_reference,
        material_item_id=row.material_item_id, item_code=item.item_code if item else None,
        item_name=item.name if item else None, lot_entry_id=row.lot_entry_id,
        grn_number=entry.source_document_number if entry else None, pieces=row.pieces, status=row.status,
        issue_id=row.issue_id, issue_slip_number=slip.issue_slip_number if slip else None, issued_at=row.issued_at,
        cancel_reason=row.cancel_reason, created_at=row.created_at,
    )


def list_reservations(db: Session, status_filter: Optional[str] = None, oms_wo_id: Optional[str] = None) -> List[ReservationOut]:
    q = select(OmsConversionReservation).order_by(OmsConversionReservation.id.desc())
    if status_filter:
        q = q.where(OmsConversionReservation.status == status_filter.upper())
    if oms_wo_id:
        q = q.where(OmsConversionReservation.oms_wo_id == oms_wo_id)
    return [serialize(db, r) for r in db.execute(q).scalars()]
