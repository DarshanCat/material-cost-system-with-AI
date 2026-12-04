"""
One-time history backfill for Issue Method & GRN Lots (design sheet 7 "Old stock" and Phase 4).

Stock decreases posted BEFORE lot tracking (issues, scrap outward, negative audit adjustments) carry no lot. This replays each
item's stock ledger in POSTING order (entry id) and assigns every past decrease to lots by FIFO, so lot balances match the
item balance and issuing by lots can be switched on. Reversals give quantity back to the same lots the original took.

SAFE BY DEFAULT:
  * the default run is a DRY RUN: nothing is written, a report is printed (and saved with --report);
  * --apply is required to write, and --yes-backup-taken must be given too (take a Cloud SQL backup first);
  * only items WITHOUT any allocation are processed, so a rerun never duplicates; rows are marked is_backfill = true;
  * the stock ledger is never touched, only append-only issue_line_allocations rows are added, in ONE transaction.

Usage (from backend/):
  python -m app.maintenance.backfill_issue_lots                         # dry run, all items
  python -m app.maintenance.backfill_issue_lots --item FDY-RM-001       # dry run, one item
  python -m app.maintenance.backfill_issue_lots --report backfill.json  # dry run, save the full report
  python -m app.maintenance.backfill_issue_lots --apply --yes-backup-taken
"""
import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.issue_allocation import IssueLineAllocation
from app.models.item import MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry

ZERO = Decimal("0.0000")
Q4 = Decimal("0.0001")


@dataclass
class Row:
    consumer_entry_id: int
    lot_entry_id: int
    quantity: Decimal           # positive for ISSUE rows, negative for REVERSAL rows
    kind: str
    rank: int
    issue_line_id: Optional[int]


@dataclass
class ItemResult:
    item_id: int
    item_code: str
    rows: List[Row] = field(default_factory=list)
    anomalies: List[dict] = field(default_factory=list)
    ledger_balance: Decimal = ZERO
    lots_remaining: Decimal = ZERO
    skipped_reason: Optional[str] = None

    @property
    def reconciles(self) -> bool:
        return self.lots_remaining == self.ledger_balance and not self.anomalies


@dataclass
class BackfillPlan:
    items: List[ItemResult]

    @property
    def rows(self) -> int:
        return sum(len(i.rows) for i in self.items)

    def summary(self) -> dict:
        done = [i for i in self.items if not i.skipped_reason]
        return {
            "items_considered": len(self.items),
            "items_skipped_already_allocated": sum(1 for i in self.items if i.skipped_reason),
            "items_reconciled": sum(1 for i in done if i.reconciles),
            "items_with_problems": sum(1 for i in done if not i.reconciles),
            "allocation_rows_to_write": self.rows,
        }


def _q(v) -> Decimal:
    return Decimal(str(v)).quantize(Q4)


def _is_lot(e: StockLedgerEntry) -> bool:
    return e.movement_type != MovementType.REVERSAL.value and e.quantity_delta > 0


def _is_outward(e: StockLedgerEntry) -> bool:
    return e.movement_type != MovementType.REVERSAL.value and e.quantity_delta < 0


def plan_item(item: MaterialItem, entries: List[StockLedgerEntry]) -> ItemResult:
    """Replay one item's ledger (entries in posting order) and decide the lot of every past decrease."""
    res = ItemResult(item_id=item.id, item_code=item.item_code)
    by_id = {e.id: e for e in entries}
    remaining: Dict[int, Decimal] = {}                    # lot entry id -> quantity left
    order_key: Dict[int, tuple] = {}
    taken: Dict[int, List[Tuple[int, Decimal, int]]] = {}  # outward entry id -> [(lot id, qty, rank)]
    res.ledger_balance = _q(sum((e.quantity_delta for e in entries), ZERO))

    for e in entries:                                      # posting order
        delta = _q(e.quantity_delta)
        if delta == 0:
            continue
        if _is_lot(e):
            remaining[e.id] = delta
            order_key[e.id] = (e.transaction_date, e.posted_at, e.id)
            continue
        line_id = e.source_line_id if e.source_document_type == SourceDocumentType.ISSUE.value else None
        if _is_outward(e):
            need = -delta
            open_ids = sorted((i for i, r in remaining.items() if r > 0), key=lambda i: order_key[i])
            picks: List[Tuple[int, Decimal, int]] = []
            for rank, lot_id in enumerate(open_ids, start=1):
                if need <= 0:
                    break
                take = min(remaining[lot_id], need)
                picks.append((lot_id, take, rank))
                remaining[lot_id] -= take
                need -= take
            if need > 0:
                res.anomalies.append({"type": "SHORTFALL", "entry": e.entry_number, "entry_id": e.id,
                                      "document": e.source_document_number, "quantity_without_lot": str(need),
                                      "detail": "this decrease is larger than the lots recorded before it (missing opening balance or receipt)"})
            taken[e.id] = picks
            for lot_id, qty, rank in picks:
                res.rows.append(Row(e.id, lot_id, qty, "ISSUE", rank, line_id))
            continue
        # REVERSAL entry
        orig = by_id.get(e.reversal_of_entry_id) if e.reversal_of_entry_id else None
        if orig is None:
            res.anomalies.append({"type": "REVERSAL_WITHOUT_ORIGINAL", "entry": e.entry_number, "entry_id": e.id,
                                  "detail": "reversal entry does not point at an entry of this item"})
            continue
        if _is_outward(orig):                              # an issue / waste / audit decrease was reversed: give it back
            orig_line = orig.source_line_id if orig.source_document_type == SourceDocumentType.ISSUE.value else None
            for lot_id, qty, rank in taken.get(orig.id, []):
                remaining[lot_id] += qty
                res.rows.append(Row(e.id, lot_id, -qty, "REVERSAL", rank, orig_line))
        elif _is_lot(orig):                                # a receipt was reversed: the lot closes
            amount = -delta
            if remaining.get(orig.id, ZERO) < amount:
                res.anomalies.append({"type": "LOT_REVERSED_AFTER_USE", "entry": e.entry_number, "entry_id": e.id,
                                      "document": orig.source_document_number,
                                      "detail": f"receipt reversed although only {remaining.get(orig.id, ZERO)} of {amount} was still in the lot"})
                remaining[orig.id] = ZERO
            else:
                remaining[orig.id] -= amount
        else:
            res.anomalies.append({"type": "REVERSAL_OF_UNKNOWN_KIND", "entry": e.entry_number, "entry_id": e.id,
                                  "detail": "reversal of a reversal or of a zero-quantity entry"})
    res.lots_remaining = _q(sum((r for r in remaining.values() if r > 0), ZERO))
    return res


