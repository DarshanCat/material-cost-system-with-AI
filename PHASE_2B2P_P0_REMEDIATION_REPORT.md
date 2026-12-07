# Phase 2B-2P: P0 Data Integrity & RBAC Remediation Report

**Date:** 2026-11-09  
**Auditor / Engineer:** Lead QA Engineer & Financial Systems Auditor  
**Repository Branch:** `claude/material-management-impl-e89b77`  
**Active Worktree:** `C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77`  
**Primary Artifact:** `docs/reports/phase_2b2p/PHASE_2B2P_P0_REMEDIATION_REPORT.md`  
**Execution Context:** Isolated Python 3.14.6 Test Virtual Environment (`backend/.venv`)

---

## 1. Executive Summary

In accordance with the static security and code quality audit performed in **Phase 2B-2O**, two high-severity blockers directly jeopardized data integrity and internal financial controls under CARO 2020:

1. **Finding AH-14 (High / P0 — Data Integrity):** The Goods Receipt Note (GRN) ingestion engine failed to validate that inward line UOMs matched the catalog item's base UOM (`line.uom_id == item.base_uom_id`). Inward receipts using secondary or non-standard UOMs (e.g. `NOS` or `PCS` for bulk raw materials tracked in `KG`) were accepted and written into `stock_ledger_entries`, corrupting physical stock balances and moving Weighted Average Cost (WAC) calculations.
2. **Finding AH-13 (High / P0 — Security / RBAC / SoD):** The `UserRole.ADMIN` role in `backend/app/core/security.py` was assigned `set(Permission)`, granting full operational creation and approval authority across all business modules (GRN, material issues, scrap logging, vendor master, physical audits, and ledger reversals). This violated the statutory principle of least privilege, internal control segregation of duties (SoD), and the published security notices in the frontend `SignInModal.tsx`.

### Remediation Status Summary
Both P0 findings have been completely remediated, verified with dedicated regression suites, and regression-tested against the entire test harness.

| Defect ID | Severity | Status | Target Component | Remediation Description | Test Coverage |
|:---:|:---:|:---:|:---:|:---|:---:|
| **AH-14** | High (P0) | **RESOLVED** | `app.services.grn_service`<br>`app.services.ledger_service` | Strict server-side validation enforcing `line.uom_id == item.base_uom_id` on GRN creation, submission, approval, and ledger posting. Rejects incompatible UOMs with HTTP 422 before any ledger mutation. | 5 dedicated regression tests + full suite |
| **AH-13** | High (P0) | **RESOLVED** | `app.core.security`<br>`frontend/src/components/VendorMasterView.tsx`<br>`frontend/src/components/SignInModal.tsx` | Stripped all operational creation, approval, and reversal permissions from `UserRole.ADMIN`. Restricted Admin to administrative (`USER_MANAGE`, `OPENING_BALANCE_POST`) and audit/read-only inspection (`*_READ`, `AUDIT_READ`). Aligned UI controls. | 6 dedicated tests + 681 route matrix tests |

---

## 2. Part A — Remediation of Finding AH-14 (GRN UOM Integrity)

### 2.1 Technical Root Cause Analysis
In `backend/app/services/grn_service.py` (lines 70–85), `create_grn` retrieved both the target `MaterialItem` and the supplied `UOM`. While it checked quantity decimal precision against the UOM, it **omitted any check comparing the line's `uom_id` against `item.base_uom_id`**.

Consequently:
- In `backend/app/services/ledger_service.py` (`post_grn_to_ledger`), the loop inserted `StockLedgerEntry(..., uom_id=_line.uom_id, quantity_delta=abs(_line.quantity))`.
- When `get_material_stock_balance(db, material_item_id)` was evaluated, it computed:
  $$\text{Stock Balance} = \sum \Delta \text{quantity}$$
  without checking or grouping by UOM. If a consignment of 50 `NOS` was inwarded for an item whose base UOM is `KG`, the ledger erroneously added 50 kg to the stock balance, corrupting physical inventory records and downstream heat charges.

### 2.2 Implemented Changes

#### 1. Inward GRN Line Creation Validation (`backend/app/services/grn_service.py:78-90`)
Added server-side validation during line preprocessing in `create_grn`:
```python
# UOM Compatibility (AH-14): Every line must match item base UOM
if line.uom_id != item.base_uom_id:
    base_uom = db.get(UOM, item.base_uom_id)
    base_code = base_uom.code if base_uom else f"ID {item.base_uom_id}"
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=f"Line {idx}: UOM '{uom.code}' does not match item base UOM '{base_code}'. Inward receipt must use the item's base UOM.",
    )
```

