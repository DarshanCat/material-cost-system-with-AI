# VSPL MMS — PHASE 2B-2O: FINAL STATIC SECURITY & CODE QUALITY AUDIT REPORT

**Worktree Path:** `C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77`  
**Git Branch:** `claude/material-management-impl-e89b77` (HEAD: `75eaca1`)  
**Execution Timestamp:** 2026-11-09T15:35:00+05:30  
**Phase:** Phase 2B-2O (Final Static Security & Code Quality Audit)  
**Audit Role:** Senior ERP Auditor, Financial Systems Architect, Lead QA & Security Engineer  
**Audit Methodology:** Read-Only Static Source Code, Schema, Architecture & Security Inspection  
**Audit Determination:** **NOT READY**  

---

## 1. Executive Summary

This comprehensive static audit evaluates the software architecture, role-based access controls (RBAC), data integrity safeguards, costing algorithms, migration graph consistency, and API contracts within the active worktree (`claude/material-management-impl-e89b77`) following the successful test isolation implementation in Phase 2B-2N.

### Key Audit Findings:
1. **Test Isolation Success (Phase 2B-2M/2N):** Test database isolation is **100% verified** (`isolation_guard.py` enforces in-memory SQLite and `127.0.0.1:55432/vspl_mm_test`, blocking Supabase and non-test hosts without leaking credentials). The full backend test suite executes cleanly (914 passed, 0 failed, 15 skipped).
2. **High-Severity Security / RBAC Conflict (AH-13):** `backend/app/core/security.py:180` assigns `set(Permission)` (all permissions) to `UserRole.ADMIN`. This gives the Administrator role write and approval powers over GRNs, material issues, item requests, scrap returns, and ledger reversals, directly violating the principle of least privilege, internal controls doctrine, and the user-facing notice in `SignInModal.tsx`.
3. **High-Severity Data Integrity Vulnerability (AH-14):** `backend/app/services/grn_service.py:70-85` validates that a line UOM exists, but **fails to verify compatibility with the item's base UOM** (`line.uom_id == item.base_uom_id`). `ledger_service.py:175-185` subsequently writes `_line.uom_id` into `stock_ledger_entries`, allowing non-base quantities (e.g. `NOS`) to be directly added to `KG` stock balances, causing silent balance and valuation corruption.
4. **Validation & API Contract Gaps (AH-15 & AH-16):**
   - Future dates (e.g. `receipt_date: 2099-01-01`) are accepted without an upper bound, starting erroneous future document number sequences.
   - Extreme numeric quantities exceeding database column bounds ($10^{15} > \text{Numeric}(15, 4)$) trigger unhandled database exceptions resulting in unformatted HTTP 500 errors rather than clean HTTP 422 responses.
5. **Costing Status & Model Type Inconsistency:** The costing engine in `costing_service.py` and `heat_calculations.py` evaluates domain states `FINAL`, `PROVISIONAL`, `INCOMPLETE`, and `PROVISIONAL_HISTORICAL`, but the SQLAlchemy enum `HeatCostStatus` in `models/costing.py:59` still lists only legacy statuses (`COMPLETE`, `PARTIAL_COST`, etc.), creating raw-string type mismatches.
6. **Outstanding Governance Prerequisite:** All six core accounting policies (`FIN-DEC-01` through `FIN-DEC-06`) remain in status `PENDING_SIGN_OFF` with blank signatures, and UAT participant appointments remain unassigned.

---

## 2. Comprehensive Findings Register

