# VSPL MMS — Unit of Measure (UOM) Control Coverage Matrix
## Cross-Module Integrity Inventory & Excel Preview Gap Analysis

**Document ID:** `UOM-COV-2B2R-01`  
**System:** Vijay Spheroidals Pvt. Ltd. — Material Management & Costing System (VSPL MMS)  
**Governing Standard:** CARO 2020 (Clause 3(ii) — Maintenance of Inventory Records)  
**Audit Stage:** Phase 2B-2R  
**Repository Branch:** `claude/material-management-impl-e89b77`  
**Active Worktree:** `C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77`  
**Artifact Path:** `docs/reports/phase_2b2r/UOM_CONTROL_COVERAGE_MATRIX.md`

---

## 1. Executive Summary

In **Phase 2B-2P**, remediation for **Finding AH-14** established a rigorous 4-layer defense-in-depth barrier preventing Goods Receipt Notes (GRN) from recording inward lines in units of measure incompatible with the catalog item's base UOM (`line.uom_id != item.base_uom_id`).

In **Phase 2B-2Q**, independent verification confirmed that while core GRN ledger posting is 100% protected, two related structural vulnerabilities remain:
1. **The Excel Import Preview-vs-Commit Divergence:** The Excel GRN `/validate` preview endpoint returns a valid status (`is_valid=True`, zero errors) for mismatched UOM lines, but the subsequent `/commit` call crashes with HTTP 422.
2. **Cross-Module UOM Validation Coverage Gap:** Operational vouchers outside GRN—specifically **Material Issues**, **Waste Dispositions**, **Physical Stock Audits**, and **Opening Stock Balances**—lack server-side base UOM enforcement, allowing non-base UOM movements to enter the append-only stock ledger.

This document delivers an exhaustive control coverage inventory across all transaction workflows and details the remediation plan for the Excel preview endpoint.

---

## 2. Comprehensive UOM Control Coverage Matrix

| Workflow / Module | Item Base UOM Enforced? | Conversion Support | Validation Before Document Creation | Validation Before Ledger Posting | Existing Regression Test Coverage | Identified Gaps & Risk Severity |
|:---|:---:|:---:|:---|:---|:---|:---|
| **Standard Goods Receipt Note (GRN)** | **YES** | None (Strict Identity) | **YES** (`grn_service.py:82-88`)<br>Rejects mismatch with HTTP 422. | **YES** (`grn_service.py:188-254`, `ledger_service.py:168-175`)<br>Defense-in-depth on submit, approve, and post. | `test_p0_remediation.py`<br>5 dedicated tests verifying creation, approval, and posting blocks. | **NONE (FULLY PROTECTED)**<br>Zero ledger poisoning risk. |
| **Excel Bulk GRN Import** | **PARTIAL** | None | **NO** in `/validate` preview (`excel_import_service.py:257-289`).<br>**YES** in `/commit` (`excel_import_service.py:590`). | **YES**<br>Handled by `create_grn` during batch commit. | `test_excel_import.py`<br>Tests standard batch import; does not test UOM preview error. | **MEDIUM (UX DIVERGENCE)**<br>Preview displays false green checkmarks; commit throws HTTP 422. |
| **Material Issue Slip** | **NO** | None | **NO** (`issue_service.py:63-88`)<br>Validates item/UOM existence and decimal precision only. | **NO** (`ledger_service.py:209-294`)<br>Negative balance check compares raw numbers without UOM normalization. | `test_issues.py`<br>`test_ledger_issues.py`<br>Zero assertions on UOM mismatch. | **CRITICAL (DATA INTEGRITY)**<br>Issue in non-base UOM (e.g. NOS for KG) directly corrupts physical stock and WAC. |
| **Excel Bulk Issue Import** | **NO** | None | **NO** in `/validate` preview.<br>**NO** in `/commit` (`excel_import_service.py:618-639`). | **NO** (`post_issue_to_ledger`). | `test_excel_import.py`<br>Covers happy-path issue import only. | **CRITICAL (BULK POISONING)**<br>Batch imports with wrong UOMs bypass all checks and reach ledger. |
| **Waste / Scrap Disposition** | **NO** | None | **NO** (`waste_service.py:59-83`)<br>Checks UOM existence and decimal precision only. | **NO** (`ledger_service.py:302-397`)<br>Scrap outward deducted using line UOM directly. | `test_waste.py`<br>Tests scrap outward, recovery, hold; no UOM checks. | **HIGH (COSTING DISTORTION)**<br>Corrupts melt loss % (Formula F-07) and liquid rate (Formula F-08). |
| **Excel Bulk Waste Import** | **NO** | None | **NO** in `/validate` preview.<br>**NO** in `/commit` (`excel_import_service.py:646-692`). | **NO** (`post_waste_to_ledger`). | `test_excel_import.py`<br>Covers happy-path waste import only. | **HIGH (BULK POISONING)**<br>Allows bulk insertion of invalid UOM scrap movements. |
| **Physical Stock Audit** | **NO** | None | **NO** (`physical_audit_service.py:50-65`)<br>Calculates variance: `line.physical_quantity - sys_qty` across mixed UOMs! | **NO** (`ledger_service.py:400-485`)<br>Posts signed variance directly to stock ledger. | `test_physical_audits.py`<br>Tests cutoff calculations; zero UOM validation. | **CRITICAL (ARITHMETIC DISASTER)**<br>Count of 10 NOS vs 100 KG balance yields -90 kg variance adjustment! |
| **Opening Balance Baseline** | **NO** | None | **NO** in `/preview` (`opening_balance_service.py:57-61`). | **NO** in `/post` (`opening_balance_service.py:142-157`). | `test_opening_balances.py`<br>Checks duplicate codes, dates; zero UOM check. | **HIGH (BALANCE CONTAMINATION)**<br>Initial baseline cutover can be established in non-base UOMs. |

