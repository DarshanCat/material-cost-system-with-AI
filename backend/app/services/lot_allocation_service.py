"""
Issue Method & GRN Lots, Phase 2: choosing and recording which GRN lots a stock decrease takes its quantity from.

Everything here is a NO-OP unless settings.ISSUE_LOT_ALLOCATION_ENABLED, except restoring lots on a reversal (which
only acts when allocations exist) and the guard against reversing a lot that has been issued.

Rules (design sheets 1, 3, 4, 7):
* A material issue line must name lots whose quantities add up to the line quantity exactly.
* Stores may accept the proposal of the item's master method (FIFO / LIFO), or switch method, or pick other lots.
  Anything that differs from the master method's proposal is a DEVIATION and needs a written reason.
* A lot never goes below zero: lots are re-read under the item lock when the slip is posted. A shortfall is refused.
* Waste (scrap outward) and negative audit adjustments take lots automatically by the master method, no manual
  choice, and never block the posting: the ledger and the item balance stay the authority.
* Reversing an outward entry gives the quantity back to the same lots (negative REVERSAL allocations).
"""
import json
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Sequence, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import ISSUE_METHODS, MaterialItem
from app.models.ledger import StockLedgerEntry
from app.schemas.issue import IssueLineLotRead
from app.schemas.lot import StockLot
from app.services.lot_service import list_item_lots

Q4 = Decimal("0.0001")
ZERO = Decimal("0.0000")


def is_enabled() -> bool:
    return bool(settings.ISSUE_LOT_ALLOCATION_ENABLED)


def _d(v) -> Decimal:
    try:
        return Decimal(str(v)).quantize(Q4)
    except (InvalidOperation, ValueError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Invalid quantity '{v}'.")


def open_lots(db: Session, item_id: int, method: str) -> List[StockLot]:
    """Lots with stock remaining, in the method's order (rank starts at 1)."""
    return list_item_lots(db, item_id, method=method, include_empty=False).lots


def _net_of(lots: Sequence[StockLot], consumed: Optional[Dict[int, Decimal]]) -> List[StockLot]:
    """Lots after subtracting what earlier lines of the same slip have already planned to take (not yet written)."""
    if not consumed:
        return list(lots)
    out = []
    for l in lots:
        rem = l.quantity_remaining - consumed.get(l.lot_entry_id, ZERO)
        if rem > 0:
            out.append(l.model_copy(update={"quantity_remaining": rem}))
    return out


def propose(lots: Sequence[StockLot], quantity: Decimal) -> Tuple[List[Tuple[StockLot, Decimal]], Decimal]:
    """Walk the ordered lots and take min(lot remaining, still needed). Returns (picks, shortfall)."""
    need = _d(quantity)
    picks: List[Tuple[StockLot, Decimal]] = []
    for lot in lots:
        if need <= 0:
            break
        take = min(lot.quantity_remaining, need)
        if take > 0:
            picks.append((lot, take))
            need -= take
    return picks, max(need, ZERO)


def parse_selection(raw: Optional[str]) -> Optional[List[Dict[str, Decimal]]]:
    if not raw:
        return None
    try:
        rows = json.loads(raw)
        return [{"lot_entry_id": int(r["lot_entry_id"]), "quantity": _d(r["quantity"])} for r in rows]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stored lot selection is unreadable; re-enter the lots.")


def dump_selection(picks) -> str:
    return json.dumps([{"lot_entry_id": int(p.lot_entry_id), "quantity": str(_d(p.quantity))} for p in picks])


def normalise_method(value: Optional[str], default: str) -> str:
    m = (value or default or "FIFO").strip().upper()
    if m not in ISSUE_METHODS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"method must be one of: {', '.join(ISSUE_METHODS)}."
        )
    return m