| Finding ID | Severity | Status | Category | Exact File & Line References | Impact Summary | Business Approval Req.? |
|:---:|:---:|:---:|:---:|---|---|:---:|
| **AH-08** | Medium | Partially Resolved | Security / Isolation | `backend/tests/isolation_guard.py:95-116`<br>`backend/app/core/auth.py:125-140` | Test isolation guard is fully resolved with URL parsing; however, backend application startup in `auth.py` lacks an equivalent URL validator for runtime. | No |
| **AH-13** | **High** | **Open** | Security / RBAC | `backend/app/core/security.py:180`<br>`frontend/src/components/SignInModal.tsx:30-45` | `UserRole.ADMIN` holds `set(Permission)`, granting full operational creation and approval authority. Contradicts least-privilege policy and UI disclaimers. | **Yes** (Management) |
| **AH-14** | **High** | **Open** | Data Integrity | `backend/app/services/grn_service.py:70-85`<br>`backend/app/services/ledger_service.py:175-185`<br>`backend/app/schemas/grn.py:15-30` | GRN line creation and ledger posting accept any valid UOM without verifying match with `item.base_uom_id`. Results in mixed-UOM ledger corruption. | No (Defect) |
| **AH-15** | Medium | **Open** | Validation | `backend/app/schemas/grn.py:45-55`<br>`backend/app/services/grn_service.py:65-75` | No upper bound on `receipt_date`. Receipts dated in the distant future (e.g. 2099-01-01) are accepted and generate future document numbering series. | No (Defect) |
| **AH-16** | Medium | **Open** | API Robustness | `backend/app/schemas/grn.py:17`<br>`backend/app/main.py:40-70` | Extreme quantities ($10^{15}$) exceed `Numeric(15, 4)` database column precision, triggering unhandled DB exceptions and returning HTTP 500 instead of 422. | No (Defect) |
| **AH-17** | Medium | **Open** | Schema / Migrations | `backend/migrations/versions/`<br>`backend/app/services/item_request_service.py:50-75` | Worktree migration versions stop at `007_opening_val_versioning`. Sequential item code generation uses `LIKE` queries rather than transactional registry sequences. | **Yes** (Migration Policy) |
| **SEC-01** | Medium | **Open** | Security / SoD | `backend/app/services/vendor_service.py:20-60`<br>`frontend/src/components/VendorMasterView.tsx:50-65` | Vendor creation and updates are direct writes without maker-checker approval. UI displays vendor management to Stores and Management, who receive backend 403s. | No |
| **DAT-01** | Medium | **Open** | Costing / Schema | `backend/app/models/costing.py:55-65`<br>`backend/app/services/costing_service.py:890-910` | `HeatCostStatus` enum in SQLAlchemy model does not include new statuses (`FINAL`, `PROVISIONAL`, `INCOMPLETE`, `PROVISIONAL_HISTORICAL`), relying on raw strings. | **Yes** (FIN-DEC-06) |
| **GOV-01** | **Critical** | **Open** | Governance | `docs/reports/external_review/FIN_DEC_01.md` to `06`<br>`PHASE_2B2K_BLOCKER_TRACKER.md` | Formal physical signatures on Decisions FIN-DEC-01 through FIN-DEC-06 remain unexecuted (`PENDING_SIGN_OFF`). UAT participants remain unappointed. | **Yes** (Executive) |

---

## 3. Deep-Dive Evidentiary Analysis

### 3.1 Finding AH-08: Database Target Validation & URL Parsing
- **Directly Verified Code Facts:**
  - `backend/tests/isolation_guard.py` (applied in Phase 2B-2M) uses `make_url()` from SQLAlchemy to parse connection strings. It explicitly checks `(url.host, url.port, url.database) == ("127.0.0.1", 55432, "vspl_mm_test")` for PostgreSQL and allows only in-memory SQLite. Credentials are never leaked in error messages.
  - In `backend/app/core/auth.py`, `validate_security_configuration()` only validates `AUTH_PROVIDER` and `SECRET_KEY`. It does **not** validate `DATABASE_URL` at application startup in this worktree.
- **Audit Assessment:** The test suite is strictly protected against accidental database connections. However, the application server startup lacks defense-in-depth URL parsing.
- **Recommended Remediation:** Add a URL parsing check in `validate_security_configuration()` using `make_url()` to reject remote/production hosts when `ENVIRONMENT in ("test", "uat", "development")`.

---