---

## 3. Detailed Workflow Gap Analysis

### 3.1 Material Issue Slip Gap (`backend/app/services/issue_service.py`)
- **Vulnerability:** When a Stores operator drafts an issue slip via `create_material_issue`, lines are inspected in lines 60–87:
  ```python
  item = db.get(MaterialItem, line.material_item_id)
  uom = db.get(UOM, line.uom_id)
  qty_result = validate_and_flag_quantity(line.quantity, uom, item.category, item.name)
  ```
  The validator verifies that `line.quantity` conforms to the decimal precision of `uom`, but **never checks whether `line.uom_id == item.base_uom_id`**.
- **Ledger Impact:** In `ledger_service.py:254-260`, the negative stock validation checks:
  ```python
  avail = available_by_item[item_id] # Calculated in base UOM
  if avail < line.quantity:          # Compared against line UOM!
  ```
  If an operator issues 5 `BAGS` (where 1 bag = 50 kg) of Foundry Sand whose base UOM is `KG` and stock is 100 kg, the system compares $100 < 5$ (False), allows the issue, and deducts only **5 units** instead of **250 kg**, leaving physical stock completely decoupled from ledger truth.

---

### 3.2 Physical Stock Audit Gap (`backend/app/services/physical_audit_service.py`)
- **Vulnerability:** In lines 62–65:
  ```python
  sys_qty, _, _, _ = get_material_stock_balance(db, line.material_item_id, as_of_date=data.audit_date)
  variance = line.physical_quantity - sys_qty
  ```
  `sys_qty` is the sum of ledger deltas in the item's base UOM (e.g. `KG`). If the physical auditor enters `line.physical_quantity` as 2 `PALLETS` (with `uom_id` pointing to `PALLETS`), the code performs raw scalar subtraction:
  $$\text{Variance} = 2 - 500 = -498$$
  When approved, `post_audit_adjustment_to_ledger` posts a stock adjustment of **-498** to the ledger. This creates massive phantom inventory losses or gains, destroying balance sheet reliability.

---

### 3.3 Opening Balance Baseline Gap (`backend/app/services/opening_balance_service.py`)
- **Vulnerability:** In `preview_opening_balances` (lines 56–62):
  ```python
  if uom and item:
      qty_res = validate_and_flag_quantity(row.quantity, uom, item.category, item.name)
  ```
  The baseline service checks if the item code exists and UOM exists, but does not enforce that the opening baseline matches the catalog base UOM.
- **Ledger Impact:** An opening balance row could establish an item's opening stock in `TONS` while all downstream inward receipts occur in `KG`. Because `get_material_stock_balance` computes $\sum \Delta Q$ without UOM conversion, moving WAC calculations are immediately corrupted on Day 1.

---

## 4. Part C — Excel GRN Preview Gap Analysis & Desired Behavior

### 4.1 Current Technical Discrepancy

```
[ Excel File with Mismatched UOM ]
           │
           ├───► POST /api/v1/excel/validate
           │          │
           │          ▼
           │     parse_and_validate_excel()
           │          │
           │          ├─► Item Code valid? ──YES
           │          ├─► UOM valid? ───────YES
           │          ├─► Base UOM Match? ──NOT CHECKED! ◄── [VULNERABILITY]
           │          │
           │          ▼
           │     Response: HTTP 200 OK
           │     { "is_valid": true, "errors": [] }  ──► [UI shows Green Checkmarks]
           │
           └───► POST /api/v1/excel/commit
                      │
                      ▼
                 commit_excel_import()
                      │
                      ▼
                 create_grn()  (AH-14 Enforcement)
                      │
                      └─► line.uom_id != item.base_uom_id? ──YES
                                │
                                ▼
                           HTTP 422 UNPROCESSABLE CONTENT ◄── [CRASH ON COMMIT]
```

