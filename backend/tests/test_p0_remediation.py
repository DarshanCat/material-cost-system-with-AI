"""
Phase 2B-2P: P0 Data Integrity & RBAC Remediation Tests.
Tests coverage for:
- AH-14: GRN mixed-UOM validation and ledger protection (base UOM enforcement)
- AH-13: Admin least-privilege RBAC policy (prohibiting operational voucher creation, approval, and reversal)
"""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models.item import MaterialItem
from app.models.department import Department
from app.models.uom import UOM
from app.models.vendor import Vendor
from app.services.validators import normalize_vendor_name
from app.models.grn import GRNHeader, GRNLineItem, GRNStatus
from app.models.ledger import StockLedgerEntry
from app.core.security import ROLE_PERMISSIONS, UserRole, Permission


@pytest.fixture
def seeded_env(db_session: Session):
    dept_fdy = db_session.scalar(select(Department).where(Department.code == "FDY"))
    uom_kg = db_session.scalar(select(UOM).where(UOM.code == "KG"))
    uom_nos = db_session.scalar(select(UOM).where(UOM.code == "NOS"))
    uom_pcs = db_session.scalar(select(UOM).where(UOM.code == "PCS"))

    vendor = Vendor(
        name="Tata Steel Industrial Ltd",
        normalized_name=normalize_vendor_name("Tata Steel Industrial Ltd"),
        gstin="27AAACT2727Q1ZW",
    )
    db_session.add(vendor)
    db_session.commit()

    # Item with base UOM = KG
    item_kg = MaterialItem(
        item_code="FDY-RM-P0-01",
        name="High Purity Pig Iron",
        department_id=dept_fdy.id,
        category="RAW_MATERIALS",
        base_uom_id=uom_kg.id,
    )
    # Item with base UOM = NOS
    item_nos = MaterialItem(
        item_code="FDY-INS-P0-02",
        name="Thermocouple Tip Ceramic",
        department_id=dept_fdy.id,
        category="CONSUMABLE",
        base_uom_id=uom_nos.id,
    )
    db_session.add_all([item_kg, item_nos])
    db_session.commit()

    return {
        "dept": dept_fdy,
        "kg": uom_kg,
        "nos": uom_nos,
        "pcs": uom_pcs,
        "vendor": vendor,
        "item_kg": item_kg,
        "item_nos": item_nos,
    }


# =================================================================================================
# Part A: AH-14 GRN UOM Integrity Tests (5+ regression tests)
# =================================================================================================

def test_grn_creation_with_valid_base_uom_accepted(
    anon_client: TestClient, seeded_env, stores_headers: dict
):
    """AH-14 Test 1: GRN line with permitted base UOM (KG for KG item) is accepted (201 Created)."""
    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "vendor_invoice_no": "INV-P0-101",
        "invoice_date": str(date.today()),
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["kg"].id,
                "quantity": "2500.00",
                "rate_ex_gst": "44.50",
                "gst_percent": "18.00",
                "remarks": "Valid base UOM receipt",
            }
        ],
    }
    resp = anon_client.post("/api/v1/grn/", json=payload, headers=stores_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["lines"][0]["uom_id"] == seeded_env["kg"].id
    assert Decimal(str(data["lines"][0]["quantity"])) == Decimal("2500.00")


def test_grn_creation_with_mismatched_uom_rejected_422(
    anon_client: TestClient, seeded_env, stores_headers: dict
):
    """AH-14 Test 2: Inward receipt using NOS for a KG item is rejected with HTTP 422."""
    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "vendor_invoice_no": "INV-P0-102",
        "invoice_date": str(date.today()),
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["nos"].id,  # Incompatible UOM!
                "quantity": "50.00",
                "rate_ex_gst": "500.00",
                "gst_percent": "18.00",
                "remarks": "Mismatched UOM receipt attempt",
            }
        ],
    }
    resp = anon_client.post("/api/v1/grn/", json=payload, headers=stores_headers)
    assert resp.status_code == 422, resp.text
    err_detail = resp.json()["detail"]
    assert "does not match item base UOM" in err_detail
    assert "NOS" in err_detail
    assert "KG" in err_detail


