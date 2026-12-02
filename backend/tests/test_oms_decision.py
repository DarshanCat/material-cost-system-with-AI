"""OMS Planner decision for a rejected lot: CONVERSION is recorded; MELTING adds the lot's weight to the stock ledger and Stores can
issue it to a department with the normal Material Issue slip."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import service_auth
from app.core.config import settings
from app.maintenance.ensure_melting_item import ensure_melting_item
from app.models.department import Department
from app.models.ledger import StockLedgerEntry
from app.models.oms_notice import OmsMeltingStock, OmsRejectionDecision
from app.models.uom import UOM
from app.services import oms_status_sync as sync
from app.services.oms_decision_service import SOURCE_DOCUMENT_TYPE
from app.services.ledger_service import get_material_stock_balance

CALLER = "vspl-oms-runner@vspl-oms-510015.iam.gserviceaccount.com"
URL = "/api/v1/oms-notices"
H = {"Authorization": "Bearer good"}


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", True)
    monkeypatch.setattr(settings, "OMS_NOTICE_CALLER_EMAIL", CALLER)
    monkeypatch.setattr(settings, "OMS_NOTICE_AUDIENCE", "https://mms.example.test")
    monkeypatch.setattr(settings, "OMS_API_URL", "")           # no send-back to OMS in these tests
    service_auth.set_verifier(lambda t, a: {"iss": "https://accounts.google.com", "email": CALLER, "email_verified": True} if t == "good" else (_ for _ in ()).throw(ValueError("bad")))
    sync.set_spawner(lambda fn: None)
    yield
    service_auth.set_verifier(None)
    sync.set_spawner(None)


@pytest.fixture()
def melting_item(db_session, monkeypatch):
    item = ensure_melting_item(db_session)
    db_session.commit()
    monkeypatch.setattr(settings, "OMS_MELTING_ITEM_CODE", item.item_code)
    return item


def _lot(client, stores_headers, n=1, pieces=10, weight="125.5", book_grn=True):
    body = {"mrb_id": f"00000000-0000-0000-0000-{n:012d}", "mrb_number": f"MRB-{n:05d}", "work_order_number": f"WO-{n}", "part_number": "P-1",
            "heat_number": "H-1", "pieces": pieces, "reason": "Porosity"}
    notice = client.post(URL, json=body, headers=H).json()
    if book_grn:
        r = client.post(f"{URL}/{notice['id']}/grn", json={"pieces_received": pieces, "weight_kg": weight}, headers=stores_headers)
        assert r.status_code == 201, r.text
    return body["mrb_id"], notice["id"]


def _decide(client, mrb_id, decision, **kw):
    body = {"mrb_id": mrb_id, "decision": decision, "decided_by": "Planner One", "decided_at": "2026-12-03T10:00:00Z"}
    body.update(kw)
    return client.post(f"{URL}/decision", json=body, headers=H)


def _ledger_rows(db, item):
    return db.query(StockLedgerEntry).filter(StockLedgerEntry.material_item_id == item.id).all()


# -------------------------------------------------------------------------------------------- sign-in and preconditions
def test_only_oms_can_send_a_decision(anon_client: TestClient, stores_headers):
    mrb, _ = _lot(anon_client, stores_headers)
    assert anon_client.post(f"{URL}/decision", json={"mrb_id": mrb, "decision": "MELTING", "decided_by": "x"}).status_code == 401
    assert anon_client.post(f"{URL}/decision", json={"mrb_id": mrb, "decision": "MELTING", "decided_by": "x"}, headers=stores_headers).status_code == 401


def test_unknown_lot_is_404_and_lot_without_grn_is_409(anon_client: TestClient, stores_headers, melting_item):
    assert _decide(anon_client, "00000000-0000-0000-0000-999999999999", "MELTING").status_code == 404
    mrb, _ = _lot(anon_client, stores_headers, book_grn=False)
    r = _decide(anon_client, mrb, "MELTING")
    assert r.status_code == 409 and "GRN" in r.json()["detail"]


@pytest.mark.parametrize("bad", [{"decision": "SCRAP"}, {"decision": ""}, {"decided_by": ""}])
def test_invalid_decision_is_422(anon_client: TestClient, stores_headers, melting_item, bad):
    mrb, _ = _lot(anon_client, stores_headers)
    kw = dict(bad)
    decision = kw.pop("decision", "MELTING")
    assert _decide(anon_client, mrb, decision, **kw).status_code == 422


# -------------------------------------------------------------------------------------------- conversion
def test_conversion_is_recorded_and_moves_no_stock(anon_client: TestClient, db_session, stores_headers, melting_item):
    mrb, _ = _lot(anon_client, stores_headers)
    r = _decide(anon_client, mrb, "CONVERSION", conversion_wo_number="C-0021", destination_part_number="P-2")
    assert r.status_code == 201 and r.json()["in_melting_stock"] is False
    d = db_session.query(OmsRejectionDecision).one()
    assert d.decision == "CONVERSION" and d.conversion_wo_number == "C-0021" and d.destination_part_number == "P-2"
    assert _ledger_rows(db_session, melting_item) == [] and db_session.query(OmsMeltingStock).count() == 0
    row = anon_client.get(URL, headers=stores_headers).json()[0]
    assert row["decision"]["decision"] == "CONVERSION" and row["melting_stock"] is None


def test_conversion_does_not_need_the_melting_item(anon_client: TestClient, stores_headers):
    mrb, _ = _lot(anon_client, stores_headers)          # no melting item configured at all
    assert _decide(anon_client, mrb, "CONVERSION").status_code == 201


# -------------------------------------------------------------------------------------------- melting
def test_melting_adds_the_weight_to_stock_once_with_full_traceability(anon_client: TestClient, db_session, stores_headers, melting_item):
    mrb, _ = _lot(anon_client, stores_headers, pieces=10, weight="125.5")
    r = _decide(anon_client, mrb, "MELTING")
    assert r.status_code == 201 and r.json() == {"mrb_id": mrb, "decision": "MELTING", "stored": True, "in_melting_stock": True}
    rows = _ledger_rows(db_session, melting_item)
    assert len(rows) == 1
    e = rows[0]
    assert e.quantity_delta == Decimal("125.5000") and e.movement_type == "INTERNAL_INWARD" and e.source_document_type == SOURCE_DOCUMENT_TYPE
    assert e.source_document_number.startswith("RGRN-") and e.reference_number == "H-1" and "WO-1" in e.reason and "Planner One" in e.reason
    assert e.uom.code == "KG"
    bal, init, _, count = get_material_stock_balance(db_session, melting_item.id)
    assert (bal, init, count) == (Decimal("125.5000"), True, 1)
    link = db_session.query(OmsMeltingStock).one()
    assert link.ledger_entry_id == e.id and link.weight_kg == Decimal("125.5000") and link.pieces == 10
    out = anon_client.get(URL, headers=stores_headers).json()[0]
    assert out["decision"]["decision"] == "MELTING"
    assert out["melting_stock"]["weight_kg"] == "125.5000" and out["melting_stock"]["item_code"] == melting_item.item_code
    assert out["melting_stock"]["ledger_entry_number"] == e.entry_number


def test_resending_the_same_decision_never_posts_twice(anon_client: TestClient, db_session, stores_headers, melting_item):
    mrb, _ = _lot(anon_client, stores_headers)
    assert _decide(anon_client, mrb, "MELTING").status_code == 201
    again = _decide(anon_client, mrb, "MELTING")
    assert again.status_code == 200 and again.json()["stored"] is False
    assert len(_ledger_rows(db_session, melting_item)) == 1 and db_session.query(OmsRejectionDecision).count() == 1


def test_a_decision_cannot_be_changed(anon_client: TestClient, db_session, stores_headers, melting_item):
    mrb, _ = _lot(anon_client, stores_headers)
    assert _decide(anon_client, mrb, "MELTING").status_code == 201
    r = _decide(anon_client, mrb, "CONVERSION")
    assert r.status_code == 409 and "cannot be changed" in r.json()["detail"]
    mrb2, _ = _lot(anon_client, stores_headers, n=2)
    assert _decide(anon_client, mrb2, "CONVERSION").status_code == 201
    assert _decide(anon_client, mrb2, "MELTING").status_code == 409
    assert len(_ledger_rows(db_session, melting_item)) == 1                # only the first lot is in stock


def test_two_lots_add_up_in_stock(anon_client: TestClient, db_session, stores_headers, melting_item):
    for n, w in ((1, "100.25"), (2, "40")):
        mrb, _ = _lot(anon_client, stores_headers, n=n, weight=w)
        assert _decide(anon_client, mrb, "MELTING").status_code == 201
    assert get_material_stock_balance(db_session, melting_item.id)[0] == Decimal("140.2500")


# -------------------------------------------------------------------------------------------- all or nothing
def test_not_configured_saves_nothing_and_can_be_retried(anon_client: TestClient, db_session, stores_headers, monkeypatch):
    mrb, _ = _lot(anon_client, stores_headers)
    r = _decide(anon_client, mrb, "MELTING")
    assert r.status_code == 503 and "not configured" in r.json()["detail"]
    assert db_session.query(OmsRejectionDecision).count() == 0 and db_session.query(StockLedgerEntry).count() == 0
    item = ensure_melting_item(db_session)
    db_session.commit()
    monkeypatch.setattr(settings, "OMS_MELTING_ITEM_CODE", item.item_code)
    assert _decide(anon_client, mrb, "MELTING").status_code == 201          # OMS retry succeeds once configured


def test_missing_inactive_or_wrong_unit_item_saves_nothing(anon_client: TestClient, db_session, stores_headers, monkeypatch, melting_item):
    mrb, _ = _lot(anon_client, stores_headers)
    monkeypatch.setattr(settings, "OMS_MELTING_ITEM_CODE", "FDY-RM-999")
    assert _decide(anon_client, mrb, "MELTING").status_code == 409
    monkeypatch.setattr(settings, "OMS_MELTING_ITEM_CODE", melting_item.item_code)
    melting_item.is_active = False
    db_session.commit()
    assert _decide(anon_client, mrb, "MELTING").status_code == 409
    melting_item.is_active = True
    melting_item.base_uom_id = db_session.query(UOM).filter_by(code="NOS").first().id
    db_session.commit()
    r = _decide(anon_client, mrb, "MELTING")
    assert r.status_code == 409 and "KG" in r.json()["detail"]
    assert db_session.query(OmsRejectionDecision).count() == 0 and db_session.query(StockLedgerEntry).count() == 0


# -------------------------------------------------------------------------------------------- Stores issues it for melting
def test_stores_issues_the_stored_rejection_material_to_a_department(anon_client: TestClient, db_session, stores_headers, management_headers, melting_item):
    mrb, _ = _lot(anon_client, stores_headers, weight="125.5")
    assert _decide(anon_client, mrb, "MELTING").status_code == 201
    fdy = db_session.query(Department).filter_by(code="FDY").first()
    gns = db_session.query(Department).filter_by(code="GNS").first()
    kg = db_session.query(UOM).filter_by(code="KG").first()

    def slip(qty):
        return anon_client.post("/api/v1/issues/", headers=stores_headers, json={
            "issue_date": str(date.today()), "issuing_department_id": gns.id, "receiving_department_id": fdy.id,
            "notes": "Rejected castings to melting furnace",
            "lines": [{"line_number": 1, "material_item_id": melting_item.id, "uom_id": kg.id, "quantity": qty}]})

    # more than is in stock is refused when the slip is approved
    big = slip("200")
    assert big.status_code == 201, big.text
    sid = big.json()["id"]
    assert anon_client.post(f"/api/v1/issues/{sid}/submit", json={}, headers=stores_headers).status_code == 200
    assert anon_client.post(f"/api/v1/issues/{sid}/approve", json={}, headers=management_headers).status_code == 409

    ok = slip("100")
    assert ok.status_code == 201, ok.text
    oid = ok.json()["id"]
    assert anon_client.post(f"/api/v1/issues/{oid}/submit", json={}, headers=stores_headers).status_code == 200
    ap = anon_client.post(f"/api/v1/issues/{oid}/approve", json={}, headers=management_headers)
    assert ap.status_code == 200 and ap.json()["status"] == "APPROVED"
    assert get_material_stock_balance(db_session, melting_item.id)[0] == Decimal("25.5000")
    kinds = sorted((e.movement_type, e.quantity_delta) for e in _ledger_rows(db_session, melting_item))
    assert kinds == [("INTERNAL_INWARD", Decimal("125.5000")), ("OUTWARD_ISSUE", Decimal("-100.0000"))]