#### Detailed Root Cause
In `backend/app/services/excel_import_service.py` (lines 250–289):
```python
# Lines 260-272: Resolves item and UOM independently
clean_item_code = str(item_code_val).strip().upper()
matched_item = items_by_code.get(clean_item_code)

clean_uom = str(uom_val).strip().upper()
matched_uom = uoms_by_code.get(clean_uom)

# Lines 280-288: Validates decimal precision only
qty_res = validate_and_flag_quantity(qty_dec, matched_uom, ...)
```
At no point does `parse_and_validate_excel` compare `matched_uom.id` against `matched_item.base_uom_id`.
As a result:
- The preview endpoint returns `row.is_valid = True`.
- `valid_rows_count` is incremented.
- The UI displays a valid import state and activates the "Commit Import" action.
- When clicked, `create_grn` in `grn_service.py:82-88` executes:
  ```python
  if line.uom_id != item.base_uom_id:
      raise HTTPException(status_code=422, detail=f"Line {idx}: UOM '{uom.code}' does not match item base UOM '{base_code}'...")
  ```
- The transaction aborts with an unhandled exception modal on the user interface.

---

### 4.2 Desired Preview Specification (For Phase 2B-2S Implementation)

When the user uploads an Excel spreadsheet containing a mismatched UOM, the preview endpoint (`POST /api/v1/excel/validate`) must:
1. Detect the discrepancy during line-item inspection.
2. Mark `is_valid = False` for the affected row.
3. Append a clear, actionable error message to `row.errors`.
4. Decrement `valid_rows_count`, increment `error_rows_count`, and set `can_commit = False`.

#### Recommended Specification Code (To be implemented in Phase 2B-2S):
```python
# Common Line Validation: Base UOM Compatibility (AH-14 Alignment)
if matched_item and matched_uom:
    if matched_uom.id != matched_item.base_uom_id:
        base_uom_obj = db.get(UOM, matched_item.base_uom_id)
        base_code = base_uom_obj.code if base_uom_obj else f"ID {matched_item.base_uom_id}"
        row_errors.append(
            f"UOM '{matched_uom.code}' does not match item base UOM '{base_code}'. "
            f"All transactions for '{matched_item.item_code}' must use '{base_code}'."
        )
```

#### Expected Preview Response Payload:
```json
{
  "total_rows": 1,
  "valid_rows_count": 0,
  "error_rows_count": 1,
  "can_commit": false,
  "findings": [
    {
      "row_number": 2,
      "item_code": "FDY-RM-001",
      "item_name": "Foundry Pig Iron Grade 1",
      "uom_code": "NOS",
      "quantity": "50.00",
      "is_valid": false,
      "errors": [
        "UOM 'NOS' does not match item base UOM 'KG'. All transactions for 'FDY-RM-001' must use 'KG'."
      ],
      "warnings": []
    }
  ]
}
```

---

### 4.3 Recommended Test Cases for Phase 2B-2S

When remediation is implemented in the subsequent phase, the following test cases must be added to `backend/tests/test_excel_import.py`:

| Test Function Name | Import Type | Input Condition | Expected `/validate` Result | Expected `/commit` Result |
|:---|:---:|:---|:---|:---|
| `test_excel_grn_preview_flags_mismatched_uom` | GRN | Row has `Item: FDY-RM-001` (Base: `KG`) and `UOM: NOS` | HTTP 200, `is_valid=False`, `can_commit=False`, error details base UOM | HTTP 422 if forced |
| `test_excel_issue_preview_flags_mismatched_uom` | ISSUE | Row has `Item: FDY-RM-001` (Base: `KG`) and `UOM: BAG` | HTTP 200, `is_valid=False`, `can_commit=False`, error details base UOM | Blocked from commit |
| `test_excel_waste_preview_flags_mismatched_uom` | WASTE | Row has `Item: FDY-RM-001` (Base: `KG`) and `UOM: NOS` | HTTP 200, `is_valid=False`, `can_commit=False`, error details base UOM | Blocked from commit |
| `test_excel_preview_allows_matching_base_uom` | GRN | Row has `Item: FDY-RM-001` and `UOM: KG` | HTTP 200, `is_valid=True`, `can_commit=True`, zero errors | HTTP 200 Commit succeeds |

---

## 5. Strategic Remediation Roadmap (Phase 2B-2S & Phase 2B-3)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                          UOM REMEDIATION IMPLEMENTATION PLAN                           │
├──────────────────────────┬─────────────────────────────┬───────────────────────────────┤
│    PHASE 2B-2S (IMMEDIATE)│     PHASE 2B-3 (SPRINT 2)   │     PHASE 3 (LONG TERM)       │
├──────────────────────────┼─────────────────────────────┼───────────────────────────────┤
│ • Fix Excel Preview      │ • Add Base UOM check to:    │ • Implement multi-UOM         │
│   validation in          │   - issue_service.py        │   conversion engine with      │
│   excel_import_service   │   - waste_service.py        │   approved density factors    │
│ • Align error messages   │   - physical_audit_service  │ • Add dual-unit tracking      │
│ • Add 4 regression tests │   - opening_balance_service │   (e.g. Catch Weight:         │
│                          │ • Add pre-ledger barriers   │   Bags + KG) for foundry.     │
└──────────────────────────┴─────────────────────────────┴───────────────────────────────┘
```

---
*Matrix compiled and certified by Senior ERP Auditor & Lead QA Engineer.*  
*Repository State: Strictly Read-Only Audit (Zero code or test modifications).*
