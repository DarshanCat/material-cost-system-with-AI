"""From a furnace heat number to the GRN lots (supplier, invoice, rate) behind the material issued to it."""
from datetime import date, datetime, timezone
from decimal import Decimal
from itertools import count

import pytest

from app.core.config import settings
from app.models.department import Department
from app.models.grn import GRNHeader, GRNLineItem
from app.models.issue import MaterialIssueHeader, MaterialIssueLineItem
from app.models.item import MaterialItem
from app.models.ledger import MovementType, SourceDocumentType, StockLedgerEntry
from app.models.uom import UOM
from app.models.vendor import Vendor

_seq = count(1)


@pytest.fixture(autouse=True)
def _stores_login(client, stores_headers):
    client.headers.update(stores_headers)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)


def _item(db):
    dept = db.query(Department).filter_by(code="FDY").first()
    uom = db.query(UOM).filter_by(code="KG").first()
    it = MaterialItem(item_code="FDY-RM-801", name="Pig Iron", department_id=dept.id, category="RAW_MATERIALS", base_uom_id=uom.id)
    db.add(it)
    db.commit()
    return it


def _grn_lot(db, item, qty, day, number, rate, vendor, invoice):
    n = next(_seq)
    g = GRNHeader(grn_number=number, receipt_date=day, status="APPROVED", created_by="t", vendor_id=vendor.id,
                  vendor_invoice_no=invoice, quality_inspection_status="PASSED")
    db.add(g)
    db.flush()
    ln = GRNLineItem(grn_id=g.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id, quantity=Decimal(qty), rate_ex_gst=rate)
    db.add(ln)
    db.flush()
    db.add(StockLedgerEntry(
        entry_number=f"STK-HT-{n:05d}", posting_group_id=f"PG-HT-{n}", material_item_id=item.id, uom_id=item.base_uom_id,
        transaction_date=day, posted_at=datetime(day.year, day.month, day.day, 9, tzinfo=timezone.utc),
        movement_type=MovementType.INWARD_RECEIPT.value, quantity_delta=Decimal(qty), source_document_type="GRN",
        source_document_id=g.id, source_line_id=ln.id, source_document_number=number, posted_by="t"))
    db.commit()


def _vendor(db, name):
    v = Vendor(name=name, normalized_name=name.lower())
    db.add(v)
    db.commit()
    return v


def _issue(client, db, item, qty, heat):
    fdy = db.query(Department).filter_by(code="FDY").first()
    msp = db.query(Department).filter_by(code="MSP").first()
    return client.post("/api/v1/issues/?direct_issue=true", json={
        "issue_date": "2026-12-01", "issuing_department_id": fdy.id, "receiving_department_id": msp.id,
        "heat_reference_number": heat,
        "lines": [{"line_number": 1, "material_item_id": item.id, "uom_id": item.base_uom_id, "quantity": qty}]})


def _setup(db):
    it = _item(db)
    _grn_lot(db, it, "40", date(2026, 10, 10), "GRN-A", Decimal("62.00"), _vendor(db, "Alpha Metals"), "INV-1")
    _grn_lot(db, it, "25", date(2026, 11, 2), "GRN-B", Decimal("64.50"), _vendor(db, "Beta Alloys"), "INV-2")
    return it


def test_heat_shows_the_grns_supplier_invoice_and_value(client, db_session, on):
    it = _setup(db_session)
    assert _issue(client, db_session, it, "50", "H-5001").status_code == 201
    body = client.get("/api/v1/issues/heat-trace", params={"heat": "H-5001"}).json()
    assert body["heat_number"] == "H-5001"
    assert [(r["lot_number"], Decimal(r["quantity"]), r["supplier"], r["vendor_invoice_no"], Decimal(r["rate_ex_gst"]), Decimal(r["lot_value"]), r["qa_result"])
            for r in body["rows"]] == [
        ("GRN-A", Decimal("40"), "Alpha Metals", "INV-1", Decimal("62.00"), Decimal("2480.00"), "PASSED"),
        ("GRN-B", Decimal("10"), "Beta Alloys", "INV-2", Decimal("64.50"), Decimal("645.00"), "PASSED")]
    assert Decimal(body["traced_value"]) == Decimal("3125.00") and body["rows_without_rate"] == 0 and body["untraced"] == []


def test_heat_number_is_normalised(client, db_session, on):
    it = _setup(db_session)
    _issue(client, db_session, it, "5", "H-5002")
    for form in ("5002", "h-5002", " H-5002 "):
        assert len(client.get("/api/v1/issues/heat-trace", params={"heat": form}).json()["rows"]) == 1


def test_two_issues_to_one_heat_both_appear_and_other_heats_do_not(client, db_session, on):
    it = _setup(db_session)
    _issue(client, db_session, it, "20", "H-5003")
    _issue(client, db_session, it, "30", "H-5003")
    _issue(client, db_session, it, "5", "H-5004")
    rows = client.get("/api/v1/issues/heat-trace", params={"heat": "H-5003"}).json()["rows"]
    assert sum(Decimal(r["quantity"]) for r in rows) == Decimal("50") and len({r["issue_slip_number"] for r in rows}) == 2
    assert all(r["issue_slip_number"] for r in client.get("/api/v1/issues/heat-trace", params={"heat": "H-5004"}).json()["rows"])


def test_a_reversed_issue_leaves_the_trace(client, db_session, on, management_headers):
    it = _setup(db_session)
    r = _issue(client, db_session, it, "20", "H-5005")
    client.post(f"/api/v1/issues/{r.json()['id']}/reverse", json={"reason": "wrong heat"}, headers=management_headers)
    assert client.get("/api/v1/issues/heat-trace", params={"heat": "H-5005"}).json()["rows"] == []


def test_issue_without_a_lot_is_listed_as_untraced(client, db_session):
    it = _setup(db_session)                                   # switch OFF: nothing records lots
    assert _issue(client, db_session, it, "12", "H-5006").status_code == 201
    body = client.get("/api/v1/issues/heat-trace", params={"heat": "H-5006"}).json()
    assert body["rows"] == [] and [(u["item_code"], Decimal(u["quantity"])) for u in body["untraced"]] == [("FDY-RM-801", Decimal("12"))]


def test_lot_without_rate_is_shown_as_no_rate(client, db_session, on):
    it = _item(db_session)
    _grn_lot(db_session, it, "30", date(2026, 10, 1), "GRN-N", None, _vendor(db_session, "Gamma"), "INV-9")
    _issue(client, db_session, it, "10", "H-5007")
    body = client.get("/api/v1/issues/heat-trace", params={"heat": "H-5007"}).json()
    assert body["rows"][0]["rate_ex_gst"] is None and body["rows"][0]["lot_value"] is None and body["rows_without_rate"] == 1


def test_unknown_heat_is_empty_and_permissions(client, anon_client, db_session, foundry_headers):
    assert client.get("/api/v1/issues/heat-trace", params={"heat": "H-0000"}).json()["rows"] == []
    assert anon_client.get("/api/v1/issues/heat-trace", params={"heat": "H-1"}, headers={}).status_code == 401
    assert client.get("/api/v1/issues/heat-trace", params={"heat": "H-1"}, headers=foundry_headers).status_code == 200
