# VSPL MMS — Business & Security Governance Decision Paper
## Opening Balance Permission Model: System Initialization vs. Management Certification

**Document ID:** `DEC-GOV-2B2R-01`  
**System:** Vijay Spheroidals Pvt. Ltd. — Material Management & Costing System (VSPL MMS)  
**Governing Standards:** Companies Act 2013 (Section 134(5)), CARO 2020 (Clause 3(ii)), ICFR  
**Audit Stage:** Phase 2B-2R  
**Status:** `PENDING_MANAGEMENT_APPROVAL`  
**Target Repository Branch:** `claude/material-management-impl-e89b77`  
**Active Worktree:** `C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77`  
**Artifact Path:** `docs/reports/phase_2b2r/OPENING_BALANCE_PERMISSION_DECISION_PAPER.md`

---

## 1. Executive Context & Problem Statement

During the **Phase 2B-2O** static code audit and subsequent **Phase 2B-2P / Phase 2B-2Q** independent reviews, a governance discrepancy was identified regarding which role possesses the authority to post initial stock baselines to the immutable `stock_ledger_entries` table via:
$$\text{POST } \texttt{/api/v1/opening-balances/post}$$

### Current Technical State
- In `backend/app/core/security.py` (lines 180–197), `Permission.OPENING_BALANCE_POST` is assigned exclusively to `UserRole.ADMIN`.
- `UserRole.MANAGEMENT` does **not** possess `Permission.OPENING_BALANCE_POST`.
- Calling `POST /api/v1/opening-balances/post` as `Management` returns **HTTP 403 Forbidden**.
- Automated test suites (`backend/tests/test_security_routes.py:369-372` and `backend/tests/test_p0_remediation.py:270-285`) strictly validate and enforce this configuration.

### Documented Policy Divergence
1. **Technical Contract (`docs/security/AUTHENTICATION_INTEGRATION.md:23`):**  
   Designates opening balance posting as `"Admin only (baseline initialization)"`. Line 30 explicitly notes:  
   > *"Decisions needed before Phase 2B: confirm or change this matrix; whether Management may post opening balances..."*
2. **Business Governance & Operational Work Instructions (`docs/WORK_INSTRUCTION_PROJECT_FLOW.md:125` & `FIN-DEC-06`):**  
   - Formula F-10 specifies: $\text{Val}_{\text{opening}} = Q_{\text{certified}} \times R_{\text{approved}}$, mandating a *"management-certified physical stock count as of 12 October 2026."*
   - Work Instruction Section 7 (RACI Matrix) defines the Plant Head / Management as Accountable (**A**) for inventory valuation and ledger baselines, while Stores is Responsible (**R**). IT/Admin is not recognized as an authorized financial signatory.
   - Policy `FIN-DEC-06` requires physical certification signed by the Head of Stores, Internal Auditor, Cost Accountant, and Managing Director / Plant Head.

This decision paper provides a rigorous comparative analysis of three architectural options to allow executive management and the audit committee to formally resolve this assignment.

---

