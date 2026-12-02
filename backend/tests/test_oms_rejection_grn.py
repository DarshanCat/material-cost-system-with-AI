"""Rejection GRN of OMS lots: Stores types pieces counted + weight; one GRN per lot; record only; sent to OMS."""
import json
import urllib.error
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core import service_auth
from app.core.config import settings
from app.core.security import UserRole
from app.models.oms_notice import OmsRejectionGrn, OmsRejectionNotice
from app.services import oms_status_sync as sync

CALLER = "vspl-oms-runner@vspl-oms-510015.iam.gserviceaccount.com"
AUD = "https://mms.example.test"
URL = "/api/v1/oms-notices"


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", True)
    monkeypatch.setattr(settings, "OMS_NOTICE_CALLER_EMAIL", CALLER)
    monkeypatch.setattr(settings, "OMS_NOTICE_AUDIENCE", AUD)
    monkeypatch.setattr(settings, "OMS_API_URL", "https://oms.example.test")
    service_auth.set_verifier(lambda t, a: {"iss": "https://accounts.google.com", "email": CALLER, "email_verified": True} if t == "good" else (_ for _ in ()).throw(ValueError("bad")))
    sync.set_token_provider(lambda aud: f"mms-token-for-{aud}")
    sync.set_spawner(lambda fn: None)           # the endpoint's background send is captured, not run
    yield
    service_auth.set_verifier(None)
    sync.set_token_provider(None)
    sync.set_spawner(None)


def _notice(client, n=1, pieces=10, **kw):
    body = {"mrb_id": f"00000000-0000-0000-0000-{n:012d}", "mrb_number": f"MRB-{n:05d}", "work_order_number": f"WO-{n}",
            "part_number": "P-1", "heat_number": "H-1", "pieces": pieces, "reason": "Porosity"}
    body.update(kw)
    r = client.post(URL, json=body, headers={"Authorization": "Bearer good"})
    assert r.status_code == 201, r.text
    return r.json()


def _grn(client, headers, notice_id, **kw):
    body = {"pieces_received": 10, "weight_kg": "125.5"}
    body.update(kw)
    return client.post(f"{URL}/{notice_id}/grn", json=body, headers=headers)


def test_stores_books_the_grn_and_the_lot_is_done(anon_client: TestClient, stores_headers):
    n = _notice(anon_client)
    r = _grn(anon_client, stores_headers, n["id"], remarks="all counted")
    assert r.status_code == 201, r.text
    g = r.json()
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    assert g["grn_number"] == f"RGRN-{today}-0001"
    assert g["pieces_received"] == 10 and float(g["weight_kg"]) == 125.5 and g["created_by"] == "usr_stores_01"
    assert g["oms_sync_status"] == "PENDING"
    row = anon_client.get(URL, headers=stores_headers).json()[0]
    assert row["status"] == "GRN_DONE" and row["grn"]["grn_number"] == g["grn_number"]
    assert anon_client.get(f"{URL}?status=AWAITING_GRN", headers=stores_headers).json() == []
    assert len(anon_client.get(f"{URL}?status=GRN_DONE", headers=stores_headers).json()) == 1


def test_grn_is_a_record_only_stock_ledger_and_costing_untouched(anon_client: TestClient, db_session, stores_headers):
    from app.models.costing import CostingRun
    from app.models.grn import GRNHeader
    from app.models.ledger import StockLedgerEntry
    before = (db_session.query(StockLedgerEntry).count(), db_session.query(CostingRun).count(), db_session.query(GRNHeader).count())
    n = _notice(anon_client)
    assert _grn(anon_client, stores_headers, n["id"]).status_code == 201
    assert (db_session.query(StockLedgerEntry).count(), db_session.query(CostingRun).count(), db_session.query(GRNHeader).count()) == before


def test_grn_numbers_run_in_sequence(anon_client: TestClient, stores_headers):
    a, b = _notice(anon_client, 1), _notice(anon_client, 2)
    g1 = _grn(anon_client, stores_headers, a["id"]).json()["grn_number"]
    g2 = _grn(anon_client, stores_headers, b["id"]).json()["grn_number"]
    assert g1.endswith("-0001") and g2.endswith("-0002")


