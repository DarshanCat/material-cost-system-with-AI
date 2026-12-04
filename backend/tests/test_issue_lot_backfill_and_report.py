"""Phase 4 of Issue Method & GRN Lots: history backfill (dry run first) and the deviation report."""
from datetime import date, datetime, timezone
from decimal import Decimal
from itertools import count

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.maintenance import backfill_issue_lots as bf
from app.models.department import Department
from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry
from app.models.uom import UOM

_seq = count(1)


@pytest.fixture(autouse=True)
def _stores_login(client, stores_headers):
    client.headers.update(stores_headers)


def _item(db, code="FDY-RM-701"):
    dept = db.query(Department).filter_by(code="FDY").first()
    uom = db.query(UOM).filter_by(code="KG").first()
    it = MaterialItem(item_code=code, name=f"Item {code}", department_id=dept.id, category="RAW_MATERIALS", base_uom_id=uom.id)
    db.add(it)
    db.commit()
    return it


def _e(db, item, delta, day, movement, doc_type, reversal_of=None, line_id=None, doc_no=None):
    n = next(_seq)
    e = StockLedgerEntry(
        entry_number=f"STK-BF-{n:05d}", posting_group_id=f"PG-BF-{n}", material_item_id=item.id, uom_id=item.base_uom_id,
        transaction_date=day, posted_at=datetime(day.year, day.month, day.day, 9, tzinfo=timezone.utc),
        movement_type=movement, quantity_delta=Decimal(str(delta)), source_document_type=doc_type, source_document_id=n,
        source_line_id=line_id if line_id is not None else 7000 + n, source_document_number=doc_no or f"DOC-BF-{n}",
        posted_by="t", reversal_of_entry_id=reversal_of)
    db.add(e)
    db.commit()
    return e


def _lot(db, item, qty, day, no):
    return _e(db, item, qty, day, MovementType.INWARD_RECEIPT.value, SourceDocumentType.GRN.value, doc_no=no)


def _legacy_issue(db, item, qty, day):
    """An issue posted before lot tracking: slip + line + outward entry, no allocation."""
    n = next(_seq)
    h = MaterialIssueHeader(issue_slip_number=f"ISS-BF-{n}", issue_date=day, issuing_department_id=item.department_id,
                            receiving_department_id=item.department_id, status="APPROVED", created_by="t")
    db.add(h)
    db.flush()
    ln = MaterialIssueLineItem(issue_id=h.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id, quantity=Decimal(str(qty)))
    db.add(ln)
    db.commit()
    return _e(db, item, -qty, day, MovementType.OUTWARD_ISSUE.value, SourceDocumentType.ISSUE.value, line_id=ln.id, doc_no=h.issue_slip_number), ln


def _plan(db, item):
    plan = bf.plan_backfill(db, item.item_code)
    return plan, plan.items[0]


# ---------------------------------------------------------------- backfill

def test_past_issues_are_assigned_to_lots_by_fifo(db_session):
    it = _item(db_session)
    a, b = _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A"), _lot(db_session, it, 25, date(2026, 10, 5), "GRN-B")
    i1, l1 = _legacy_issue(db_session, it, 30, date(2026, 10, 10))
    i2, l2 = _legacy_issue(db_session, it, 20, date(2026, 10, 12))
    _, res = _plan(db_session, it)
    assert [(r.consumer_entry_id, r.lot_entry_id, r.quantity, r.rank, r.issue_line_id) for r in res.rows] == [
        (i1.id, a.id, Decimal("30.0000"), 1, l1.id),
        (i2.id, a.id, Decimal("10.0000"), 1, l2.id),
        (i2.id, b.id, Decimal("10.0000"), 2, l2.id)]
    assert res.lots_remaining == res.ledger_balance == Decimal("15.0000") and res.reconciles