def resolve_line(
    db: Session,
    item: MaterialItem,
    quantity: Decimal,
    method: Optional[str],
    selection: Optional[List[Dict[str, Decimal]]],
    reason: Optional[str],
    label: str,
    consumed: Optional[Dict[int, Decimal]] = None,
) -> Tuple[str, List[Tuple[StockLot, Decimal]], bool, Optional[str]]:
    """
    Decide the final lots for one line against the CURRENT lot balances.
    Returns (method_applied, [(lot, qty)], is_deviation, reason).
    """
    quantity = _d(quantity)
    master = item.issue_method or "FIFO"
    applied = normalise_method(method, master)
    reason = (reason or "").strip() or None

    lots_applied = _net_of(open_lots(db, item.id, applied), consumed)
    lots_master = lots_applied if applied == master else _net_of(open_lots(db, item.id, master), consumed)
    master_picks, _ = propose(lots_master, quantity)

    if selection:
        by_id = {l.lot_entry_id: l for l in lots_applied}
        seen = set()
        picks: List[Tuple[StockLot, Decimal]] = []
        for row in selection:
            lot_id, qty = row["lot_entry_id"], _d(row["quantity"])
            if lot_id in seen:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                    detail=f"{label}: lot {lot_id} is listed twice.")
            seen.add(lot_id)
            if qty <= 0:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                    detail=f"{label}: the quantity taken from a lot must be above zero.")
            lot = by_id.get(lot_id)
            if lot is None:
                known = db.get(StockLedgerEntry, lot_id)
                if known is not None and known.material_item_id == item.id and known.quantity_delta > 0:
                    raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                        detail=f"{label}: lot {known.source_document_number} has no stock left (another issue may have used it). Reload the lots.")
                raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                    detail=f"{label}: lot {lot_id} is not a stock lot of this item. Reload the lots.")
            if qty > lot.quantity_remaining:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                                    detail=f"{label}: lot {lot.source_document_number} has {lot.quantity_remaining} left, {qty} chosen. Reload the lots.")
            picks.append((lot, qty))
        total = sum((q for _, q in picks), ZERO)
        if total != quantity:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail=f"{label}: the lots add up to {total} but the line quantity is {quantity}.")
    else:
        picks, short = propose(lots_applied, quantity)
        if short > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(f"{label}: GRN lots cover only {quantity - short} of {quantity}. Stock issued before lot tracking "
                        f"has not been assigned to lots yet (history backfill), or another issue used the lots."),
            )

    final = {(l.lot_entry_id, q) for l, q in picks}
    proposal = {(l.lot_entry_id, q) for l, q in master_picks}
    is_deviation = final != proposal
    if is_deviation and not reason:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(f"{label}: the lots differ from what the item's {master} method proposes "
                    f"({'method switched to ' + applied if applied != master else 'manual lot choice'}). A written reason is required."),
        )
    return applied, picks, is_deviation, reason


def validate_line_at_creation(db: Session, item: MaterialItem, line, label: str) -> None:
    """Fail early on a draft: shape and current balances. The authoritative check repeats when the slip is posted."""
    has_choice = bool(getattr(line, "method", None) or getattr(line, "allocations", None) or getattr(line, "override_reason", None))
    if not has_choice:
        return
    if not is_enabled():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{label}: GRN lot selection is not switched on, so method, lots and reason cannot be set.")
    selection = [{"lot_entry_id": a.lot_entry_id, "quantity": a.quantity} for a in (line.allocations or [])] or None
    resolve_line(db, item, line.quantity, line.method, selection, line.override_reason, label)


def plan_issue(db: Session, issue: MaterialIssueHeader) -> Optional[Dict[int, tuple]]:
    """
    Decide and validate the lots of every line of an issue about to be posted, BEFORE any ledger entry is created, so a
    refusal leaves nothing behind. Locks the items (PostgreSQL FOR UPDATE) so the balances read here are the ones used.
    Returns {line_id: (method_applied, [(lot, qty)], is_deviation, reason)}, or None when the feature is off.
    """
    if not is_enabled():
        return None
    from app.services.ledger_service import _lock_material_items_for_update  # local import: avoids a cycle
    _lock_material_items_for_update(db, sorted({l.material_item_id for l in issue.lines}))
    plan: Dict[int, tuple] = {}
    consumed: Dict[int, Dict[int, Decimal]] = {}          # item_id -> lot_entry_id -> planned quantity
    for line in sorted(issue.lines, key=lambda l: l.line_number):
        item = db.get(MaterialItem, line.material_item_id)
        label = f"Line {line.line_number} ({item.item_code})"
        selection = parse_selection(line.lot_selection)
        item_consumed = consumed.setdefault(item.id, {})
        applied, picks, deviation, reason = resolve_line(
            db, item, line.quantity, line.method_applied, selection, line.method_override_reason, label, item_consumed
        )
        for lot, qty in picks:
            item_consumed[lot.lot_entry_id] = item_consumed.get(lot.lot_entry_id, ZERO) + qty
        plan[line.id] = (applied, picks, deviation, reason)
    return plan