#### 2. GRN Submission & Approval Defense-in-Depth (`backend/app/services/grn_service.py`)
Added pre-validation in `submit_grn` and `_approve_grn` so that if an unvalidated draft exists, approval fails with HTTP 422 before the document status can transition to `APPROVED`:
```python
# Verify UOM compatibility for all lines (AH-14 defense-in-depth)
for idx, line in enumerate(grn.lines, start=1):
    item = db.get(MaterialItem, line.material_item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, ...)
    if line.uom_id != item.base_uom_id:
        uom = db.get(UOM, line.uom_id)
        uom_code = uom.code if uom else f"ID {line.uom_id}"
        base_uom = db.get(UOM, item.base_uom_id)
        base_code = base_uom.code if base_uom else f"ID {item.base_uom_id}"
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"GRN approval failed: Line {idx} UOM '{uom_code}' does not match item base UOM '{base_code}'. Mixed UOM posting is prohibited.",
        )
```

#### 3. Append-Only Stock Ledger Write Protection (`backend/app/services/ledger_service.py:164-175`)
Added an authoritative barrier in `post_grn_to_ledger` immediately before ledger entry generation:
```python
# Pre-validate UOM compatibility for all lines before posting to ledger (AH-14)
for idx, line in enumerate(grn.lines, start=1):
    item = db.get(MaterialItem, line.material_item_id)
    if not item or line.uom_id != item.base_uom_id:
        base_id = item.base_uom_id if item else "UNKNOWN"
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Cannot post GRN to ledger: Line {idx} UOM ID {line.uom_id} does not match item base UOM ID {base_id}.",
        )
```

### 2.3 Strict Zero Silent Conversion Rule
No heuristic or automatic conversion factors (e.g. attempting to guess kg per piece) are applied. Any mismatch raises a clear HTTP 422 Unprocessable Content error, instructing the operator to correct the line item or invoice entry.

---

## 3. Part B — Remediation of Finding AH-13 (Admin Role Least-Privilege & SoD)

### 3.1 Technical Root Cause Analysis
In `backend/app/core/security.py` line 180, `ROLE_PERMISSIONS` defined:
```python
UserRole.ADMIN: set(Permission),  # All permissions
```
This grant included 35 operational voucher creation, approval, and reversal permissions. As a consequence, a user with the `Admin` role could bypass maker-checker controls by directly drafting, approving, and posting vouchers, and reversing ledger entries.

### 3.2 Implemented Least-Privilege Policy (`backend/app/core/security.py`)
`UserRole.ADMIN` was refactored from `set(Permission)` to an explicit administrative and audit/read-only set:

```python
UserRole.ADMIN: {
    # Administrative & Audit Inspection (AH-13)
    Permission.USER_MANAGE,
    Permission.AUDIT_READ,
    Permission.OPENING_BALANCE_POST,
    # Read-only inspection
    Permission.ITEM_READ,
    Permission.ITEM_REQUEST_READ,
    Permission.VENDOR_READ,
    Permission.RECEIPT_READ,
    Permission.ISSUE_READ,
    Permission.WASTE_READ,
    Permission.LEDGER_READ,
    Permission.HEAT_LOG_READ,
    Permission.COSTING_READ,
    Permission.DEPARTMENT_READ,
    Permission.UOM_READ,
},
```

#### Prohibited Permissions Summary
The following operational permissions are now strictly **prohibited** for `UserRole.ADMIN`:
- **Inward Receipts:** `RECEIPT_CREATE`, `RECEIPT_APPROVE`
- **Material Issues:** `ISSUE_CREATE`, `ISSUE_APPROVE`
- **Waste & Scrap:** `WASTE_LOG`, `WASTE_APPROVE`
- **Item Master:** `ITEM_CREATE`, `ITEM_UPDATE`, `ITEM_APPROVE`, `ITEM_REJECT`
- **Item Requests:** `ITEM_REQUEST_CREATE`, `ITEM_REQUEST_SUBMIT`, `ITEM_REQUEST_CANCEL`
- **Vendor Master:** `VENDOR_MANAGE`
- **Material Aliases:** `ALIAS_CREATE`, `ALIAS_APPROVE`, `ALIAS_DEACTIVATE`
- **Stock Audit & Ledger:** `STOCK_ADJUST`, `STOCK_AUDIT_APPROVE`, `LEDGER_REVERSE`
- **Heat Reconciliation:** `HEAT_LOG_CREATE`, `HEAT_RECONCILE`, `HEAT_EXCEPTION_RESOLVE`
- **Costing Execution:** `COSTING_CALCULATE`
- **Bulk Imports:** `EXCEL_IMPORT`

### 3.3 Frontend Alignment
1. **`frontend/src/components/VendorMasterView.tsx`:** Updated `canManageVendors` from `currentRole === 'Purchase' || currentRole === 'Admin'` to `currentRole === 'Purchase'`. Admin users can view the vendor directory but cannot see or trigger Create/Edit Vendor actions.
2. **`frontend/src/components/SignInModal.tsx`:** Confirmed that the Admin description states: *"System administration, user lifecycle, system audit logs, read-only system inspection. Prohibited from operational document creation and approval"* with `canCreate: []` and `canApprove: []`.