def test_only_one_grn_per_lot(anon_client: TestClient, db_session, stores_headers):
    n = _notice(anon_client)
    assert _grn(anon_client, stores_headers, n["id"]).status_code == 201
    r = _grn(anon_client, stores_headers, n["id"])
    assert r.status_code == 409 and db_session.query(OmsRejectionGrn).count() == 1


def test_unknown_lot_is_404(anon_client: TestClient, stores_headers):
    assert _grn(anon_client, stores_headers, 9999).status_code == 404


def test_cannot_count_more_than_oms_reported(anon_client: TestClient, db_session, stores_headers):
    n = _notice(anon_client, pieces=10)
    r = _grn(anon_client, stores_headers, n["id"], pieces_received=11)
    assert r.status_code == 422 and "cannot be more" in r.json()["detail"]
    assert db_session.query(OmsRejectionGrn).count() == 0
    assert db_session.query(OmsRejectionNotice).one().status == "AWAITING_GRN"


def test_a_different_count_needs_a_reason(anon_client: TestClient, db_session, stores_headers):
    n = _notice(anon_client, pieces=10)
    assert _grn(anon_client, stores_headers, n["id"], pieces_received=8).status_code == 422
    assert _grn(anon_client, stores_headers, n["id"], pieces_received=8, remarks="   ").status_code == 422
    assert db_session.query(OmsRejectionGrn).count() == 0
    ok = _grn(anon_client, stores_headers, n["id"], pieces_received=8, remarks="2 pieces broken in transit")
    assert ok.status_code == 201 and ok.json()["pieces_received"] == 8


@pytest.mark.parametrize("bad", [{"weight_kg": "0"}, {"weight_kg": "-5"}, {"weight_kg": "abc"}, {"pieces_received": 0}, {"pieces_received": -1}])
def test_invalid_numbers_are_422(anon_client: TestClient, db_session, stores_headers, bad):
    n = _notice(anon_client)
    assert _grn(anon_client, stores_headers, n["id"], **bad).status_code == 422
    assert db_session.query(OmsRejectionGrn).count() == 0


def test_weight_and_pieces_are_required(anon_client: TestClient, stores_headers):
    n = _notice(anon_client)
    assert anon_client.post(f"{URL}/{n['id']}/grn", json={"pieces_received": 10}, headers=stores_headers).status_code == 422
    assert anon_client.post(f"{URL}/{n['id']}/grn", json={"weight_kg": "5"}, headers=stores_headers).status_code == 422


def test_only_stores_can_book_it_not_even_admin(anon_client: TestClient, role_headers):
    n = _notice(anon_client)
    for role in (UserRole.ADMIN, UserRole.QUALITY, UserRole.FOUNDRY, UserRole.PURCHASE, UserRole.ACCOUNTS, UserRole.MANAGEMENT):
        assert _grn(anon_client, role_headers(role), n["id"]).status_code == 403, role
    assert _grn(anon_client, role_headers(UserRole.STORES), n["id"]).status_code == 201
    assert anon_client.post(f"{URL}/{n['id']}/grn", json={"pieces_received": 1, "weight_kg": "1"}).status_code == 401


def test_service_token_cannot_book_a_grn(anon_client: TestClient):
    n = _notice(anon_client)
    r = anon_client.post(f"{URL}/{n['id']}/grn", json={"pieces_received": 10, "weight_kg": "5"}, headers={"Authorization": "Bearer good"})
    assert r.status_code == 401


# ------------------------------------------------------------------------------------------- send to OMS
class _Resp:
    def __init__(self, status=201):
        self.status = status
    def __enter__(self): return self
    def __exit__(self, *a): return False


def _book(client, headers, **kw):
    n = _notice(client, **kw)
    return n, _grn(client, headers, n["id"]).json()