def record_issue(db: Session, issue: MaterialIssueHeader, plan: Optional[Dict[int, tuple]], entries: Sequence[StockLedgerEntry]) -> None:
    """Write the planned lots as append-only allocations, in the same transaction as the ledger entries."""
    if not plan:
        return
    entry_by_line = {e.source_line_id: e for e in entries}
    for line in issue.lines:
        applied, picks, deviation, reason = plan[line.id]
        line.method_applied = applied
        line.method_override_reason = reason
        entry = entry_by_line[line.id]
        for lot, qty in picks:
            db.add(IssueLineAllocation(
                issue_line_id=line.id, lot_entry_id=lot.lot_entry_id, consumer_entry_id=entry.id,
                kind="ISSUE", quantity=qty, rank_in_order=lot.rank, is_deviation=deviation,
            ))
    db.flush()


def allocate_outward_entry(db: Session, entry: StockLedgerEntry) -> None:
    """Waste / negative audit adjustment: take lots automatically by the item's method; never blocks the posting."""
    if not is_enabled() or entry.quantity_delta >= 0:
        return
    item = db.get(MaterialItem, entry.material_item_id)
    picks, _short = propose(open_lots(db, item.id, item.issue_method or "FIFO"), -entry.quantity_delta)
    for lot, qty in picks:
        db.add(IssueLineAllocation(
            issue_line_id=None, lot_entry_id=lot.lot_entry_id, consumer_entry_id=entry.id,
            kind="ISSUE", quantity=qty, rank_in_order=lot.rank, is_deviation=False,
        ))
    db.flush()


def restore_on_reversal(db: Session, original: StockLedgerEntry, reversal: StockLedgerEntry) -> None:
    """Give the quantity of a reversed outward entry back to the lots it came from (negative REVERSAL rows)."""
    rows = db.execute(
        select(IssueLineAllocation).where(
            IssueLineAllocation.consumer_entry_id == original.id, IssueLineAllocation.kind == "ISSUE"
        )
    ).scalars().all()
    for r in rows:
        db.add(IssueLineAllocation(
            issue_line_id=r.issue_line_id, lot_entry_id=r.lot_entry_id, consumer_entry_id=reversal.id,
            kind="REVERSAL", quantity=-r.quantity, rank_in_order=r.rank_in_order, is_deviation=r.is_deviation,
        ))
    if rows:
        db.flush()


def ensure_lot_not_issued(db: Session, original: StockLedgerEntry) -> None:
    """Reversing an inward entry (e.g. a GRN) is refused while any of its quantity has been issued from the lot."""
    if original.quantity_delta <= 0:
        return
    net = db.execute(
        select(func.coalesce(func.sum(IssueLineAllocation.quantity), 0)).where(IssueLineAllocation.lot_entry_id == original.id)
    ).scalar()
    net = _d(net)
    if net > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(f"Cannot reverse {original.source_document_number}: {net} of this lot has already been issued. "
                    f"Reverse the issues that used it first."),
        )


def lots_for_lines(db: Optional[Session], lines: Sequence[MaterialIssueLineItem]) -> Dict[int, List[IssueLineLotRead]]:
    """The GRN lots of each issue line: the saved allocations once posted, otherwise Stores' draft choice."""
    out: Dict[int, List[IssueLineLotRead]] = {}
    if db is None or not lines:
        return out
    ids = [l.id for l in lines]
    rows = db.execute(
        select(IssueLineAllocation, StockLedgerEntry.source_document_number)
        .join(StockLedgerEntry, StockLedgerEntry.id == IssueLineAllocation.lot_entry_id)
        .where(IssueLineAllocation.issue_line_id.in_(ids), IssueLineAllocation.kind == "ISSUE")
        .order_by(IssueLineAllocation.issue_line_id, IssueLineAllocation.rank_in_order, IssueLineAllocation.id)
    ).all()
    for alloc, number in rows:
        out.setdefault(alloc.issue_line_id, []).append(IssueLineLotRead(
            lot_entry_id=alloc.lot_entry_id, source_document_number=number, quantity=alloc.quantity,
            rank=alloc.rank_in_order, is_deviation=alloc.is_deviation, recorded=True,
        ))
    for l in lines:
        if l.id in out or not l.lot_selection:
            continue
        for pick in parse_selection(l.lot_selection) or []:
            entry = db.get(StockLedgerEntry, pick["lot_entry_id"])
            out.setdefault(l.id, []).append(IssueLineLotRead(
                lot_entry_id=pick["lot_entry_id"], source_document_number=entry.source_document_number if entry else "?",
                quantity=pick["quantity"], recorded=False,
            ))
    return out
