"""Conversion material, step 1: item flag, GRN weight, OMS part link, read-only stock list for OMS."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import service_auth
from app.core.config import settings
from app.models.grn import GRNHeader, GRNLineItem
from app.models.ledger import MovementType, SourceDocumentType
from app.models.oms_part_link import OmsPartLink
from tests.test_issue_lots import _entry, _item

CALLER = "oms@example-project.iam.gserviceaccount.com"
AUD = "https://mms.example"
URL = "/api/v1/integration/oms/conversion-stock"


@pytest.fixture(autouse=True)
def _configured(monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", True)
    monkeypatch.setattr(settings, "OMS_NOTICE_CALLER_EMAIL", CALLER)
    monkeypatch.setattr(settings, "OMS_NOTICE_AUDIENCE", AUD)

    def fake(token, audience):
        if token == "good":
            return {"iss": "https://accounts.google.com", "email": CALLER, "email_verified": True, "aud": AUD}
        raise ValueError("bad")

    service_auth.set_verifier(fake)
    yield
    service_auth.set_verifier(None)


def _h(tok="good"):
    return {"Authorization": f"Bearer {tok}"}


def _grn_lot(db, item, qty, day, grn_no, weight=None, rate="100.00"):
    hdr = GRNHeader(grn_number=grn_no, receipt_date=day, source_type="EXTERNAL_VENDOR", status="APPROVED", created_by="t")
    db.add(hdr)
    db.flush()
    line = GRNLineItem(grn_id=hdr.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id,
                       quantity=Decimal(qty), rate_ex_gst=Decimal(rate), weight_kg=weight)
    db.add(line)
    db.commit()
    return _entry(db, item, qty, day, doc_no=grn_no, line_id=line.id)


def test_requires_service_token(anon_client: TestClient, stores_headers):
    assert anon_client.get(URL).status_code == 401
    assert anon_client.get(URL, headers=stores_headers).status_code == 401


def test_not_configured_is_503(anon_client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", False)
    assert anon_client.get(URL, headers=_h()).status_code == 503


def test_only_flagged_items_with_pieces_and_weight(anon_client: TestClient, db_session):
    plain = _item(db_session, "FDY-RM-601")
    conv = _item(db_session, "FDY-RM-602")
    conv.is_conversion_material = True
    db_session.add(OmsPartLink(material_item_id=conv.id, oms_part_number="LAK-PROFILE", created_by="t"))
    db_session.commit()
    _grn_lot(db_session, plain, 10, date(2026, 11, 1), "GRN-A-1")
    _grn_lot(db_session, conv, 60, date(2026, 11, 2), "GRN-390", weight=Decimal("39.500"))
    _grn_lot(db_session, conv, 60, date(2026, 11, 5), "GRN-391")
    r = anon_client.get(URL, headers=_h())
    assert r.status_code == 200
    items = r.json()["items"]
    assert [i["item_code"] for i in items] == ["FDY-RM-602"]
    i = items[0]
    assert i["oms_part_number"] == "LAK-PROFILE"
    assert Decimal(i["pieces_available"]) == Decimal("120")
    assert [l["grn_number"] for l in i["lots"]] == ["GRN-390", "GRN-391"]
    assert Decimal(i["lots"][0]["weight_kg_on_grn"]) == Decimal("39.5")
    assert i["lots"][1]["weight_kg_on_grn"] is None


def test_read_only_no_stock_change(anon_client: TestClient, db_session):
    from app.models.ledger import StockLedgerEntry
    conv = _item(db_session, "FDY-RM-603")
    conv.is_conversion_material = True
    db_session.commit()
    _grn_lot(db_session, conv, 5, date(2026, 11, 1), "GRN-B-1")
    before = db_session.query(StockLedgerEntry).count()
    assert anon_client.get(URL, headers=_h()).status_code == 200
    assert db_session.query(StockLedgerEntry).count() == before


def test_item_update_sets_flag_and_part_link(client: TestClient, db_session, management_headers, stores_headers):
    it = _item(db_session, "FDY-RM-604")
    url = f"/api/v1/items/{it.id}"
    body = {"is_conversion_material": True, "oms_part_number": "AKASH-BLK", "change_reason": "Bought-in conversion block"}
    assert client.put(url, json=body, headers=stores_headers).status_code == 403
    assert client.put(url, json={"is_conversion_material": True}, headers=management_headers).status_code == 400
    r = client.put(url, json=body, headers=management_headers)
    assert r.status_code == 200 and r.json()["is_conversion_material"] is True and r.json()["oms_part_number"] == "AKASH-BLK"
    assert db_session.query(OmsPartLink).filter_by(material_item_id=it.id).one().oms_part_number == "AKASH-BLK"
    other = _item(db_session, "FDY-RM-605")
    dup = client.put(f"/api/v1/items/{other.id}", json={"oms_part_number": "AKASH-BLK", "change_reason": "Link part number"}, headers=management_headers)
    assert dup.status_code == 409


def test_grn_line_accepts_weight(client: TestClient, db_session, stores_headers):
    it = _item(db_session, "FDY-RM-606")
    body = {"receipt_date": "2026-12-01", "source_type": "INTERNAL_VSPL",
            "lines": [{"line_number": 1, "material_item_id": it.id, "uom_id": it.base_uom_id, "quantity": "4", "weight_kg": "39.500"}]}
    r = client.post("/api/v1/grn/", json=body, headers=stores_headers)
    assert r.status_code in (200, 201), r.text
    assert Decimal(str(r.json()["lines"][0]["weight_kg"])) == Decimal("39.5")