def test_reversal_gives_quantity_back_to_the_same_lots(db_session):
    it = _item(db_session)
    a, b = _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A"), _lot(db_session, it, 25, date(2026, 10, 5), "GRN-B")
    i1, l1 = _legacy_issue(db_session, it, 50, date(2026, 10, 10))
    _e(db_session, it, 50, date(2026, 10, 11), MovementType.REVERSAL.value, SourceDocumentType.MANUAL_REVERSAL.value, reversal_of=i1.id)
    _, res = _plan(db_session, it)
    assert sorted((r.kind, r.lot_entry_id, r.quantity) for r in res.rows) == sorted([
        ("ISSUE", a.id, Decimal("40.0000")), ("ISSUE", b.id, Decimal("10.0000")),
        ("REVERSAL", a.id, Decimal("-40.0000")), ("REVERSAL", b.id, Decimal("-10.0000"))])
    assert res.lots_remaining == Decimal("65.0000") and res.reconciles
    assert all(r.issue_line_id == l1.id for r in res.rows)


def test_a_reversed_receipt_closes_its_lot(db_session):
    it = _item(db_session)
    a, b = _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A"), _lot(db_session, it, 25, date(2026, 10, 5), "GRN-B")
    _e(db_session, it, -40, date(2026, 10, 6), MovementType.REVERSAL.value, SourceDocumentType.MANUAL_REVERSAL.value, reversal_of=a.id)
    _legacy_issue(db_session, it, 10, date(2026, 10, 10))
    _, res = _plan(db_session, it)
    assert [(r.lot_entry_id, r.quantity) for r in res.rows] == [(b.id, Decimal("10.0000"))]     # lot A is closed
    assert res.reconciles


def test_decrease_larger_than_the_lots_is_reported_not_hidden(db_session):
    it = _item(db_session)
    _lot(db_session, it, 10, date(2026, 10, 1), "GRN-A")
    _e(db_session, it, 25, date(2026, 10, 2), MovementType.REVERSAL.value, SourceDocumentType.MANUAL_REVERSAL.value, reversal_of=None)  # stray positive
    _legacy_issue(db_session, it, 30, date(2026, 10, 10))
    _, res = _plan(db_session, it)
    kinds = {a["type"] for a in res.anomalies}
    assert "SHORTFALL" in kinds and "REVERSAL_WITHOUT_ORIGINAL" in kinds and not res.reconciles


def test_receipt_reversed_after_use_is_flagged(db_session):
    it = _item(db_session)
    a = _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A")
    _lot(db_session, it, 100, date(2026, 10, 2), "GRN-B")
    _legacy_issue(db_session, it, 30, date(2026, 10, 3))
    _e(db_session, it, -40, date(2026, 10, 4), MovementType.REVERSAL.value, SourceDocumentType.MANUAL_REVERSAL.value, reversal_of=a.id)
    _, res = _plan(db_session, it)
    assert "LOT_REVERSED_AFTER_USE" in {x["type"] for x in res.anomalies}


def test_dry_run_writes_nothing_and_apply_makes_lots_match_the_balance(client, db_session):
    it = _item(db_session)
    _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A")
    _lot(db_session, it, 25, date(2026, 10, 5), "GRN-B")
    _legacy_issue(db_session, it, 30, date(2026, 10, 10))
    plan = bf.plan_backfill(db_session)
    assert db_session.query(IssueLineAllocation).count() == 0              # planning only reads
    before = client.get(f"/api/v1/items/{it.id}/lots").json()
    assert before["lots_match_balance"] is False                           # lots still show 65, balance is 35
    assert bf.apply_plan(db_session, plan) == 1
    rows = db_session.query(IssueLineAllocation).all()
    assert all(r.is_backfill and not r.is_deviation for r in rows)
    after = client.get(f"/api/v1/items/{it.id}/lots").json()
    assert after["lots_match_balance"] is True and Decimal(after["lots_remaining_total"]) == Decimal("35")
    assert [(l["source_document_number"], Decimal(l["quantity_remaining"])) for l in after["lots"]] == [("GRN-A", Decimal("10")), ("GRN-B", Decimal("25"))]


def test_rerun_skips_items_that_already_have_allocations(db_session):
    it = _item(db_session)
    _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A")
    _legacy_issue(db_session, it, 10, date(2026, 10, 10))
    bf.apply_plan(db_session, bf.plan_backfill(db_session))
    plan2 = bf.plan_backfill(db_session)
    assert plan2.items[0].skipped_reason and plan2.rows == 0
    assert bf.apply_plan(db_session, plan2) == 0
    assert db_session.query(IssueLineAllocation).count() == 1


