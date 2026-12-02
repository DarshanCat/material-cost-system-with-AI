"""OMS -> MMS rejection notices: service sign-in, idempotency, conflicts, inbox."""
import pytest
from fastapi.testclient import TestClient

from app.core import service_auth
from app.core.config import settings

CALLER = "vspl-oms-runner@vspl-oms-510015.iam.gserviceaccount.com"
AUD = "https://mms.example.test"
URL = "/api/v1/oms-notices"


def _claims(**kw):
    base = {"iss": "https://accounts.google.com", "email": CALLER, "email_verified": True, "aud": AUD}
    base.update(kw)
    return base


@pytest.fixture(autouse=True)
def _configured(monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", True)
    monkeypatch.setattr(settings, "OMS_NOTICE_CALLER_EMAIL", CALLER)
    monkeypatch.setattr(settings, "OMS_NOTICE_AUDIENCE", AUD)

    def fake(token, audience):
        assert audience == AUD
        if token == "good":
            return _claims()
        if token == "other-caller":
            return _claims(email="someone@else.com")
        if token == "unverified":
            return _claims(email_verified=False)
        if token == "bad-issuer":
            return _claims(iss="https://evil.example")
        raise ValueError("bad signature")

    service_auth.set_verifier(fake)
    yield
    service_auth.set_verifier(None)


def _notice(**kw):
    base = {"mrb_id": "11111111-1111-1111-1111-111111111111", "mrb_number": "MRB-00042", "work_order_number": "WO-100",
            "part_number": "P-77", "part_name": "Bracket", "heat_number": "H-20261201-0001", "pieces": 12,
            "reason": "Shrinkage", "defect_code": "SH01", "reviewed_by": "QA One", "reviewed_at": "2026-12-02T10:00:00Z"}
    base.update(kw)
    return base


def _h(tok="good"):
    return {"Authorization": f"Bearer {tok}"}


def test_not_configured_answers_503(anon_client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "OMS_NOTICE_ENABLED", False)
    assert anon_client.post(URL, json=_notice(), headers=_h()).status_code == 503


def test_missing_wrong_or_foreign_token_is_401(anon_client: TestClient):
    assert anon_client.post(URL, json=_notice()).status_code == 401
    for tok in ("garbage", "other-caller", "unverified", "bad-issuer"):
        assert anon_client.post(URL, json=_notice(), headers=_h(tok)).status_code == 401, tok


def test_user_login_token_cannot_post(anon_client: TestClient, stores_headers):
    assert anon_client.post(URL, json=_notice(), headers=stores_headers).status_code == 401


def test_notice_is_stored_and_listed_without_touching_stock(anon_client: TestClient, db_session, stores_headers):
    from app.models.ledger import StockLedgerEntry
    before = db_session.query(StockLedgerEntry).count()
    r = anon_client.post(URL, json=_notice(), headers=_h())
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "AWAITING_GRN" and r.json()["pieces"] == 12
    assert db_session.query(StockLedgerEntry).count() == before
    rows = anon_client.get(URL, headers=stores_headers).json()
    assert [x["mrb_number"] for x in rows] == ["MRB-00042"]


def test_resend_is_stored_once(anon_client: TestClient, stores_headers):
    assert anon_client.post(URL, json=_notice(), headers=_h()).status_code == 201
    again = anon_client.post(URL, json=_notice(reviewed_at="2026-12-02T11:00:00Z"), headers=_h())
    assert again.status_code == 200
    assert len(anon_client.get(URL, headers=stores_headers).json()) == 1


def test_same_mrb_with_different_numbers_is_refused(anon_client: TestClient, stores_headers):
    assert anon_client.post(URL, json=_notice(), headers=_h()).status_code == 201
    r = anon_client.post(URL, json=_notice(pieces=13), headers=_h())
    assert r.status_code == 409
    rows = anon_client.get(URL, headers=stores_headers).json()
    assert len(rows) == 1 and rows[0]["pieces"] == 12


@pytest.mark.parametrize("bad", [{"pieces": 0}, {"pieces": -3}, {"mrb_id": ""}, {"mrb_number": ""}])
def test_invalid_notice_is_422(anon_client: TestClient, bad):
    assert anon_client.post(URL, json=_notice(**bad), headers=_h()).status_code == 422


def test_inbox_needs_receipt_read(anon_client: TestClient, accounts_headers=None):
    assert anon_client.get(URL).status_code == 401