### 3.2 Finding AH-13: Admin Role Permissions & Maker-Checker Separation
- **Directly Verified Code Facts:**
  - In `backend/app/core/security.py` line 180:
    ```python
    UserRole.ADMIN: set(Permission),  # All permissions
    ```
  - This grants the Admin role 48 distinct permissions, including:
    - Master Data: `ITEM_CREATE`, `ITEM_APPROVE`, `ITEM_UPDATE`, `VENDOR_MANAGE`
    - Inward Receipts: `RECEIPT_CREATE`, `RECEIPT_APPROVE`
    - Material Issues: `ISSUE_CREATE`, `ISSUE_APPROVE`
    - Ledger Controls: `LEDGER_REVERSE`, `STOCK_ADJUST`, `STOCK_AUDIT_APPROVE`
    - Foundry & Costing: `HEAT_LOG_CREATE`, `HEAT_EXCEPTION_RESOLVE`, `COSTING_CALCULATE`
  - In `frontend/src/components/SignInModal.tsx` lines 35–42:
    ```typescript
    role: UserRole.ADMIN,
    description: "System administration and audit inspection.",
    canCreate: [],
    canApprove: [],
    ```
- **Audit Assessment:** The code directly contradicts the user documentation and internal controls doctrine. An administrative user can bypass maker-checker segregation by directly creating and approving operational vouchers.
- **Recommended Remediation:** Restrict `UserRole.ADMIN` to administrative and audit-only permissions:
  `{Permission.USER_MANAGE, Permission.AUDIT_READ, Permission.ITEM_READ, Permission.VENDOR_READ, Permission.RECEIPT_READ, Permission.ISSUE_READ, Permission.LEDGER_READ, Permission.HEAT_LOG_READ, Permission.COSTING_READ, Permission.DEPARTMENT_READ, Permission.UOM_READ}`.

---

### 3.3 Finding AH-14: GRN Item / UOM Compatibility Validation
- **Directly Verified Code Facts:**
  - In `backend/app/services/grn_service.py` lines 70–85:
    ```python
    item = db.get(MaterialItem, line.material_item_id)
    uom = db.get(UOM, line.uom_id)
    qty_result = validate_and_flag_quantity(line.quantity, uom, item.category, item.name)
    ```
    The service retrieves both `item` and `uom`, but **never asserts `line.uom_id == item.base_uom_id`**.
  - In `backend/app/services/ledger_service.py` lines 175–185:
    ```python
    entry = StockLedgerEntry(
        material_item_id=_line.material_item_id,
        uom_id=_line.uom_id,
        quantity_delta=abs(_line.quantity),
        ...
    )
    ```
  - In `ledger_service.py`, `get_material_stock_balance(db, item_id)` executes:
    ```sql
    SELECT COALESCE(SUM(quantity_delta), 0) FROM stock_ledger_entries WHERE material_item_id = :id;
    ```
- **Audit Assessment:** If an item's base UOM is Kilograms (KG) and a GRN line is entered in Numbers (NOS), the system accepts the line, posts the NOS quantity to the ledger, and sums it directly into the KG balance. This directly contaminates inventory valuation and violates statutory inventory reporting under CARO 2020.
- **Recommended Remediation:** Add mandatory UOM compatibility validation in `grn_service.py`:
  ```python
  if line.uom_id != item.base_uom_id:
      raise HTTPException(
          status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
          detail=f"Line {idx}: UOM '{uom.code}' does not match item base UOM '{item.base_uom.code}'. Mixed UOM posting is prohibited.",
      )
  ```

---

### 3.4 Finding AH-15: Future-Dated Receipt Validation
- **Directly Verified Code Facts:**
  - `backend/app/schemas/grn.py:45` defines `receipt_date: date` without validators.
  - `backend/app/services/grn_service.py` accepts any valid ISO date.
  - `backend/app/services/document_number_service.py:206` formats document numbers as `GRN-YYYYMMDD-XXXX`.
- **Audit Assessment:** A GRN receipt dated `2099-01-01` is accepted, generating `GRN-20990101-0001`. The ledger entry is posted with transaction date `2099-01-01`, making the stock invisible to standard as-of-date stock queries and corrupting chronological WAC calculations.
- **Recommended Remediation:** Add a schema validator in `GRNCreate`:
  ```python
  @field_validator("receipt_date")
  def validate_receipt_date(cls, v: date) -> date:
      today = date.today()
      if v > today:
          raise ValueError(f"Receipt date {v} cannot be in the future (current date: {today}).")
      if v < date(2026, 10, 12):
          raise ValueError(f"Receipt date {v} cannot precede system cutover date 2026-10-12.")
      return v
  ```

---