def test_apply_without_backup_confirmation_is_refused():
    assert bf.main(["--apply"]) == 2


def test_issuing_by_lots_works_after_a_backfill(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)
    it = _item(db_session)
    _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A")
    _lot(db_session, it, 25, date(2026, 10, 5), "GRN-B")
    _legacy_issue(db_session, it, 30, date(2026, 10, 10))
    bf.apply_plan(db_session, bf.plan_backfill(db_session))
    fdy = db_session.query(Department).filter_by(code="FDY").first()
    msp = db_session.query(Department).filter_by(code="MSP").first()
    r = client.post("/api/v1/issues/?direct_issue=true", json={
        "issue_date": "2026-12-01", "issuing_department_id": fdy.id, "receiving_department_id": msp.id,
        "lines": [{"line_number": 1, "material_item_id": it.id, "uom_id": it.base_uom_id, "quantity": "20"}]})
    assert r.status_code == 201, r.text
    assert [(l["source_document_number"], Decimal(l["quantity"])) for l in r.json()["lines"][0]["lots"]] == [("GRN-A", Decimal("10")), ("GRN-B", Decimal("10"))]


# ---------------------------------------------------------------- flag and report

def test_lots_response_says_whether_lot_selection_is_required(client, db_session, monkeypatch):
    it = _item(db_session)
    _lot(db_session, it, 5, date(2026, 10, 1), "GRN-A")
    assert client.get(f"/api/v1/items/{it.id}/lots").json()["lots_required"] is False
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)
    assert client.get(f"/api/v1/items/{it.id}/lots").json()["lots_required"] is True


def _issue(client, db, item, qty, **extra):
    fdy = db.query(Department).filter_by(code="FDY").first()
    msp = db.query(Department).filter_by(code="MSP").first()
    return client.post("/api/v1/issues/?direct_issue=true", json={
        "issue_date": "2026-12-01", "issuing_department_id": fdy.id, "receiving_department_id": msp.id,
        "lines": [{"line_number": 1, "material_item_id": item.id, "uom_id": item.base_uom_id, "quantity": qty, **extra}]})


def test_deviation_report_lists_only_deviations_and_is_management_only(client, db_session, monkeypatch, management_headers, admin_headers):
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)
    it = _item(db_session)
    _lot(db_session, it, 40, date(2026, 10, 1), "GRN-A")
    _lot(db_session, it, 60, date(2026, 11, 1), "GRN-B")
    assert _issue(client, db_session, it, "10").status_code == 201                                   # as proposed: not listed
    r = _issue(client, db_session, it, "20", method="LIFO", override_reason="Customer wants fresh batch")
    assert r.status_code == 201
    assert client.get("/api/v1/issues/deviations").status_code == 403                                 # Stores cannot read it
    rep = client.get("/api/v1/issues/deviations", headers=management_headers).json()
    assert rep["slips"] == 1 and rep["lines"] == 1 and Decimal(rep["total_quantity"]) == Decimal("20")
    row = rep["rows"][0]
    assert (row["lot_number"], row["method_applied"], row["master_method"], row["reason"], row["status"]) == \
        ("GRN-B", "LIFO", "FIFO", "Customer wants fresh batch", "APPROVED")
    assert client.get("/api/v1/issues/deviations", headers=admin_headers).status_code == 200
    client.post(f"/api/v1/issues/{r.json()['id']}/reverse", json={"reason": "wrong dept"}, headers=management_headers)
    rep2 = client.get("/api/v1/issues/deviations", headers=management_headers).json()
    assert len(rep2["rows"]) == 1 and rep2["rows"][0]["status"] == "REVERSED"          # still listed, marked
    assert rep2["slips"] == 0 and Decimal(rep2["total_quantity"]) == 0                  # but not counted
    none = client.get("/api/v1/issues/deviations?date_from=2027-01-01", headers=management_headers).json()
    assert none["rows"] == [] and none["slips"] == 0
    other = client.get(f"/api/v1/issues/deviations?item_id={it.id + 99}", headers=management_headers).json()
    assert other["rows"] == []