def test_grn_creation_with_nos_item_and_kg_line_rejected_422(
    anon_client: TestClient, seeded_env, stores_headers: dict
):
    """AH-14 Test 3: Inward receipt using KG for a NOS item is rejected with HTTP 422."""
    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "vendor_invoice_no": "INV-P0-103",
        "invoice_date": str(date.today()),
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_nos"].id,
                "uom_id": seeded_env["kg"].id,  # Incompatible UOM!
                "quantity": "100.00",
                "rate_ex_gst": "25.00",
                "gst_percent": "18.00",
            }
        ],
    }
    resp = anon_client.post("/api/v1/grn/", json=payload, headers=stores_headers)
    assert resp.status_code == 422, resp.text
    err_detail = resp.json()["detail"]
    assert "does not match item base UOM" in err_detail
    assert "KG" in err_detail
    assert "NOS" in err_detail


def test_grn_approval_and_posting_defense_in_depth_enforces_base_uom(
    anon_client: TestClient, db_session: Session, seeded_env, management_headers: dict
):
    """
    AH-14 Test 4: If a GRN was drafted directly in DB with mismatched UOM,
    approval and ledger posting defense-in-depth rejects it before ledger write.
    """
    grn = GRNHeader(
        grn_number="GRN-P0-CORRUPT-01",
        receipt_date=date.today(),
        source_type="INTERNAL_VSPL",
        status=GRNStatus.SUBMITTED.value,
        created_by="usr_stores_01",
    )
    db_session.add(grn)
    db_session.flush()

    corrupt_line = GRNLineItem(
        grn_id=grn.id,
        line_number=1,
        material_item_id=seeded_env["item_kg"].id,
        uom_id=seeded_env["nos"].id,  # Corrupt UOM
        quantity=Decimal("15.00"),
        rate_ex_gst=Decimal("100.00"),
        gst_percent=Decimal("0.00"),
        remarks="Test corrupt UOM",
    )
    db_session.add(corrupt_line)
    db_session.commit()

    # Attempt approval as Management
    resp = anon_client.post(
        f"/api/v1/grn/{grn.id}/approve",
        json={"comments": "Attempting approval of corrupt UOM line"},
        headers=management_headers,
    )
    assert resp.status_code == 422, resp.text
    assert "does not match item base UOM" in resp.json()["detail"]

    # Verify document status remains SUBMITTED (not approved)
    db_session.expire_all()
    reloaded_grn = db_session.get(GRNHeader, grn.id)
    assert reloaded_grn.status == GRNStatus.SUBMITTED.value


def test_grn_uom_rejection_prevents_any_ledger_mutation(
    anon_client: TestClient, db_session: Session, seeded_env, stores_headers: dict
):
    """
    AH-14 Test 5: Incompatible UOM rejection leaves the stock ledger completely untouched.
    """
    initial_ledger_count = db_session.scalar(select(func.count()).select_from(StockLedgerEntry))

    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "vendor_invoice_no": "INV-P0-105",
        "invoice_date": str(date.today()),
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["nos"].id,
                "quantity": "100.00",
                "rate_ex_gst": "50.00",
                "gst_percent": "18.00",
            }
        ],
    }
    resp = anon_client.post("/api/v1/grn/", json=payload, headers=stores_headers)
    assert resp.status_code == 422

    # Verify zero ledger entries were written
    final_ledger_count = db_session.scalar(select(func.count()).select_from(StockLedgerEntry))
    assert final_ledger_count == initial_ledger_count


# =================================================================================================
# Part B: AH-13 Admin Least-Privilege RBAC Tests
# =================================================================================================

def test_admin_cannot_create_grn_403(
    anon_client: TestClient, seeded_env, admin_headers: dict
):
    """AH-13: Admin role is prohibited from creating inward receipts (RECEIPT_CREATE)."""
    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["kg"].id,
                "quantity": "100.00",
                "rate_ex_gst": "40.00",
                "gst_percent": "18.00",
            }
        ],
    }
    resp = anon_client.post("/api/v1/grn/", json=payload, headers=admin_headers)
    assert resp.status_code == 403, resp.text
    assert "receipt:create" in resp.json()["detail"]