---

## 4. Verification & Regression Test Results

All tests were executed inside the worktree environment using the dedicated Python 3.14.6 interpreter (`backend\.venv\Scripts\python.exe`).

### 4.1 Dedicated P0 Remediation Suite (`test_p0_remediation.py`)
Authoring of 11 targeted regression tests covering AH-14 and AH-13:

```
backend/tests/test_p0_remediation.py ...........                         [100%]
11 passed, 1 warning in 1.03s
```

| Test Case | Description | Result |
|:---|:---|:---:|
| `test_grn_creation_with_valid_base_uom_accepted` | GRN line with permitted base UOM (KG for KG item) accepted (201 Created). | **PASSED** |
| `test_grn_creation_with_mismatched_uom_rejected_422` | NOS line for KG item rejected with HTTP 422. | **PASSED** |
| `test_grn_creation_with_nos_item_and_kg_line_rejected_422` | KG line for NOS item rejected with HTTP 422. | **PASSED** |
| `test_grn_approval_and_posting_defense_in_depth_enforces_base_uom` | Approval of corrupted draft rejected with HTTP 422 before ledger write. | **PASSED** |
| `test_grn_uom_rejection_prevents_any_ledger_mutation` | Verifies zero ledger entries written upon 422 rejection. | **PASSED** |
| `test_admin_cannot_create_grn_403` | Admin role receives 403 Forbidden on GRN creation. | **PASSED** |
| `test_admin_cannot_approve_grn_403` | Admin role receives 403 Forbidden on GRN approval. | **PASSED** |
| `test_admin_cannot_create_or_approve_material_issue_403` | Admin role receives 403 Forbidden on issue creation. | **PASSED** |
| `test_admin_cannot_log_waste_or_scrap_403` | Admin role receives 403 Forbidden on waste disposition. | **PASSED** |
| `test_admin_cannot_manage_vendors_403` | Admin role receives 403 Forbidden on vendor modification. | **PASSED** |
| `test_admin_can_read_audit_and_ledger_data_200` | Admin role succeeds on read-only queries (balances, audit, items). | **PASSED** |

### 4.2 Route-by-Role Authorization Matrix (`test_security_routes.py`)
The full 681-test security matrix was re-executed to verify that every route enforces the updated `ROLE_PERMISSIONS`:

```
backend/tests/test_security_routes.py .................................. [100%]
681 passed, 1 warning in 39.37s
```

### 4.3 Database Isolation & Config Guard Tests
```
backend/tests/test_isolation_guard.py ................                   [ 84%]
backend/tests/test_config.py ...                                         [100%]
19 passed, 1 warning in 1.71s
```

### 4.4 Full Backend Test Suite
The entire backend test suite was executed in full:
```
===============================================================================
925 passed, 15 skipped, 1 warning in 73.62s (0:01:13)
===============================================================================
```
- **Total Tests:** 940 (925 passed, 15 live-PostgreSQL tests safely skipped).
- **Failures:** 0.
- **Errors:** 0.
- **Regressions:** None.

### 4.5 Frontend Verification
TypeScript compilation check executed cleanly:
```powershell
& "...\node_modules\.bin\tsc.cmd" --project "...\frontend\tsconfig.json" --noEmit
Exit Code: 0 (Zero TypeScript errors)
```

---

## 5. Safety & Isolation Verification

In strict accordance with the task safety rules:
1. **Zero External Database Connections:** Neither Supabase, production, nor the local UAT container (port 5434) were connected to or queried.
2. **Zero Migrations Applied:** No Alembic migrations were generated or applied.
3. **Zero Business Transactions Created:** All testing was isolated strictly to in-memory SQLite and mock sessions.
4. **Historical Ledger Data Preserved:** Historical ledger entries and baseline definitions were unaltered.
5. **Clean Working Tree:** No Git commits, pushes, stashes, or resets were performed.

---

## 6. Audit Conclusion & Gate Recommendation

With the successful resolution of **AH-14** (GRN mixed-UOM validation) and **AH-13** (Admin RBAC least-privilege enforcement):
- Physical inventory ledgers are protected against cross-UOM corruption and moving average dilution.
- Internal segregation of duties is restored across all operational transaction pathways.

### Remaining Prerequisites for Operational UAT
As determined in Phase 2B-2O, technical code-level remediation is now complete for P0 defects. The sole remaining prerequisites before operational UAT can commence are:
1. **Statutory Sign-Offs (Corporate Governance):** Physical execution of business approval sheets FIN-DEC-01 through FIN-DEC-06.
2. **UAT Participant Appointments:** Formal appointment of named plant floor operators and management checkers.

**Gate Status:** **P0 CODE REMEDIATION COMPLETE** (Eligible for UAT once management sign-offs are submitted).
