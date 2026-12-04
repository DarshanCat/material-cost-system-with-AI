"""
Phase 2 of Issue Method & GRN Lots: choosing, locking and recording the GRN lots of a stock decrease.
The switch ISSUE_LOT_ALLOCATION_ENABLED is OFF by default; most tests turn it on.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from itertools import count

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.models.department import Department
from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.issue_allocation import IssueLineAllocation
from app.models.item import MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry
from app.models.uom import UOM
from app.models.waste import DispositionType, WasteDispositionHeader, WasteDispositionLineItem, WasteStatus, WasteType
from app.services.ledger_service import get_material_stock_balance, reverse_stock_ledger_entry
from app.services.waste_service import approve_waste_disposition

_seq = count(1)


@pytest.fixture(autouse=True)
def _stores_login(client, stores_headers):
    client.headers.update(stores_headers)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)


def _item(db, code="FDY-RM-601", method=None):
    dept = db.query(Department).filter_by(code="FDY").first()
    uom = db.query(UOM).filter_by(code="KG").first()
    it = MaterialItem(item_code=code, name=f"Item {code}", department_id=dept.id, category="RAW_MATERIALS",
                      base_uom_id=uom.id, **({"issue_method": method} if method else {}))
    db.add(it)
    db.commit()
    return it


def _lot(db, item, qty, day, doc_no=None):
    n = next(_seq)
    e = StockLedgerEntry(
        entry_number=f"STK-P2-{n:05d}", posting_group_id=f"PG-P2-{n}", material_item_id=item.id, uom_id=item.base_uom_id,
        transaction_date=day, posted_at=datetime(day.year, day.month, day.day, 9, tzinfo=timezone.utc),
        movement_type=MovementType.INWARD_RECEIPT.value, quantity_delta=Decimal(str(qty)),
        source_document_type=SourceDocumentType.GRN.value, source_document_id=n, source_line_id=5000 + n,
        source_document_number=doc_no or f"GRN-P2-{n}", posted_by="t",
    )
    db.add(e)
    db.commit()
    return e


def _three(db, item):
    return (_lot(db, item, 40, date(2026, 10, 10), "GRN-A"), _lot(db, item, 25, date(2026, 11, 2), "GRN-B"),
            _lot(db, item, 60, date(2026, 11, 20), "GRN-C"))


def _payload(db, lines):
    fdy = db.query(Department).filter_by(code="FDY").first()
    msp = db.query(Department).filter_by(code="MSP").first()
    return {"issue_date": str(date(2026, 12, 1)), "issuing_department_id": fdy.id, "receiving_department_id": msp.id,
            "lines": [dict(line_number=i, uom_id=l["item"].base_uom_id, material_item_id=l["item"].id,
                           **{k: v for k, v in l.items() if k != "item"}) for i, l in enumerate(lines, 1)]}


def _direct(client, db, lines, headers=None):
    return client.post("/api/v1/issues/?direct_issue=true", json=_payload(db, lines), headers=headers or {})


def _rows(db, kind=None):
    q = select(IssueLineAllocation).order_by(IssueLineAllocation.id)
    if kind:
        q = q.where(IssueLineAllocation.kind == kind)
    return list(db.execute(q).scalars())


def _remaining(client, item):
    body = client.get(f"/api/v1/items/{item.id}/lots", params={"include_empty": "true", "method": "FIFO"}).json()
    return {l["source_document_number"]: Decimal(l["quantity_remaining"]) for l in body["lots"]}


# ------------------------------------------------------------------ switch off = unchanged

def test_switch_off_issue_is_unchanged_and_choices_are_refused(client, db_session):
    it = _item(db_session)
    _three(db_session, it)
    r = _direct(client, db_session, [{"item": it, "quantity": "50"}])
    assert r.status_code == 201 and _rows(db_session) == []
    assert r.json()["lines"][0]["lots"] == [] and r.json()["lines"][0]["method_applied"] is None
    refused = _direct(client, db_session, [{"item": it, "quantity": "5", "method": "LIFO", "override_reason": "x"}])
    assert refused.status_code == 409 and "not switched on" in refused.json()["detail"]
    assert Decimal(str(get_material_stock_balance(db_session, it.id)[0])) == Decimal("75")


# ------------------------------------------------------------------ proposals

def test_fifo_default_takes_oldest_lots_and_records_them(client, db_session, on):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    r = _direct(client, db_session, [{"item": it, "quantity": "50"}])
    assert r.status_code == 201, r.text
    lots = r.json()["lines"][0]["lots"]
    assert [(l["source_document_number"], Decimal(l["quantity"]), l["is_deviation"], l["recorded"]) for l in lots] == \
        [("GRN-A", Decimal("40"), False, True), ("GRN-B", Decimal("10"), False, True)]
    assert r.json()["lines"][0]["method_applied"] == "FIFO"
    assert _remaining(client, it) == {"GRN-A": Decimal("0"), "GRN-B": Decimal("15"), "GRN-C": Decimal("60")}
    assert all(row.kind == "ISSUE" and row.consumer_entry_id for row in _rows(db_session))


def test_lifo_master_method_takes_newest_first(client, db_session, on):
    it = _item(db_session, method="LIFO")
    _three(db_session, it)
    lots = _direct(client, db_session, [{"item": it, "quantity": "50"}]).json()["lines"][0]["lots"]
    assert [(l["source_document_number"], Decimal(l["quantity"])) for l in lots] == [("GRN-C", Decimal("50"))]


# ------------------------------------------------------------------ deviations

def test_switching_method_needs_a_reason_and_is_flagged(client, db_session, on):
    it = _item(db_session)
    _three(db_session, it)
    no = _direct(client, db_session, [{"item": it, "quantity": "50", "method": "LIFO"}])
    assert no.status_code == 422 and "reason" in no.json()["detail"]
    assert _rows(db_session) == []
    ok = _direct(client, db_session, [{"item": it, "quantity": "50", "method": "LIFO", "override_reason": "Customer asked for fresh batch"}])
    assert ok.status_code == 201
    line = ok.json()["lines"][0]
    assert line["method_applied"] == "LIFO" and line["method_override_reason"] == "Customer asked for fresh batch"
    assert [(l["source_document_number"], l["is_deviation"]) for l in line["lots"]] == [("GRN-C", True)]


def test_manual_pick_needs_reason_and_sum_must_match(client, db_session, on):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    pick = [{"lot_entry_id": b.id, "quantity": "25"}, {"lot_entry_id": c.id, "quantity": "25"}]
    assert _direct(client, db_session, [{"item": it, "quantity": "50", "allocations": pick}]).status_code == 422
    short = [{"lot_entry_id": b.id, "quantity": "25"}, {"lot_entry_id": c.id, "quantity": "20"}]
    r = _direct(client, db_session, [{"item": it, "quantity": "50", "allocations": short, "override_reason": "skip old lot"}])
    assert r.status_code == 422 and "add up to 45" in r.json()["detail"]
    ok = _direct(client, db_session, [{"item": it, "quantity": "50", "allocations": pick, "override_reason": "Old lot is oxidised"}])
    assert ok.status_code == 201
    assert [(l["source_document_number"], Decimal(l["quantity"]), l["is_deviation"]) for l in ok.json()["lines"][0]["lots"]] == \
        [("GRN-B", Decimal("25"), True), ("GRN-C", Decimal("25"), True)]
    assert _remaining(client, it)["GRN-A"] == Decimal("40")


def test_manual_pick_equal_to_proposal_is_not_a_deviation(client, db_session, on):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    pick = [{"lot_entry_id": a.id, "quantity": "40"}, {"lot_entry_id": b.id, "quantity": "10"}]
    r = _direct(client, db_session, [{"item": it, "quantity": "50", "allocations": pick}])
    assert r.status_code == 201 and all(l["is_deviation"] is False for l in r.json()["lines"][0]["lots"])


def test_bad_lot_choices_are_refused(client, db_session, on):
    it = _item(db_session)
    other = _item(db_session, "FDY-RM-602")
    a, b, c = _three(db_session, it)
    foreign = _lot(db_session, other, 100, date(2026, 11, 1))
    over = [{"lot_entry_id": b.id, "quantity": "30"}]
    r = _direct(client, db_session, [{"item": it, "quantity": "30", "allocations": over, "override_reason": "r"}])
    assert r.status_code == 409 and "25" in r.json()["detail"]
    r = _direct(client, db_session, [{"item": it, "quantity": "10", "allocations": [{"lot_entry_id": foreign.id, "quantity": "10"}], "override_reason": "r"}])
    assert r.status_code == 409 and "not a stock lot of this item" in r.json()["detail"]
    dup = [{"lot_entry_id": a.id, "quantity": "5"}, {"lot_entry_id": a.id, "quantity": "5"}]
    assert _direct(client, db_session, [{"item": it, "quantity": "10", "allocations": dup, "override_reason": "r"}]).status_code == 422
    assert _rows(db_session) == []


# ------------------------------------------------------------------ safety

def test_two_lines_of_one_item_never_over_allocate_a_lot(client, db_session, on):
    it = _item(db_session)
    _three(db_session, it)
    r = _direct(client, db_session, [{"item": it, "quantity": "30"}, {"item": it, "quantity": "30"}])
    assert r.status_code == 201
    l1, l2 = r.json()["lines"]
    assert [(x["source_document_number"], Decimal(x["quantity"])) for x in l1["lots"]] == [("GRN-A", Decimal("30"))]
    assert [(x["source_document_number"], Decimal(x["quantity"])) for x in l2["lots"]] == [("GRN-A", Decimal("10")), ("GRN-B", Decimal("20"))]
    assert min(_remaining(client, it).values()) >= 0


def test_second_issue_cannot_use_a_lot_the_first_emptied(client, db_session, on, management_headers):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    pick = [{"lot_entry_id": a.id, "quantity": "40"}]
    draft = client.post("/api/v1/issues/", json=_payload(db_session, [{"item": it, "quantity": "40", "allocations": pick, "override_reason": "oldest only"}]))
    assert draft.status_code == 201
    line = draft.json()["lines"][0]
    assert line["lots"][0]["recorded"] is False and line["lots"][0]["source_document_number"] == "GRN-A"
    issue_id = draft.json()["id"]
    assert _direct(client, db_session, [{"item": it, "quantity": "40"}]).status_code == 201   # takes lot A meanwhile
    client.post(f"/api/v1/issues/{issue_id}/submit", json={})
    before = db_session.query(StockLedgerEntry).count()
    r = client.post(f"/api/v1/issues/{issue_id}/approve", json={}, headers=management_headers)
    assert r.status_code == 409 and "Reload" in r.json()["detail"]
    db_session.expire_all()
    assert db_session.get(MaterialIssueHeader, issue_id).status == "SUBMITTED"
    assert db_session.query(StockLedgerEntry).count() == before          # nothing posted


def test_draft_with_selection_posts_exactly_that_selection_on_approval(client, db_session, on, management_headers):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    pick = [{"lot_entry_id": c.id, "quantity": "20"}]
    draft = client.post("/api/v1/issues/", json=_payload(db_session, [{"item": it, "quantity": "20", "allocations": pick, "override_reason": "newest lot"}]))
    issue_id = draft.json()["id"]
    client.post(f"/api/v1/issues/{issue_id}/submit", json={})
    r = client.post(f"/api/v1/issues/{issue_id}/approve", json={}, headers=management_headers)
    assert r.status_code == 200, r.text
    lots = r.json()["lines"][0]["lots"]
    assert [(l["source_document_number"], Decimal(l["quantity"]), l["recorded"], l["is_deviation"]) for l in lots] == [("GRN-C", Decimal("20"), True, True)]
    got = client.get(f"/api/v1/issues/{issue_id}").json()["lines"][0]
    assert got["method_applied"] == "FIFO" and got["lots"][0]["source_document_number"] == "GRN-C"


def test_shortfall_refuses_and_posts_nothing(client, db_session, on):
    it = _item(db_session)
    _lot(db_session, it, 30, date(2026, 10, 1))
    # 20 kg issued long ago without lots (legacy): item balance 10, lots still show 30
    db_session.add(StockLedgerEntry(
        entry_number="STK-LEG-1", posting_group_id="PG-LEG", material_item_id=it.id, uom_id=it.base_uom_id,
        transaction_date=date(2026, 10, 5), movement_type=MovementType.OUTWARD_ISSUE.value, quantity_delta=Decimal("-20"),
        source_document_type=SourceDocumentType.ISSUE.value, source_document_id=999, source_line_id=999,
        source_document_number="ISS-LEG", posted_by="t"))
    db_session.commit()
    before = db_session.query(StockLedgerEntry).count()
    r = _direct(client, db_session, [{"item": it, "quantity": "10"}])
    assert r.status_code == 201                      # 10 <= lots 30: allowed (lots are not yet backfilled, see Phase 4)
    r = _direct(client, db_session, [{"item": it, "quantity": "25"}])
    assert r.status_code == 409                      # balance check refuses first
    assert db_session.query(StockLedgerEntry).count() == before + 1


def test_lots_covering_less_than_the_balance_refuse(client, db_session, on):
    it = _item(db_session)
    _lot(db_session, it, 10, date(2026, 10, 1))
    # balance 30 from an entry that is not a lot (positive REVERSAL of a pre-lot issue)
    db_session.add(StockLedgerEntry(
        entry_number="STK-REV-1", posting_group_id="PG-REV", material_item_id=it.id, uom_id=it.base_uom_id,
        transaction_date=date(2026, 10, 6), movement_type=MovementType.REVERSAL.value, quantity_delta=Decimal("20"),
        source_document_type=SourceDocumentType.MANUAL_REVERSAL.value, source_document_id=1, source_line_id=1,
        source_document_number="X", posted_by="t"))
    db_session.commit()
    before = db_session.query(StockLedgerEntry).count()
    r = _direct(client, db_session, [{"item": it, "quantity": "25"}])
    assert r.status_code == 409 and "cover only 10" in r.json()["detail"]
    assert db_session.query(StockLedgerEntry).count() == before and _rows(db_session) == []


# ------------------------------------------------------------------ reversals

def test_reversing_an_issue_gives_the_lots_their_stock_back(client, db_session, on, management_headers):
    it = _item(db_session)
    _three(db_session, it)
    issue = _direct(client, db_session, [{"item": it, "quantity": "50"}]).json()
    assert _remaining(client, it)["GRN-A"] == 0
    r = client.post(f"/api/v1/issues/{issue['id']}/reverse", json={"reason": "Wrong department"}, headers=management_headers)
    assert r.status_code == 200, r.text
    assert _remaining(client, it) == {"GRN-A": Decimal("40"), "GRN-B": Decimal("25"), "GRN-C": Decimal("60")}
    rev = _rows(db_session, "REVERSAL")
    assert sorted(Decimal(x.quantity) for x in rev) == [Decimal("-40"), Decimal("-10")]
    assert len(_rows(db_session, "ISSUE")) == 2                       # history is kept, not edited
    assert _direct(client, db_session, [{"item": it, "quantity": "40"}]).json()["lines"][0]["lots"][0]["source_document_number"] == "GRN-A"


def test_a_lot_that_was_issued_cannot_be_reversed(client, db_session, on):
    it = _item(db_session)
    a, b, c = _three(db_session, it)
    _direct(client, db_session, [{"item": it, "quantity": "10"}])
    with pytest.raises(HTTPException) as e:
        reverse_stock_ledger_entry(db_session, a.id, "wrong receipt", "mgmt")
    assert e.value.status_code == 409 and "already been issued" in e.value.detail
    reverse_stock_ledger_entry(db_session, c.id, "wrong receipt", "mgmt")     # untouched lot can be reversed
    assert "GRN-C" not in _remaining(client, it) or _remaining(client, it)["GRN-C"] == 0


def test_reversing_a_lot_works_as_before_when_nothing_was_issued(db_session):
    it = _item(db_session)
    a = _lot(db_session, it, 40, date(2026, 10, 10))
    rev = reverse_stock_ledger_entry(db_session, a.id, "wrong receipt", "mgmt")
    assert rev.quantity_delta == Decimal("-40")


# ------------------------------------------------------------------ waste and audit decreases

def _scrap(db, item, qty):
    msp = db.query(Department).filter_by(code="MSP").first()
    n = next(_seq)
    w = WasteDispositionHeader(waste_number=f"WST-P2-{n}", disposition_date=date(2026, 12, 1), waste_type=WasteType.SLAG.value,
                               disposition_type=DispositionType.SCRAP_OUTWARD.value, source_department_id=msp.id,
                               status=WasteStatus.SUBMITTED.value, created_by="usr_stores_01")
    db.add(w)
    db.flush()
    db.add(WasteDispositionLineItem(waste_id=w.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id, quantity=Decimal(qty)))
    db.commit()
    return approve_waste_disposition(db, w.id, "usr_mgmt_01")


def test_scrap_outward_takes_lots_by_method_and_reversal_restores(client, db_session, on):
    it = _item(db_session)
    _three(db_session, it)
    _scrap(db_session, it, "45")
    rows = _rows(db_session)
    assert [(r.issue_line_id, Decimal(r.quantity), r.is_deviation) for r in rows] == [(None, Decimal("40"), False), (None, Decimal("5"), False)]
    assert _remaining(client, it)["GRN-B"] == Decimal("20")
    scrap_entry = db_session.query(StockLedgerEntry).filter_by(movement_type=MovementType.SCRAP_OUTWARD.value).one()
    reverse_stock_ledger_entry(db_session, scrap_entry.id, "posted twice", "mgmt")
    assert _remaining(client, it) == {"GRN-A": Decimal("40"), "GRN-B": Decimal("25"), "GRN-C": Decimal("60")}


def test_scrap_outward_never_blocks_when_lots_run_short(client, db_session, on):
    it = _item(db_session)
    _lot(db_session, it, 10, date(2026, 10, 1))
    db_session.add(StockLedgerEntry(
        entry_number="STK-REV-2", posting_group_id="PG-REV2", material_item_id=it.id, uom_id=it.base_uom_id,
        transaction_date=date(2026, 10, 6), movement_type=MovementType.REVERSAL.value, quantity_delta=Decimal("20"),
        source_document_type=SourceDocumentType.MANUAL_REVERSAL.value, source_document_id=1, source_line_id=1,
        source_document_number="X", posted_by="t"))
    db_session.commit()
    _scrap(db_session, it, "25")                                      # balance 30 allows it; lots hold only 10
    assert sum(Decimal(r.quantity) for r in _rows(db_session)) == Decimal("10")
    assert Decimal(str(get_material_stock_balance(db_session, it.id)[0])) == Decimal("5")


def test_scrap_with_switch_off_records_nothing(client, db_session):
    it = _item(db_session)
    _three(db_session, it)
    _scrap(db_session, it, "45")
    assert _rows(db_session) == []


# ------------------------------------------------------------------ live PostgreSQL concurrency (opt-in)

def test_postgres_live_two_slips_cannot_over_issue_one_lot(pg_session_factory, monkeypatch):
    """
    Lot A holds 100 kg and lot B 100 kg (item balance 200). Two SUBMITTED slips each choose 60 kg from lot A and are
    approved at the same instant in separate sessions. The balance check alone would allow both; the lot re-check under
    the item lock must let exactly one through (HTTP 409 for the other) and lot A must never go below zero.
    """
    import threading
    import uuid
    from app.services.issue_service import approve_material_issue
    from app.models.issue import IssueStatus
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)
    suffix = uuid.uuid4().hex[:6].upper()
    with pg_session_factory() as db:
        fdy = db.execute(select(Department).where(Department.code == "FDY")).scalar_one()
        msp = db.execute(select(Department).where(Department.code == "MSP")).scalar_one()
        kg = db.execute(select(UOM).where(UOM.code == "KG")).scalar_one()
        item = MaterialItem(item_code=f"FDY-PGL-{suffix}", name=f"PG lot item {suffix}", department_id=fdy.id,
                            category="RAW_MATERIALS", base_uom_id=kg.id)
        db.add(item)
        db.flush()
        lots = []
        for i, day in enumerate((date(2026, 10, 1), date(2026, 10, 2))):
            e = StockLedgerEntry(entry_number=f"STK-PGL-{suffix}-{i}", posting_group_id=f"PG-PGL-{suffix}-{i}",
                                 material_item_id=item.id, uom_id=kg.id, transaction_date=day,
                                 movement_type=MovementType.INWARD_RECEIPT.value, quantity_delta=Decimal("100"),
                                 source_document_type=SourceDocumentType.GRN.value, source_document_id=900000 + i,
                                 source_line_id=900000 + int(suffix, 16) % 1000000 * 10 + i,
                                 source_document_number=f"GRN-PGL-{suffix}-{i}", posted_by="t")
            db.add(e)
            lots.append(e)
        db.flush()
        issue_ids = []
        for idx in (1, 2):
            h = MaterialIssueHeader(issue_slip_number=f"ISS-PGL-{suffix}-{idx}", issue_date=date(2026, 12, 1),
                                    issuing_department_id=fdy.id, receiving_department_id=msp.id,
                                    status=IssueStatus.SUBMITTED.value, created_by="usr_stores_01")
            db.add(h)
            db.flush()
            import json
            db.add(MaterialIssueLineItem(
                issue_id=h.id, line_number=1, material_item_id=item.id, uom_id=kg.id, quantity=Decimal("60"),
                method_override_reason="test", lot_selection=json.dumps([{"lot_entry_id": lots[0].id, "quantity": "60"}])))
            issue_ids.append(h.id)
        db.commit()
        item_id, lot_a = item.id, lots[0].id

    barrier = threading.Barrier(2)
    outcomes = [None, None]

    def worker(idx, issue_id):
        with pg_session_factory() as wdb:
            barrier.wait(timeout=10)
            try:
                approve_material_issue(wdb, issue_id, actor_id=f"usr_mgmt_0{idx + 1}")
                outcomes[idx] = ("OK",)
            except HTTPException as exc:
                outcomes[idx] = ("REFUSED", exc.status_code)

    threads = [threading.Thread(target=worker, args=(i, issue_ids[i])) for i in (0, 1)]
    [t.start() for t in threads]
    [t.join(timeout=20) for t in threads]
    assert sorted(o[0] for o in outcomes) == ["OK", "REFUSED"], outcomes
    assert [o[1] for o in outcomes if o[0] == "REFUSED"] == [409]
    with pg_session_factory() as chk:
        taken = chk.execute(select(IssueLineAllocation).where(IssueLineAllocation.lot_entry_id == lot_a)).scalars().all()
        assert sum(Decimal(a.quantity) for a in taken) == Decimal("60")
        assert Decimal(str(get_material_stock_balance(chk, item_id)[0])) == Decimal("140")