### 3.5 Finding AH-16: Extreme Quantity Handling and Error Format
- **Directly Verified Code Facts:**
  - In `backend/app/schemas/grn.py:17`: `quantity: Decimal = Field(..., gt=0)` lacks an upper bound.
  - Database table `grn_line_items.quantity` is typed as `Numeric(15, 4)`.
  - A quantity of $10^{15}$ exceeds the 11 integer digits supported by `Numeric(15, 4)`, causing PostgreSQL to throw `NumericValueOutOfRange`.
  - In `backend/app/main.py`, there is no global exception handler for `DataError` or `ProgrammingError`, resulting in a raw HTTP 500 Internal Server Error.
- **Audit Assessment:** API clients receive a 500 error that gives no actionable feedback and masks application health.
- **Recommended Remediation:** Enforce `Field(..., gt=0, le=Decimal("999999999.9999"))` in Pydantic schemas, and add a global SQLAlchemy exception handler mapping database numeric errors to HTTP 422.

---

### 3.6 Finding AH-17 & Migration Graph Status
- **Directly Verified Code Facts:**
  - `backend/migrations/versions/` contains migrations `001` through `007_opening_val_versioning.py`.
  - Proposed migrations `008_item_code_registry.py` through `012_heat_liquid_heel.py` exist in the primary checkout's `proposed/` directory, but have **not** been incorporated into this worktree's `migrations/versions/`.
  - `backend/app/services/item_request_service.py:50-75` generates item codes using dynamic `SELECT LIKE` queries on `material_items` instead of using a dedicated sequence table.
- **Audit Assessment:** The current code in this worktree operates safely against schema revision 007 for item code generation, but lacks concurrency locking (two simultaneous approvals could collide on the same serial). However, the lack of migrations 008–012 means advanced liquid heel columns are not present in the database schema.
- **Recommended Remediation:** Formalize the migration promotion process from `proposed/` to `versions/` under a documented Alembic linear sequence (`008` through `012`) prior to production deployment.

---

### 3.7 Finding DAT-01: Costing Status Model Inconsistency
- **Directly Verified Code Facts:**
  - `backend/app/models/costing.py:59` defines:
    ```python
    class HeatCostStatus(str, enum.Enum):
        COMPLETE = "COMPLETE"
        PARTIAL_COST = "PARTIAL_COST"
        DENOMINATOR_UNAVAILABLE = "DENOMINATOR_UNAVAILABLE"
        INSUFFICIENT_COST_DATA = "INSUFFICIENT_COST_DATA"
    ```
  - `backend/app/services/heat_calculations.py` and `costing_service.py:900` evaluate and assign statuses:
    `FINAL`, `PROVISIONAL`, `INCOMPLETE`, `PROVISIONAL_HISTORICAL`.
- **Audit Assessment:** The application assigns raw string values that are not members of the `HeatCostStatus` enum. This breaks ORM type safety and prevents database-level check constraints from enforcing valid domain states.
- **Recommended Remediation:** Update `HeatCostStatus` enum in `models/costing.py` and Alembic models to include the authoritative domain states once FIN-DEC-06 is formally signed by management.

---

### 3.8 Finding GOV-01: Outstanding Business Policy Approvals
- **Directly Verified Code Facts:**
  - As audited in Phase 2B-2L, all six policy decision sheets (`FIN_DEC_01.md` through `FIN_DEC_06.md`) and the master executive package in `docs/reports/external_review/` have blank signature blocks and unchecked `APPROVE` boxes.
  - The participant appointment register (`PHASE_2B2K_UAT_PARTICIPANT_APPOINTMENT_REGISTER.md`) has no named employees or employee IDs.
- **Audit Assessment:** In accordance with CARO 2020 Clause 3(ii) and Section 134(5)(e) of the Companies Act 2013, software implementation cannot substitute for corporate governance. Testing against unratified policies is legally and financially invalid.
- **Recommended Remediation:** Company leadership must execute physical signatures on Sheets FIN-DEC-01 through 06 and formally appoint UAT testing staff.

---

## 4. Separation of Audit Findings