def test_grn_is_sent_to_oms_with_the_service_token(anon_client: TestClient, db_session, stores_headers, monkeypatch):
    n, g = _book(anon_client, stores_headers)
    calls = []
    monkeypatch.setattr(sync.urllib.request, "urlopen", lambda req, timeout=0: (calls.append((req.full_url, dict(req.headers), json.loads(req.data))) or _Resp(201)))
    assert sync.send_pending(db_session) == 1
    url, headers, body = calls[0]
    assert url == "https://oms.example.test/api/v1/integrations/mms/rejection-grn"
    assert headers["Authorization"] == "Bearer mms-token-for-https://oms.example.test"
    assert body["mrb_id"] == n["mrb_id"] and body["grn_number"] == g["grn_number"]
    assert body["pieces_notified"] == 10 and body["pieces_received"] == 10 and body["weight_kg"] in ("125.5", "125.5000")
    row = db_session.query(OmsRejectionGrn).one()
    assert row.oms_sync_status == "SENT" and row.oms_sync_attempts == 1 and row.oms_synced_at is not None
    assert sync.send_pending(db_session) == 0                          # nothing left


def test_failed_send_stays_pending_and_is_retried(anon_client: TestClient, db_session, stores_headers, monkeypatch):
    _book(anon_client, stores_headers)

    def down(req, timeout=0):
        raise urllib.error.URLError("unreachable")
    monkeypatch.setattr(sync.urllib.request, "urlopen", down)
    assert sync.send_pending(db_session) == 0
    row = db_session.query(OmsRejectionGrn).one()
    assert row.oms_sync_status == "PENDING" and row.oms_sync_attempts == 1 and "Could not reach OMS" in row.oms_sync_error
    monkeypatch.setattr(sync.urllib.request, "urlopen", lambda req, timeout=0: _Resp(200))
    r = anon_client.post(f"{URL}/grn-sync/retry", headers=stores_headers)
    assert r.status_code == 200 and r.json() == {"sent": 1, "enabled": True}
    db_session.refresh(row)
    assert row.oms_sync_status == "SENT" and row.oms_sync_error is None


def test_oms_refusal_and_token_failure_are_recorded_not_raised(anon_client: TestClient, db_session, stores_headers, monkeypatch):
    _book(anon_client, stores_headers)

    def refuse(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 409, "conflict", {}, __import__("io").BytesIO(b'{"detail":"different GRN"}'))
    monkeypatch.setattr(sync.urllib.request, "urlopen", refuse)
    assert sync.send_pending(db_session) == 0
    assert "409" in db_session.query(OmsRejectionGrn).one().oms_sync_error

    def boom(aud):
        raise RuntimeError("no credentials")
    sync.set_token_provider(boom)
    assert sync.send_pending(db_session) == 0
    assert "no credentials" in db_session.query(OmsRejectionGrn).one().oms_sync_error


def test_nothing_is_sent_when_the_link_is_off(anon_client: TestClient, db_session, stores_headers, monkeypatch):
    _book(anon_client, stores_headers)
    monkeypatch.setattr(settings, "OMS_API_URL", "")
    monkeypatch.setattr(sync.urllib.request, "urlopen", lambda *a, **k: pytest.fail("must not call OMS"))
    assert sync.send_pending(db_session) == 0
    assert db_session.query(OmsRejectionGrn).one().oms_sync_status == "PENDING"


def test_booking_starts_a_background_send_and_survives_its_failure(anon_client: TestClient, db_session, stores_headers):
    started = []
    sync.set_spawner(lambda fn: started.append(fn))
    n = _notice(anon_client)
    assert _grn(anon_client, stores_headers, n["id"]).status_code == 201
    assert len(started) == 1                                          # one background send was started

    def cannot_start(fn):
        raise RuntimeError("no worker")
    sync.set_spawner(cannot_start)
    n2 = _notice(anon_client, 2)
    assert _grn(anon_client, stores_headers, n2["id"]).status_code == 201   # a broken sender never blocks the GRN
