"""
Phase 1 of Issue Method & GRN Lots: item.issue_method, the append-only issue_line_allocations table and the
read-only lot list (GET /items/{id}/lots). Issuing itself is untouched, so nothing here changes stock.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from itertools import count

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.exc import IntegrityError

from app.db.allocation_guard import AllocationImmutableError, TABLE, pg_upgrade_sql
from app.models.department import Department
from app.models.grn import GRNHeader, GRNLineItem
from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry
from app.models.oms_notice import OmsMeltingStock, OmsRejectionGrn, OmsRejectionNotice
from app.models.uom import UOM

_seq = count(1)


def _item(db, code="FDY-RM-501", method=None):
    dept = db.query(Department).filter_by(code="FDY").first()
    uom = db.query(UOM).filter_by(code="KG").first()
    kw = {"issue_method": method} if method else {}
    it = MaterialItem(item_code=code, name=f"Item {code}", department_id=dept.id, category="RAW_MATERIALS",
                      base_uom_id=uom.id, **kw)
    db.add(it)
    db.commit()
    return it


def _entry(db, item, qty, day, movement=MovementType.INWARD_RECEIPT, doc_type=SourceDocumentType.GRN.value,
           doc_no=None, line_id=None, reversal_of=None, posted_hour=9):
    n = next(_seq)
    e = StockLedgerEntry(
        entry_number=f"STK-T-{n:05d}", posting_group_id=f"PG-{n}", material_item_id=item.id, uom_id=item.base_uom_id,
        transaction_date=day, posted_at=datetime(day.year, day.month, day.day, posted_hour, tzinfo=timezone.utc),
        movement_type=movement.value if hasattr(movement, "value") else movement, quantity_delta=Decimal(str(qty)),
        source_document_type=doc_type, source_document_id=n, source_line_id=line_id if line_id is not None else 1000 + n,
        source_document_number=doc_no or f"DOC-{n}", posted_by="t", reversal_of_entry_id=reversal_of,
    )
    db.add(e)
    db.commit()
    return e


def _issue_line(db, item, qty="1"):
    n = next(_seq)
    h = MaterialIssueHeader(issue_slip_number=f"ISS-T-{n}", issue_date=date(2026, 11, 30),
                            issuing_department_id=item.department_id, receiving_department_id=item.department_id,
                            created_by="t")
    db.add(h)
    db.flush()
    ln = MaterialIssueLineItem(issue_id=h.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id,
                               quantity=Decimal(qty))
    db.add(ln)
    db.commit()
    return ln


def _alloc(db, line, lot, qty, kind="ISSUE", rank=1):
    # the outward (or reversal) ledger entry that took / gave back the stock
    item = db.get(MaterialItem, lot.material_item_id)
    consumer = _entry(db, item, -abs(Decimal(str(qty))) if kind == "ISSUE" else abs(Decimal(str(qty))),
                      date(2026, 11, 30), movement=MovementType.OUTWARD_ISSUE if kind == "ISSUE" else MovementType.REVERSAL,
                      doc_type=SourceDocumentType.ISSUE.value)
    a = IssueLineAllocation(issue_line_id=line.id, lot_entry_id=lot.id, consumer_entry_id=consumer.id, kind=kind,
                            quantity=Decimal(str(qty)), rank_in_order=rank)
    db.add(a)
    db.commit()
    return a


def _three_lots(db, item):
    return (_entry(db, item, 40, date(2026, 10, 10), doc_no="GRN-20261010-0001"),
            _entry(db, item, 25, date(2026, 11, 2), doc_no="GRN-20261102-0003"),
            _entry(db, item, 60, date(2026, 11, 20), doc_no="GRN-20261120-0007"))


def _get(client, headers, item, **params):
    return client.get(f"/api/v1/items/{item.id}/lots", params=params, headers=headers)


# ---------------------------------------------------------------- master field

def test_new_item_defaults_to_fifo(db_session):
    assert _item(db_session).issue_method == "FIFO"


def test_item_method_must_be_fifo_or_lifo(db_session):
    it = _item(db_session)
    it.issue_method = "AVG"
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_item_read_shows_method(client, stores_headers, db_session):
    it = _item(db_session, method="LIFO")
    r = client.get(f"/api/v1/items/{it.id}", headers=stores_headers)
    assert r.status_code == 200 and r.json()["issue_method"] == "LIFO"


def test_method_change_needs_reason_is_audited_and_management_only(client, db_session, management_headers, stores_headers):
    from app.models.item_code import ItemMasterAuditLog
    from app.services.item_code_service import ItemCodeService  # noqa: F401
    it = _item(db_session)
    url = f"/api/v1/items/{it.id}"
    assert client.put(url, json={"issue_method": "LIFO", "change_reason": "Stores policy change"}, headers=stores_headers).status_code == 403
    no_reason = client.put(url, json={"issue_method": "LIFO"}, headers=management_headers)
    assert no_reason.status_code == 400 and "issue_method" in no_reason.json()["detail"]
    bad = client.put(url, json={"issue_method": "AVG", "change_reason": "Stores policy change"}, headers=management_headers)
    assert bad.status_code == 422
    ok = client.put(url, json={"issue_method": "lifo", "change_reason": "Stores policy change"}, headers=management_headers)
    assert ok.status_code == 200 and ok.json()["issue_method"] == "LIFO"
    log = db_session.query(ItemMasterAuditLog).filter_by(material_item_id=it.id, field_name="issue_method").one()
    assert (log.old_value, log.new_value, log.reason) == ("FIFO", "LIFO", "Stores policy change")
    same = client.put(url, json={"issue_method": "LIFO", "change_reason": "again"}, headers=management_headers)
    assert same.status_code == 200
    assert db_session.query(ItemMasterAuditLog).filter_by(material_item_id=it.id, field_name="issue_method").count() == 1


# ---------------------------------------------------------------- lot list

def test_fifo_and_lifo_order(client, stores_headers, db_session):
    it = _item(db_session)
    a, b, c = _three_lots(db_session, it)
    fifo = _get(client, stores_headers, it).json()
    assert fifo["method"] == "FIFO" and fifo["master_method"] == "FIFO"
    assert [l["lot_entry_id"] for l in fifo["lots"]] == [a.id, b.id, c.id]
    assert [l["rank"] for l in fifo["lots"]] == [1, 2, 3]
    lifo = _get(client, stores_headers, it, method="lifo").json()
    assert lifo["method"] == "LIFO" and lifo["master_method"] == "FIFO"
    assert [l["lot_entry_id"] for l in lifo["lots"]] == [c.id, b.id, a.id]
    assert Decimal(fifo["lots_remaining_total"]) == Decimal("125")


def test_default_follows_item_master_method(client, stores_headers, db_session):
    it = _item(db_session, method="LIFO")
    a, b, c = _three_lots(db_session, it)
    body = _get(client, stores_headers, it).json()
    assert body["method"] == "LIFO" and [l["lot_entry_id"] for l in body["lots"]] == [c.id, b.id, a.id]


def test_same_day_lots_ordered_by_time_then_id(client, stores_headers, db_session):
    it = _item(db_session)
    late = _entry(db_session, it, 5, date(2026, 11, 5), posted_hour=15)
    early = _entry(db_session, it, 5, date(2026, 11, 5), posted_hour=8)
    same_time_1 = _entry(db_session, it, 5, date(2026, 11, 6), posted_hour=9)
    same_time_2 = _entry(db_session, it, 5, date(2026, 11, 6), posted_hour=9)
    ids = [l["lot_entry_id"] for l in _get(client, stores_headers, it).json()["lots"]]
    assert ids == [early.id, late.id, same_time_1.id, same_time_2.id]


def test_invalid_method_and_unknown_item(client, stores_headers, db_session):
    it = _item(db_session)
    assert _get(client, stores_headers, it, method="AVG").status_code == 422
    assert client.get("/api/v1/items/999999/lots", headers=stores_headers).status_code == 404


def test_allocations_reduce_remaining_and_reversals_give_back(client, stores_headers, db_session):
    it = _item(db_session)
    a, b, c = _three_lots(db_session, it)
    ln = _issue_line(db_session, it, "50")
    _alloc(db_session, ln, a, 40, rank=1)
    _alloc(db_session, ln, b, 10, rank=2)
    body = _get(client, stores_headers, it).json()
    rem = {l["lot_entry_id"]: Decimal(l["quantity_remaining"]) for l in body["lots"]}
    assert a.id not in rem                       # fully used lots are hidden
    assert rem[b.id] == Decimal("15") and rem[c.id] == Decimal("60")
    assert _get(client, stores_headers, it, include_empty="true").json()["lots"][0]["quantity_remaining"] == "0.0000"

    _alloc(db_session, ln, b, -10, kind="REVERSAL", rank=2)
    rem = {l["lot_entry_id"]: Decimal(l["quantity_remaining"]) for l in _get(client, stores_headers, it).json()["lots"]}
    assert rem[b.id] == Decimal("25")


def test_reversed_grn_closes_its_lot(client, stores_headers, db_session):
    it = _item(db_session)
    a = _entry(db_session, it, 40, date(2026, 10, 10))
    _entry(db_session, it, -40, date(2026, 10, 12), movement=MovementType.REVERSAL, reversal_of=a.id,
           doc_type=SourceDocumentType.MANUAL_REVERSAL.value)
    body = _get(client, stores_headers, it).json()
    assert body["lots"] == [] and Decimal(body["lots_remaining_total"]) == 0
    closed = _get(client, stores_headers, it, include_empty="true").json()["lots"][0]
    assert Decimal(closed["quantity_reversed"]) == Decimal("-40") and Decimal(closed["quantity_remaining"]) == 0


def test_outward_and_reversal_entries_are_not_lots(client, stores_headers, db_session):
    it = _item(db_session)
    a = _entry(db_session, it, 100, date(2026, 10, 1))
    _entry(db_session, it, -30, date(2026, 10, 5), movement=MovementType.OUTWARD_ISSUE, doc_type=SourceDocumentType.ISSUE.value)
    _entry(db_session, it, 30, date(2026, 10, 6), movement=MovementType.REVERSAL, doc_type=SourceDocumentType.MANUAL_REVERSAL.value)
    body = _get(client, stores_headers, it).json()
    assert [l["lot_entry_id"] for l in body["lots"]] == [a.id]


def test_balance_check_flags_issues_without_lots(client, stores_headers, db_session):
    it = _item(db_session)
    _entry(db_session, it, 100, date(2026, 10, 1))
    assert _get(client, stores_headers, it).json()["lots_match_balance"] is True
    _entry(db_session, it, -30, date(2026, 10, 5), movement=MovementType.OUTWARD_ISSUE, doc_type=SourceDocumentType.ISSUE.value)
    body = _get(client, stores_headers, it).json()
    assert Decimal(body["item_balance"]) == Decimal("70")
    assert body["lots_match_balance"] is False and Decimal(body["unallocated_quantity"]) == Decimal("30")


def test_grn_lot_shows_rate_qa_and_blank_rate(client, stores_headers, db_session):
    it = _item(db_session)
    n = next(_seq)
    grn = GRNHeader(grn_number=f"GRN-20261102-{n:04d}", receipt_date=date(2026, 11, 2), status="APPROVED",
                    created_by="t", quality_inspection_status="CONDITIONALLY_ACCEPTED")
    db_session.add(grn)
    db_session.flush()
    l1 = GRNLineItem(grn_id=grn.id, line_number=1, material_item_id=it.id, uom_id=it.base_uom_id,
                     quantity=Decimal("25"), rate_ex_gst=Decimal("64.50"))
    l2 = GRNLineItem(grn_id=grn.id, line_number=2, material_item_id=it.id, uom_id=it.base_uom_id,
                     quantity=Decimal("10"), rate_ex_gst=None)
    db_session.add_all([l1, l2])
    db_session.commit()
    _entry(db_session, it, 25, date(2026, 11, 2), doc_no=grn.grn_number, line_id=l1.id)
    _entry(db_session, it, 10, date(2026, 11, 3), doc_no=grn.grn_number, line_id=l2.id)
    _entry(db_session, it, 5, date(2026, 11, 4), movement=MovementType.OPENING_BALANCE,
           doc_type=SourceDocumentType.OPENING_BALANCE.value, doc_no="OB-1", line_id=777)
    lots = _get(client, stores_headers, it).json()["lots"]
    assert Decimal(lots[0]["rate_ex_gst"]) == Decimal("64.50") and lots[0]["qa_result"] == "CONDITIONALLY_ACCEPTED" and lots[0]["qa_warning"] is True
    assert lots[1]["rate_ex_gst"] is None            # shown as "no rate", never zero
    assert lots[2]["rate_ex_gst"] is None and lots[2]["qa_result"] is None and lots[2]["qa_warning"] is False


def test_melting_lot_shows_rejection_grn_details(client, stores_headers, db_session):
    it = _item(db_session, code="FDY-RM-777")
    e = _entry(db_session, it, 18.5, date(2026, 12, 2), movement=MovementType.INTERNAL_INWARD, doc_type="OMS_REJECTION",
               doc_no="RGRN-20261202-0001", line_id=5)
    notice = OmsRejectionNotice(mrb_id="mrb-1", mrb_number="MRB-00042", work_order_number="WO-9", part_number="P-1",
                                heat_number="H-77", pieces=6, payload_fingerprint="x")
    db_session.add(notice)
    db_session.flush()
    rg = OmsRejectionGrn(grn_number="RGRN-20261202-0001", notice_id=notice.id, pieces_received=6,
                         weight_kg=Decimal("18.5"), created_by="t")
    db_session.add(rg)
    db_session.flush()
    db_session.add(OmsMeltingStock(notice_id=notice.id, grn_id=rg.id, material_item_id=it.id, ledger_entry_id=e.id,
                                   weight_kg=Decimal("18.5"), pieces=6, posted_by="t"))
    db_session.commit()
    lot = _get(client, stores_headers, it).json()["lots"][0]
    assert lot["oms"] == {"rejection_grn_number": "RGRN-20261202-0001", "mrb_number": "MRB-00042",
                          "work_order_number": "WO-9", "part_number": "P-1", "heat_number": "H-77", "pieces": 6}


def test_lots_endpoint_permissions(client, anon_client, db_session, stores_headers, admin_headers, foundry_headers):
    it = _item(db_session)
    assert anon_client.get(f"/api/v1/items/{it.id}/lots").status_code == 401
    assert _get(client, stores_headers, it).status_code == 200
    assert _get(client, admin_headers, it).status_code == 200


def test_listing_lots_changes_nothing(client, stores_headers, db_session):
    it = _item(db_session)
    _three_lots(db_session, it)
    before = db_session.query(StockLedgerEntry).count()
    _get(client, stores_headers, it)
    assert db_session.query(StockLedgerEntry).count() == before
    assert db_session.query(IssueLineAllocation).count() == 0


# ---------------------------------------------------------------- allocations table

def test_allocation_check_constraints(db_session):
    it = _item(db_session)
    a = _entry(db_session, it, 10, date(2026, 10, 1))
    ln = _issue_line(db_session, it)
    for kind, qty in (("ISSUE", -1), ("ISSUE", 0), ("REVERSAL", 1), ("OTHER", 1)):
        db_session.add(IssueLineAllocation(issue_line_id=ln.id, lot_entry_id=a.id, consumer_entry_id=a.id, kind=kind, quantity=Decimal(qty), rank_in_order=1))
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()


def test_allocations_are_append_only(db_session):
    it = _item(db_session)
    a = _entry(db_session, it, 10, date(2026, 10, 1))
    ln = _issue_line(db_session, it)
    row = _alloc(db_session, ln, a, 5)
    row.quantity = Decimal("6")
    with pytest.raises(AllocationImmutableError):
        db_session.commit()
    db_session.rollback()
    with pytest.raises(AllocationImmutableError):
        db_session.execute(update(IssueLineAllocation).values(quantity=Decimal("1")))
    with pytest.raises(AllocationImmutableError):
        db_session.execute(delete(IssueLineAllocation))
    db_session.rollback()
    with pytest.raises(Exception):               # raw SQL hits the database trigger
        db_session.execute(text(f"DELETE FROM {TABLE}"))
        db_session.commit()
    db_session.rollback()
    assert db_session.query(IssueLineAllocation).count() == 1


def test_migration_020_trigger_sql_matches_guard():
    """The PostgreSQL trigger SQL is frozen inline in the migration; it must stay identical to the guard's."""
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "020_issue_method_and_lot_allocations.py"
    spec = importlib.util.spec_from_file_location("m020", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    norm = lambda stmts: [" ".join(s.split()) for s in stmts]
    assert norm(m._pg_upgrade_sql(TABLE)) == norm(pg_upgrade_sql(TABLE))
    assert m.down_revision == "019_oms_rejection_decisions"
