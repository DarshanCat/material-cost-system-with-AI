"""Per-kg purchase price on inward ledger entries and the purchase price history (graph) endpoint."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.grn import GRNHeader, GRNLineItem, GRNSourceType, GRNStatus
from app.models.item import MaterialItem
from app.models.uom import UOM
from app.services.ledger_service import post_grn_to_ledger
from tests.auth_helpers import bearer

H = bearer("Management")


def _item(db: Session, code: str, uom_code: str) -> MaterialItem:
    dept = db.query(Department).filter_by(code="FDY").first()
    uom = db.query(UOM).filter_by(code=uom_code).first()
    item = MaterialItem(item_code=code, name=f"Item {code}", department_id=dept.id,
                        category="RAW_MATERIALS", base_uom_id=uom.id)
    db.add(item)
    db.commit()
    return item


def _receive(db: Session, item: MaterialItem, num: str, day: date, qty: str, rate, weight=None,
             po: str | None = None, status: str = GRNStatus.APPROVED.value):
    grn = GRNHeader(grn_number=num, receipt_date=day, source_type=GRNSourceType.EXTERNAL_VENDOR.value,
                    status=status, created_by="usr_stores_01", reference_document=po)
    db.add(grn)
    db.flush()
    db.add(GRNLineItem(grn_id=grn.id, line_number=1, material_item_id=item.id, uom_id=item.base_uom_id,
                       quantity=Decimal(qty), rate_ex_gst=None if rate is None else Decimal(rate),
                       weight_kg=None if weight is None else Decimal(weight)))
    db.commit()
    post_grn_to_ledger(db, grn, "usr_stores_01")
    db.commit()
    return grn


def test_price_history_lists_every_order_with_per_kg_rate(client: TestClient, db_session: Session):
    item = _item(db_session, "FDY-RM-901", "KG")
    _receive(db_session, item, "GRN-20261001-9001", date(2026, 10, 1), "1000", "40.00", po="PO-1")
    _receive(db_session, item, "GRN-20261015-9002", date(2026, 10, 15), "500", "44.50", po="PO-2")
    _receive(db_session, item, "GRN-20261101-9003", date(2026, 11, 1), "800", "42.00")

    body = client.get(f"/api/v1/ledger/price-history/{item.id}", headers=H).json()
    assert [p["grn_number"] for p in body["points"]] == [
        "GRN-20261001-9001", "GRN-20261015-9002", "GRN-20261101-9003"]
    assert [Decimal(str(p["rate_per_kg"])) for p in body["points"]] == [
        Decimal("40"), Decimal("44.5"), Decimal("42")]
    assert body["points"][0]["po_reference"] == "PO-1"
    assert Decimal(str(body["min_rate_per_kg"])) == Decimal("40")
    assert Decimal(str(body["max_rate_per_kg"])) == Decimal("44.5")
    assert Decimal(str(body["latest_rate_per_kg"])) == Decimal("42")


def test_ledger_inward_entry_carries_per_kg_price_and_other_movements_do_not(client: TestClient, db_session: Session):
    item = _item(db_session, "FDY-RM-902", "KG")
    _receive(db_session, item, "GRN-20261001-9011", date(2026, 10, 1), "100", "55.25")
    items = client.get(f"/api/v1/ledger/entries?material_item_id={item.id}", headers=H).json()["items"]
    inward = [e for e in items if e["movement_type"] == "INWARD_RECEIPT"]
    assert len(inward) == 1
    assert Decimal(str(inward[0]["rate_per_kg"])) == Decimal("55.25")
    assert Decimal(str(inward[0]["rate_per_uom"])) == Decimal("55.25")


def test_non_kg_item_derives_per_kg_only_from_weight(client: TestClient, db_session: Session):
    item = _item(db_session, "FDY-RM-903", "NOS")
    _receive(db_session, item, "GRN-20261001-9021", date(2026, 10, 1), "10", "300.00", weight="100")  # 3000 / 100kg
    _receive(db_session, item, "GRN-20261002-9022", date(2026, 10, 2), "10", "300.00")  # no weight -> unknown
    pts = client.get(f"/api/v1/ledger/price-history/{item.id}", headers=H).json()["points"]
    assert Decimal(str(pts[0]["rate_per_kg"])) == Decimal("30")
    assert pts[1]["rate_per_kg"] is None


def test_unpriced_and_unapproved_receipts(client: TestClient, db_session: Session):
    item = _item(db_session, "FDY-RM-904", "KG")
    _receive(db_session, item, "GRN-20261001-9031", date(2026, 10, 1), "10", None)
    grn = _receive(db_session, item, "GRN-20261002-9032", date(2026, 10, 2), "10", "70.00")
    grn.status = GRNStatus.REVERSED.value
    db_session.commit()
    body = client.get(f"/api/v1/ledger/price-history/{item.id}", headers=H).json()
    assert len(body["points"]) == 1 and body["points"][0]["rate_per_kg"] is None
    assert body["latest_rate_per_kg"] is None


def test_unknown_item_404(client: TestClient):
    assert client.get("/api/v1/ledger/price-history/999999", headers=H).status_code == 404