def plan_backfill(db: Session, item_code: Optional[str] = None) -> BackfillPlan:
    q = select(MaterialItem).order_by(MaterialItem.id)
    if item_code:
        q = q.where(MaterialItem.item_code == item_code)
    items = db.execute(q).scalars().all()
    already = {r[0] for r in db.execute(
        select(StockLedgerEntry.material_item_id).join(IssueLineAllocation, IssueLineAllocation.lot_entry_id == StockLedgerEntry.id).distinct()
    )}
    entries_by_item: Dict[int, List[StockLedgerEntry]] = defaultdict(list)
    for e in db.execute(select(StockLedgerEntry).order_by(StockLedgerEntry.id)).scalars():
        entries_by_item[e.material_item_id].append(e)
    results: List[ItemResult] = []
    for it in items:
        entries = entries_by_item.get(it.id)
        if not entries:
            continue
        if it.id in already:
            results.append(ItemResult(it.id, it.item_code, skipped_reason="already has lot allocations"))
            continue
        results.append(plan_item(it, entries))
    return BackfillPlan(results)


def apply_plan(db: Session, plan: BackfillPlan) -> int:
    """Write every planned row in ONE transaction. Returns the number of rows written."""
    written = 0
    for item in plan.items:
        if item.skipped_reason:
            continue
        for r in item.rows:
            db.add(IssueLineAllocation(
                issue_line_id=r.issue_line_id, lot_entry_id=r.lot_entry_id, consumer_entry_id=r.consumer_entry_id,
                kind=r.kind, quantity=r.quantity, rank_in_order=r.rank, is_deviation=False, is_backfill=True,
            ))
            written += 1
    db.commit()
    return written


def report(plan: BackfillPlan) -> dict:
    return {
        "summary": plan.summary(),
        "problems": [
            {"item": i.item_code, "ledger_balance": str(i.ledger_balance), "lots_remaining": str(i.lots_remaining),
             "anomalies": i.anomalies}
            for i in plan.items if not i.skipped_reason and not i.reconciles
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--item", help="only this item code")
    ap.add_argument("--apply", action="store_true", help="write the allocations (default is a dry run)")
    ap.add_argument("--yes-backup-taken", action="store_true", help="required with --apply: confirms a database backup exists")
    ap.add_argument("--report", help="save the full report as JSON to this file")
    args = ap.parse_args(argv)
    if args.apply and not args.yes_backup_taken:
        print("Refusing to write: add --yes-backup-taken once a database backup has been taken.", file=sys.stderr)
        return 2

    from app.db.session import SessionLocal
    with SessionLocal() as db:
        plan = plan_backfill(db, args.item)
        rep = report(plan)
        print(json.dumps(rep["summary"], indent=2))
        for p in rep["problems"][:25]:
            print(f"  PROBLEM {p['item']}: ledger {p['ledger_balance']} vs lots {p['lots_remaining']}; "
                  + ", ".join(sorted({a['type'] for a in p['anomalies']})) or "balance differs")
        if len(rep["problems"]) > 25:
            print(f"  ... and {len(rep['problems']) - 25} more (see --report)")
        if args.report:
            with open(args.report, "w") as fh:
                json.dump(rep, fh, indent=2)
            print(f"Report saved to {args.report}")
        if not args.apply:
            print("DRY RUN: nothing was written.")
            return 0
        if rep["summary"]["items_with_problems"]:
            print("Items with problems above are still written as far as lots allow; review them before switching lots on.")
        n = apply_plan(db, plan)
        print(f"Wrote {n} allocation rows (is_backfill = true).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
