"""Conversion reservations together with GRN lot selection: the reserved lot is issued, once, and never a FIFO lot."""
from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.department import Department
from app.models.issue_allocation import IssueLineAllocation
from tests.test_conversion_reservations import RES, _body, _setup
from tests.test_conversion_stock import URL, _configured, _grn_lot, _h  # noqa: F401  (autouse fixture reused)


def test_reserved_lot_is_issued_once_even_when_an_older_lot_exists(anon_client: TestClient, client: TestClient, db_session,
                                                                    stores_headers, monkeypatch):
    monkeypatch.setattr(settings, "ISSUE_LOT_ALLOCATION_ENABLED", True)
    it, reserved_lot = _setup(db_session)                                         # GRN-390, 60 pieces, received 2 Nov
    older = _grn_lot(db_session, it, 30, date(2026, 10, 1), "GRN-OLD", weight=Decimal("20"))   # FIFO would take this one
    rid = anon_client.post(RES, json=_body(reserved_lot, 20), headers=_h()).json()[0]["id"]
    db_session.expire_all()
    dept = db_session.query(Department).filter_by(code="FDY").first()
    r = client.post(f"/api/v1/conversion-reservations/{rid}/issue", json={"receiving_department_id": dept.id}, headers=stores_headers)
    assert r.status_code == 200, r.text
    rows = db_session.query(IssueLineAllocation).filter(IssueLineAllocation.kind == "ISSUE").all()
    assert [(a.lot_entry_id, a.quantity) for a in rows] == [(reserved_lot.id, Decimal("20.0000"))]   # exactly one, the reserved lot
    assert rows[0].consumer_entry_id and rows[0].is_deviation is True                                  # differs from the FIFO proposal
    lots = {l["lot_entry_id"]: l for l in client.get(f"/api/v1/items/{it.id}/lots", headers=stores_headers).json()["lots"]}
    assert Decimal(lots[older.id]["quantity_remaining"]) == Decimal("30")
    assert Decimal(lots[reserved_lot.id]["quantity_remaining"]) == Decimal("40")


def test_with_lot_selection_off_the_reservation_still_records_its_lot(anon_client: TestClient, client: TestClient, db_session, stores_headers):
    it, lot = _setup(db_session)
    rid = anon_client.post(RES, json=_body(lot, 20), headers=_h()).json()[0]["id"]
    db_session.expire_all()
    dept = db_session.query(Department).filter_by(code="FDY").first()
    assert client.post(f"/api/v1/conversion-reservations/{rid}/issue", json={"receiving_department_id": dept.id}, headers=stores_headers).status_code == 200
    rows = db_session.query(IssueLineAllocation).all()
    assert len(rows) == 1 and rows[0].lot_entry_id == lot.id and rows[0].consumer_entry_id and rows[0].is_deviation is False