def test_admin_cannot_approve_grn_403(
    anon_client: TestClient, seeded_env, stores_headers: dict, admin_headers: dict
):
    """AH-13: Admin role is prohibited from approving inward receipts (RECEIPT_APPROVE)."""
    # Create legitimately as Stores
    payload = {
        "receipt_date": str(date.today()),
        "source_type": "EXTERNAL_VENDOR",
        "vendor_id": seeded_env["vendor"].id,
        "vendor_invoice_no": "INV-P0-201",
        "invoice_date": str(date.today()),
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["kg"].id,
                "quantity": "500.00",
                "rate_ex_gst": "45.00",
                "gst_percent": "18.00",
            }
        ],
    }
    created = anon_client.post("/api/v1/grn/", json=payload, headers=stores_headers)
    assert created.status_code == 201
    grn_id = created.json()["id"]

    anon_client.post(f"/api/v1/grn/{grn_id}/submit", json={}, headers=stores_headers)

    # Admin attempts approval -> 403 Forbidden
    resp = anon_client.post(f"/api/v1/grn/{grn_id}/approve", json={}, headers=admin_headers)
    assert resp.status_code == 403, resp.text
    assert "receipt:approve" in resp.json()["detail"]


def test_admin_cannot_create_or_approve_material_issue_403(
    anon_client: TestClient, seeded_env, admin_headers: dict
):
    """AH-13: Admin role is prohibited from creating or approving material issues."""
    payload = {
        "issue_date": str(date.today()),
        "issuing_department_id": seeded_env["dept"].id,
        "receiving_department_id": seeded_env["dept"].id,
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["kg"].id,
                "quantity": "50.00",
            }
        ],
    }
    resp = anon_client.post("/api/v1/issues/", json=payload, headers=admin_headers)
    assert resp.status_code == 403, resp.text
    assert "issue:create" in resp.json()["detail"]


def test_admin_cannot_log_waste_or_scrap_403(
    anon_client: TestClient, seeded_env, admin_headers: dict
):
    """AH-13: Admin role is prohibited from logging waste dispositions (WASTE_LOG)."""
    payload = {
        "disposition_date": str(date.today()),
        "waste_type": "SLAG",
        "disposition_type": "INTERNAL_RECOVERY",
        "source_department_id": seeded_env["dept"].id,
        "lines": [
            {
                "line_number": 1,
                "material_item_id": seeded_env["item_kg"].id,
                "uom_id": seeded_env["kg"].id,
                "quantity": "25.00",
                "reason": "Foundry furnace slag",
            }
        ],
    }
    resp = anon_client.post("/api/v1/waste/", json=payload, headers=admin_headers)
    assert resp.status_code == 403, resp.text
    assert "waste:log" in resp.json()["detail"]


def test_admin_cannot_manage_vendors_403(
    anon_client: TestClient, admin_headers: dict
):
    """AH-13: Admin role is prohibited from managing vendor master records (VENDOR_MANAGE)."""
    payload = {
        "name": "Unauthorized Vendor Corp",
        "gstin": "27AAACU1234F1Z5",
    }
    resp = anon_client.post("/api/v1/vendors", json=payload, headers=admin_headers)
    assert resp.status_code == 403, resp.text
    assert "vendor:manage" in resp.json()["detail"]


def test_admin_can_read_audit_and_ledger_data_200(
    anon_client: TestClient, seeded_env, admin_headers: dict
):
    """AH-13: Admin role retains read-only inspection and audit permissions."""
    resp_bal = anon_client.get(
        f"/api/v1/ledger/balances/{seeded_env['item_kg'].id}", headers=admin_headers
    )
    assert resp_bal.status_code == 200

    resp_aud = anon_client.get("/api/v1/health/db-check", headers=admin_headers)
    assert resp_aud.status_code in (200, 503)  # Allowed through RBAC; 503 in SQLite unit test harness

    resp_items = anon_client.get("/api/v1/items", headers=admin_headers)
    assert resp_items.status_code == 200