### 4.1 Directly Verified Code Facts
- In `backend/tests/conftest.py`, `DATABASE_URL` is forced to `sqlite:///:memory:` before app import.
- In `backend/tests/isolation_guard.py`, URL host/port/database are parsed and validated against strict whitelists.
- In `backend/app/core/security.py:180`, `UserRole.ADMIN` is assigned `set(Permission)`.
- In `backend/app/services/grn_service.py:70-85`, no check exists comparing `line.uom_id` with `item.base_uom_id`.
- In `backend/app/schemas/grn.py:45`, `receipt_date` has no future-date upper bound.
- In `backend/app/schemas/grn.py:17`, `quantity` has no maximum digits / upper bound.
- In `backend/app/models/costing.py:59`, `HeatCostStatus` omits `FINAL`, `PROVISIONAL`, `INCOMPLETE`, and `PROVISIONAL_HISTORICAL`.
- In `docs/reports/external_review/`, all 6 decision sheets remain unexecuted.

### 4.2 Test Evidence
- The test suite in the dedicated worktree environment passed **914 tests**, failed **0**, and skipped **15** in 65.70s.
- All 16 isolation tests passed, including credential sanitization and subprocess isolation.
- Zero tests connected to external or live databases.

### 4.3 Inferences
- An approved GRN line with `NOS` on a `KG` item will contaminate the physical stock ledger and distort subsequent WAC calculations.
- An approved GRN with a future date will cause inventory to be excluded from current as-of-date valuation reports.

### 4.4 Items Requiring Database or Operational UAT Verification
- Verification that database triggers on `stock_ledger_entries` prevent updates and deletes.
- Verification that migration scripts 008 through 012 execute transactionally without data truncation.
- Operational verification that shop-floor operators execute maker-checker dual controls without collusion.

---

## 5. Recommended Remediation Order

To prepare the codebase for controlled operational UAT:

```mermaid
flowchart TD
    Step1["Step 1: Remediate AH-14 (Enforce line.uom_id == item.base_uom_id)"]
    Step2["Step 2: Remediate AH-13 (Restrict UserRole.ADMIN to Admin/Audit Permissions)"]
    Step3["Step 3: Remediate AH-15 & AH-16 (Add Schema Date & Quantity Validators)"]
    Step4["Step 4: Align Costing Status Enum (Update HeatCostStatus in models/costing.py)"]
    Step5["Step 5: Execute Physical Business Sign-Offs (FIN-DEC-01 to 06 & Appointments)"]
    Step6["Step 6: Authorize & Execute Controlled Operational UAT (Sandbox Port 5434)"]

    Step1 --> Step2 --> Step3 --> Step4 --> Step5 --> Step6
```

1. **Remediate AH-14 (P0 - Data Integrity):** Add strict UOM compatibility check in `grn_service.py`, `issue_service.py`, and `waste_service.py`.
2. **Remediate AH-13 (P0 - Security & SoD):** Remove operational permissions from `UserRole.ADMIN` in `app/core/security.py`, aligning with internal controls and `SignInModal.tsx`.
3. **Remediate AH-15 & AH-16 (P1 - API Validation):** Add Pydantic field validators for `receipt_date <= date.today()` and `quantity <= 999999999.9999`.
4. **Remediate DAT-01 (P1 - Costing Model Alignment):** Update `HeatCostStatus` enum to include `FINAL`, `PROVISIONAL`, `INCOMPLETE`, and `PROVISIONAL_HISTORICAL`.
5. **Execute Governance Approvals (P0 - Statutory Prerequisite):** Corporate leadership executes Sheets FIN-DEC-01 through 06 and signs the participant appointment register.

---

## 6. Final Audit Determination

In accordance with professional ERP auditing ethics and internal financial control standards under CARO 2020:

# **AUDIT DETERMINATION: NOT READY**

### Rationale:
Controlled operational User Acceptance Testing cannot be recommended at this time due to:
1. **Critical Statutory Blocker:** Business policy decisions FIN-DEC-01 through FIN-DEC-06 remain unapproved (`PENDING_SIGN_OFF`).
2. **High-Severity Data Integrity Defect (AH-14):** Mixed-UOM GRN entry allows corrupting physical inventory ledgers and WAC calculations.
3. **High-Severity RBAC Defect (AH-13):** Admin role holds unrestricted operational permissions, breaking maker-checker separation of duties.

Once remediation steps 1 through 5 are completed and verified, the application will be eligible for transition to **`READY FOR CONTROLLED UAT`**.