## 2. Comparative Options Analysis

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        OPENING BALANCE POSTING ARCHITECTURES                           │
├───────────────────────────────┬───────────────────────────────┬────────────────────────┤
│           OPTION 1            │           OPTION 2            │        OPTION 3        │
│          Admin-Only           │        Management-Only        │     Maker-Checker      │
├───────────────────────────────┼───────────────────────────────┼────────────────────────┤
│  • IT-driven cutover          │  • Executive ownership        │  • Dual-custody SoD    │
│  • Single-key posting         │  • Single-key posting         │  • Draft by Stores/Fin │
│  • High SoD violation risk    │  • Technical friction         │  • Certify by Mgmt     │
│  • Inconsistent with CARO     │  • Aligns with RACI           │  • Gold Standard ICFR  │
└───────────────────────────────┴───────────────────────────────┴────────────────────────┘
```

---

### Option 1: Admin-Only Posting (Technical Cutover Model)

#### Architectural Description
`UserRole.ADMIN` retains `Permission.OPENING_BALANCE_POST`. The IT Administrator imports the certified opening balance sheet and directly posts it to the append-only stock ledger during scheduled cutover downtime. Management and Stores remain read-only viewers.

#### 1. Permission Requirements
- `backend/app/core/security.py`:
  - `UserRole.ADMIN`: Retains `Permission.OPENING_BALANCE_POST`.
  - `UserRole.MANAGEMENT`: Retains read-only permission (`Permission.COSTING_READ`).
- Endpoints impacted:
  - `GET /api/v1/opening-balances/template` -> `ADMIN`
  - `POST /api/v1/opening-balances/preview` -> `ADMIN`
  - `POST /api/v1/opening-balances/post` -> `ADMIN`
- Zero code modifications required (current state preserved).

#### 2. Separation-of-Duties (SoD) Implications
- **Severe Deficit:** Violates the foundational accounting principle that system administrators must not execute financial or material balance sheet transactions.
- **Audit Risk:** Under CARO 2020 Clause 3(ii), statutory auditors require assurance that physical inventory records are maintained by operating custodians and certified by plant executives, not created by technical database administrators.
- **Single-Point of Failure:** A single compromised or misconfigured administrative credential can write arbitrary baseline balances across all material items.

#### 3. Audit Trail & Attribution Requirements
- The ledger record attribute `posted_by` records the Admin's `user_id`.
- The system must require an external documentary audit link: `reference_number` (e.g. `audit_reference="MGMT-SIGN-OFF-20261012"`).
- Physical wet-ink sign-off sheets must be preserved outside the database in audit binders to substantiate why an IT login posted statutory assets.

#### 4. Operational Impact & Risks
- **Operational Advantage:** High execution speed during cutover. IT can script or bulk-execute the 12 October 2026 baseline without waiting for executive portal interaction.
- **Critical Risk:** Admin could inadvertently or intentionally modify inventory quantities without management concurrence, corrupting the 43-ledger entry historical invariant (revision `007_opening_val_versioning`).

---

### Option 2: Management-Only Posting (Direct Executive Ownership)

#### Architectural Description
`Permission.OPENING_BALANCE_POST` is stripped from `UserRole.ADMIN` and assigned exclusively to `UserRole.MANAGEMENT`. The Plant Head or Managing Director personally uploads and executes the opening balance cutover.

#### 1. Permission Requirements
- `backend/app/core/security.py`:
  - `UserRole.ADMIN`: Stripped of `Permission.OPENING_BALANCE_POST`. Admin becomes 100% administrative (users, logs) and read-only.
  - `UserRole.MANAGEMENT`: Granted `Permission.OPENING_BALANCE_POST`.
- Test suite changes:
  - Update `backend/tests/test_security_routes.py` and `test_p0_remediation.py` to assert that `Management` returns HTTP 200/201 on `/opening-balances/*` and `Admin` returns HTTP 403 Forbidden.

#### 2. Separation-of-Duties (SoD) Implications
- **Improved Alignment:** Directly satisfies the RACI matrix in `WORK_INSTRUCTION_PROJECT_FLOW.md:168`, where the Plant Head is Accountable (**A**) for valuation baselines.
- **Limitation:** Lacks internal operational maker-checker segregation. A single executive user prepares, validates, and posts the baseline without an independent technical or physical custodian review.

#### 3. Audit Trail & Attribution Requirements
- `posted_by` captures the specific Management executive's `user_id`.
- Immutable ledger entries are tied directly to an executive officer under Section 134(5) of the Companies Act 2013.

#### 4. Operational Impact & Risks
- **Operational Risk:** Executive officers may lack the familiarity or technical comfort to navigate template formatting, handle Excel column parsing errors, or interpret preview validation warnings.
- **Cutover Friction:** If executive sign-in credentials fail or multi-factor authentication delays occur during live cutover, the entire plant go-live is halted.

---

### Option 3: Maker-Checker Model (Authorized Stores/Finance Maker, Management Approver)

#### Architectural Description
Adopts standard banking and enterprise ERP internal controls:
1. **Maker (Draft & Validate):** An authorized Stores Supervisor or Plant Cost Accountant uploads the physical count spreadsheet, executes `/preview`, resolves master data mismatches, and submits a pending opening balance batch (`status = SUBMITTED`).
2. **Checker (Certify & Post):** The Plant Head / Managing Director (`Management` role) reviews the pre-computed valuation summary and clicks "Approve & Post Baseline". The system atomically writes the entries to `stock_ledger_entries`.

#### 1. Permission Requirements
- Decompose `Permission.OPENING_BALANCE_POST` into two discrete granular permissions:
  1. `Permission.OPENING_BALANCE_CREATE` (Maker):
     - Assigned to: `UserRole.STORES` and `UserRole.PURCHASE` (or dedicated Finance role).
     - Authorizes: Template download, file parsing, `/preview`, and batch staging.
  2. `Permission.OPENING_BALANCE_APPROVE` (Checker):
     - Assigned to: `UserRole.MANAGEMENT` exclusively.
     - Authorizes: Final ledger write via `/post`.
  3. `UserRole.ADMIN`: Retains zero posting or approval permissions (read-only audit access).

#### 2. Separation-of-Duties (SoD) Implications
- **Gold Standard ICFR Compliance:** Achieves flawless segregation of duties. The custodian who counts and enters the physical stock cannot unilaterally post it; the executive who approves the financial impact cannot falsify the count sheet without collusion.
- **Statutory Audit Defense:** Fully compliant with CARO 2020 Clause 3(ii) and ICAI Guidance Note on Audit of Internal Financial Controls Over Financial Reporting.

#### 3. Audit Trail & Attribution Requirements
- Dual attribution captured in the ledger or opening balance batch record:
  - `created_by` / `submitted_by`: ID of the operational maker (Stores/Finance).
  - `approved_by` / `posted_by`: ID of the certifying executive (Plant Head/Management).
  - Timestamp of drafting and timestamp of approval recorded independently.

#### 4. Operational Impact & Risks
- **Operational Advantage:** Smooth operational flow. Ground-level inventory clerks resolve missing item codes and UOM mismatches prior to executive review. Executives receive a clean, pre-validated summary.
- **Implementation Cost:** Requires minor schema enhancements (storing opening balance batches in a staging table before ledger write) or a two-step API contract. Cannot be implemented without minor backend service refactoring.

---

## 3. Comprehensive Decision Evaluation Matrix

| Evaluation Dimension | Option 1: Admin-Only (Current) | Option 2: Management-Only | Option 3: Maker-Checker Model |
|:---|:---:|:---:|:---:|
| **Compliance with CARO 2020 (Clause 3(ii))** | Non-Compliant (IT writes books) | Partially Compliant | **Fully Compliant (Best Practice)** |
| **Compliance with Companies Act 2013** | Questionable (Lack of officer tie) | Compliant (Officer signed) | **Fully Compliant (Dual-Key)** |
| **Segregation of Duties (SoD)** | **POOR** (Zero SoD) | **MODERATE** (Single-key) | **EXCELLENT** (Dual-custody) |
| **Alignment with Work Instruction RACI** | **CONFLICT** (Admin not in RACI) | **ALIGNED** (Plant Head = A) | **ALIGNED** (Stores = R, Mgmt = A) |
| **Protection Against Unauthorized Edits** | Low (Admin has root authority) | Medium (Single credential) | **High (Requires Collusion)** |
| **Operational Ease during Cutover** | Very High (Immediate IT run) | Moderate (Executive bottleneck) | **High (Delegated prep work)** |
| **Code / Schema Modification Impact** | **Zero** (Matches current code) | **Minimal** (Role mapping edit) | **Moderate** (Requires staging workflow) |

---

## 4. Operational Transition & Recommendation Pathway

To bridge immediate go-live needs with long-term internal controls, the following phased transition pathway is submitted for management consideration:

```
[ Immediate Cutover: Phase 2B ] ─────────────────────────► [ Long-Term Production: Phase 3 ]
       Option 2 (Management-Only)                               Option 3 (Maker-Checker)
 • Reassign OPENING_BALANCE_POST to Management            • Introduce Opening Balance Staging Table
 • Strip from Admin (Zero operational rights)           • Stores/Finance prepares draft
 • Require executive presence during cutover             • Plant Head signs off via Dual-Key Portal
```

---

## 5. Formal Governance Action & Sign-Off Block

### Current Determination
In accordance with strict audit safety protocols, **no code modifications or permission alterations have been made in this phase**.

The selection among Option 1, Option 2, and Option 3 is reserved exclusively for the Managing Director, Plant Head, and Finance Controller.

**FORMAL STATUS:** `PENDING_MANAGEMENT_APPROVAL`

---

### Executive Sign-Off Sheet

| Authority | Name | Designation | Decision Selection | Signature & Date |
|:---|:---|:---|:---:|:---|
| **Executive Authority** | ____________________ | Managing Director / Plant Head | [ ] Option 1<br>[ ] Option 2<br>[ ] Option 3 | ____________________<br>Date: ____/____/2026 |
| **Financial Authority** | ____________________ | Finance Controller / Cost Accountant | [ ] Option 1<br>[ ] Option 2<br>[ ] Option 3 | ____________________<br>Date: ____/____/2026 |
| **Audit & Compliance** | ____________________ | Lead Internal Auditor / QA Lead | [ ] Option 1<br>[ ] Option 2<br>[ ] Option 3 | ____________________<br>Date: ____/____/2026 |

---
*Decision paper prepared by Lead Internal Controls Reviewer & Financial Systems Architect.*
