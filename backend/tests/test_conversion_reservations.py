"""Conversion material, steps 2-3: OMS reserves pieces for a WO + OAR, Stores issues exactly those pieces."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.models.department import Department
from app.models.ledger import StockLedgerEntry
from app.models.oms_part_link import OmsPartLink
from app.models.uom import UOM
from tests.test_conversion_stock import URL, _configured, _grn_lot, _h  # noqa: F401  (autouse fixture reused)
from tests.test_issue_lots import _item

RES = "/api/v1/integration/oms/reservations"


def _setup(db, qty=60):
    it = _item(db, "FDY-RM-700")
    it.is_conversion_material = True
    it.base_uom_id = db.query(UOM).filter_by(code="NOS").first().id   # counted in pieces, no decimals
    db.add(OmsPartLink(material_item_id=it.id, oms_part_number="LAK-PROFILE", created_by="t"))
    db.commit()
    lot = _grn_lot(db, it, qty, date(2026, 11, 2), "GRN-390", weight=Decimal("39.5"))
    return it, lot


def _body(lot, pieces=20, wo="wo-1", oar="OAR-7"):
    return {"oms_wo_id": wo, "oms_wo_number": "WO-1001", "oar_reference": oar,
            "lines": [{"oms_part_number": "LAK-PROFILE", "lot_entry_id": lot.id, "pieces": pieces}]}


def test_reserve_reduces_available_and_is_idempotent(anon_client: TestClient, db_session):
    it, lot = _setup(db_session)
    r = anon_client.post(RES, json=_body(lot), headers=_h())
    assert r.status_code == 201, r.text
    assert r.json()[0]["status"] == "RESERVED" and r.json()[0]["oar_reference"] == "OAR-7"
    again = anon_client.post(RES, json=_body(lot), headers=_h())
    assert again.status_code == 200 and again.json()[0]["id"] == r.json()[0]["id"]
    stock = anon_client.get(URL, headers=_h()).json()["items"][0]
    assert Decimal(stock["pieces_available"]) == Decimal("40")
    assert Decimal(stock["lots"][0]["pieces_reserved"]) == Decimal("20")
    assert Decimal(stock["lots"][0]["pieces_remaining"]) == Decimal("60")


def test_cannot_reserve_more_than_available_or_change_pieces(anon_client: TestClient, db_session):
    _it, lot = _setup(db_session)
    assert anon_client.post(RES, json=_body(lot, 50), headers=_h()).status_code == 201
    assert anon_client.post(RES, json=_body(lot, 20, wo="wo-2"), headers=_h()).status_code == 409
    assert anon_client.post(RES, json=_body(lot, 30, wo="wo-1"), headers=_h()).status_code == 409


def test_unknown_part_and_foreign_lot(anon_client: TestClient, db_session):
    _it, lot = _setup(db_session)
    body = _body(lot)
    body["lines"][0]["oms_part_number"] = "NOPE"
    assert anon_client.post(RES, json=body, headers=_h()).status_code == 404
    other = _item(db_session, "FDY-RM-701")
    foreign = _grn_lot(db_session, other, 5, date(2026, 11, 3), "GRN-F-1")
    assert anon_client.post(RES, json=_body(foreign), headers=_h()).status_code == 404


def test_reservation_needs_service_token(anon_client: TestClient, db_session, stores_headers):
    _it, lot = _setup(db_session)
    assert anon_client.post(RES, json=_body(lot)).status_code == 401
    assert anon_client.post(RES, json=_body(lot), headers=stores_headers).status_code == 401


def test_cancel_releases_pieces(anon_client: TestClient, db_session):
    _it, lot = _setup(db_session)
    rid = anon_client.post(RES, json=_body(lot), headers=_h()).json()[0]["id"]
    assert anon_client.post(f"{RES}/{rid}/cancel", json={"reason": "WO dropped"}, headers=_h()).json()["status"] == "CANCELLED"
    assert Decimal(anon_client.get(URL, headers=_h()).json()["items"][0]["pieces_available"]) == Decimal("60")


def test_stores_issues_exactly_the_reserved_pieces(anon_client: TestClient, client: TestClient, db_session, stores_headers):
    it, lot = _setup(db_session)
    rid = anon_client.post(RES, json=_body(lot, 20), headers=_h()).json()[0]["id"]
    db_session.expire_all()   # re-read from the database, as the real app does (pieces come back as 20.0000)
    listed = client.get("/api/v1/conversion-reservations", params={"status": "RESERVED"}, headers=stores_headers)
    assert listed.status_code == 200 and listed.json()[0]["grn_number"] == "GRN-390"
    dept = db_session.query(Department).filter_by(code="FDY").first()
    r = client.post(f"/api/v1/conversion-reservations/{rid}/issue", json={"receiving_department_id": dept.id}, headers=stores_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ISSUED" and body["issue_slip_number"]
    outward = db_session.query(StockLedgerEntry).filter(StockLedgerEntry.material_item_id == it.id,
                                                         StockLedgerEntry.quantity_delta < 0).all()
    assert [e.quantity_delta for e in outward] == [Decimal("-20")]
    # the GRN lot's remaining pieces go down by what was issued, and OMS sees it
    lot_row = anon_client.get(URL, headers=_h()).json()["items"][0]["lots"][0]
    assert Decimal(lot_row["pieces_remaining"]) == Decimal("40") and Decimal(lot_row["pieces_available"]) == Decimal("40")
    # second call is safe and posts nothing more
    assert client.post(f"/api/v1/conversion-reservations/{rid}/issue", json={"receiving_department_id": dept.id}, headers=stores_headers).status_code == 200
    assert db_session.query(StockLedgerEntry).filter(StockLedgerEntry.material_item_id == it.id, StockLedgerEntry.quantity_delta < 0).count() == 1
    # issued reservation cannot be cancelled by OMS
    assert anon_client.post(f"{RES}/{rid}/cancel", json={"reason": "too late"}, headers=_h()).status_code == 409


def test_issue_works_when_pieces_read_back_as_20_0000(anon_client: TestClient, db_session):
    """PostgreSQL returns NUMERIC(15,4) as 20.0000; the NOS unit rule must still accept whole pieces."""
    from app.models.oms_conversion_reservation import OmsConversionReservation
    from app.services.conversion_reservation_service import issue_reservation
    _it, lot = _setup(db_session)
    rid = anon_client.post(RES, json=_body(lot, 20), headers=_h()).json()[0]["id"]
    row = db_session.get(OmsConversionReservation, rid)
    row.pieces = Decimal("20.0000")
    dept = db_session.query(Department).filter_by(code="FDY").first()
    assert issue_reservation(db_session, rid, dept.id, None, "t").status == "ISSUED"
