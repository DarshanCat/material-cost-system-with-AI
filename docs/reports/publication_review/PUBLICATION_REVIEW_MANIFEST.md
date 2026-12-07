> **INTERNAL MANAGEMENT REVIEW ONLY — NOT APPROVED FOR EXTERNAL DISTRIBUTION**

# VSPL MMS — Publication Review & Exact Git Commit Manifest

**Repository Worktree:** `[REDACTED LOCAL WORKTREE PATH]`  
**Active Branch:** `claude/material-management-impl-e89b77` (`HEAD` `75eaca1c47cb6b80417bd954e94dc83da3f33ea6`)  
**Remote Baseline Referenced:** `origin/main` (`b68cda6e489298bcc7b0cf744f4ab53f5e8ebe0b` — do not assume unchanged without re-inspection at merge time)  
**Review Date:** 2026-11-11  
**Execution Status:** Planning & Redaction Complete (Zero Git staging, commits, pushes, fetches, merges, or code edits executed; no management approval, UAT authorization, or production readiness claimed)

---

## 1. Reconciliation of Worktree Files

| Category | Count | Source / Disposition |
| :--- | :---: | :--- |
| **Pre-Existing Modified Tracked Files (`M`)** | **17** | All `SAFE_TO_COMMIT` across Commits 1–3 |
| **Pre-Existing Untracked Files (`??`) — `SAFE_TO_COMMIT`** | **13** | 4 code/test files (Commits 1–3) + 9 canonical Phase 2B-2M..2B-2S reports (Commit 4) |
| **Pre-Existing Untracked Files (`??`) — `EXCLUDE`** | **10** | 7 root-level byte-for-byte duplicates + 3 obsolete/redundant `phase_2b2m` patch/proposed files |
| **Pre-Existing Untracked Files (`??`) — `NEEDS_APPROVAL`** | **25** | 1 root executive summary + 9 `application_health_check` + 7 `phase_2b2m` + 1 `phase_2b2o` + 7 `system_audit` |
| **Total Pre-Existing Uncommitted Files** | **65** | `17 + 13 + 10 + 25 = 65` (100% reconciled) |
| **New Publication-Review Drafts (`docs/reports/publication_review/`)** | **26** | 25 redacted drafts under `redacted/` + this manifest (`PUBLICATION_REVIEW_MANIFEST.md`) — **NOT in Commits 1–4**; excluded from commits |

---

## 2. Exact Four-Commit Staging Manifest (30 Pre-Existing Files Only)

### Commit 1 — Test Isolation (`4 files`)
| Exact Relative Path | Git Status | Commit | Classification | Dependency / Integration Concern |
| :--- | :---: | :---: | :--- | :--- |
| `backend/tests/conftest.py` | `M` | 1 | `SAFE_TO_COMMIT` | Forces in-memory SQLite before app import; verify compatibility if merged with future `origin/main` tests. |
| `backend/tests/isolation_guard.py` | `??` | 1 | `SAFE_TO_COMMIT` | Pure URL parser restricting test DB targets to `[REDACTED INFRASTRUCTURE DETAILS]`; zero dependencies on `origin/main`. |
| `backend/tests/test_isolation_guard.py` | `??` | 1 | `SAFE_TO_COMMIT` | Self-contained 16-test isolation verification suite. |
| `backend/tests/test_config.py` | `M` | 1 | `SAFE_TO_COMMIT` | Isolates default PostgreSQL URL assertion cleanly under `conftest.py` SQLite override. |

### Commit 2 — Security and UOM (`6 files`)
| Exact Relative Path | Git Status | Commit | Classification | Dependency / Integration Concern |
| :--- | :---: | :---: | :--- | :--- |
| `backend/app/core/security.py` | `M` | 2 | `SAFE_TO_COMMIT` | Implements AH-13 least-privilege Admin matrix. Note: `OPENING_BALANCE_POST` remains on Admin under `PENDING_MANAGEMENT_APPROVAL`; affects `origin/main` PO/GRN routes (`RECEIPT_CREATE`/`RECEIPT_APPROVE` now Stores/Management only). |
| `backend/app/services/grn_service.py` | `M` | 2 | `SAFE_TO_COMMIT` | Enforces `line.uom_id == item.base_uom_id` on GRN creation/submission/approval (AH-14). |
| `backend/app/services/ledger_service.py` | `M` | 2 | `SAFE_TO_COMMIT` | Enforces boundary UOM match before ledger insertion (AH-14 defense-in-depth). |
| `backend/app/services/excel_import_service.py` | `M` | 2 | `SAFE_TO_COMMIT` | Phase 2B-2S: rejects mismatched UOM during `/excel/validate` preview consistently with commit path. |
| `frontend/src/components/VendorMasterView.tsx` | `M` | 2 | `SAFE_TO_COMMIT` | Restricts vendor management controls to `'Purchase'` (`canManageVendors = currentRole === 'Purchase'`). **Merge conflict with `origin/main`:** preserve local Purchase-only restriction. |
| `frontend/src/components/SignInModal.tsx` | `??` | 2 | `SAFE_TO_COMMIT` | Preserves nullable `currentRole`, `import.meta.env.DEV` production guard, and Admin `canCreate: []`, `canApprove: []`. **Collides with `origin/main` tracked file:** local hardened version must supersede remote. |

### Commit 3 — Regression Tests (`11 files`)
| Exact Relative Path | Git Status | Commit | Classification | Dependency / Integration Concern |
| :--- | :---: | :---: | :--- | :--- |
| `backend/tests/test_p0_remediation.py` | `??` | 3 | `SAFE_TO_COMMIT` | Dedicated AH-13/AH-14 regression suite; runs under SQLite isolation. |
| `backend/tests/test_excel_import.py` | `M` | 3 | `SAFE_TO_COMMIT` | Covers Phase 2B-2S Excel preview UOM check & maker/checker roles. |
| `backend/tests/test_grn.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned GRN workflow + AH-14 UOM tests. |
| `backend/tests/test_issues.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned material issue tests (Stores/Management). |
| `backend/tests/test_ledger_issues.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned ledger issue posting tests. |
| `backend/tests/test_ledger_posting.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned ledger posting tests. |
| `backend/tests/test_maker_checker.py` | `M` | 3 | `SAFE_TO_COMMIT` | Maker-checker verification aligned with least-privilege RBAC. |
| `backend/tests/test_master_data.py` | `M` | 3 | `SAFE_TO_COMMIT` | **Overlaps with `origin/main`:** reconcile remote category/nomenclature additions while keeping AH-13 role assertions. |
| `backend/tests/test_physical_audits.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned physical audit tests (Management approval). |
| `backend/tests/test_security_routes.py` | `M` | 3 | `SAFE_TO_COMMIT` | **Overlaps with `origin/main`:** reconcile any new remote routes (e.g. `purchase_orders`, `item_codes`) while keeping AH-13 policy tests. |
| `backend/tests/test_waste.py` | `M` | 3 | `SAFE_TO_COMMIT` | Role-aligned waste disposition tests. |

### Commit 4 — Canonical Phase 2B-2M..2B-2S Reports (`9 files`)
| Exact Relative Path | Git Status | Commit | Classification | Dependency / Integration Concern |
| :--- | :---: | :---: | :--- | :--- |
| `docs/reports/phase_2b2m/PHASE_2B2M_PATCH_APPLICATION_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical patch verification record; root mirror excluded. |
| `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_WORKTREE_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical worktree test-isolation technical report. |
| `docs/reports/phase_2b2n/PHASE_2B2N_TEST_VERIFICATION_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical Phase 2B-2N environment verification report; root mirror excluded. |
| `docs/reports/phase_2b2p/PHASE_2B2P_P0_REMEDIATION_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical P0 remediation report; root mirror excluded. |
| `docs/reports/phase_2b2q/PHASE_2B2Q_INDEPENDENT_REMEDIATION_VERIFICATION.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical Phase 2B-2Q verification report; root mirror excluded. |
| `docs/reports/phase_2b2r/OPENING_BALANCE_PERMISSION_DECISION_PAPER.md` | `??` | 4 | `SAFE_TO_COMMIT` | Flags pending `OPENING_BALANCE_POST` decision (`PENDING_MANAGEMENT_APPROVAL`). |
| `docs/reports/phase_2b2r/UOM_CONTROL_COVERAGE_MATRIX.md` | `??` | 4 | `SAFE_TO_COMMIT` | UOM control inventory across non-GRN services. |
| `docs/reports/phase_2b2r/PHASE_2B2R_COMPLETION_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical Phase 2B-2R completion report; root mirror excluded. |
| `docs/reports/phase_2b2s/PHASE_2B2S_IMPLEMENTATION_REPORT.md` | `??` | 4 | `SAFE_TO_COMMIT` | Canonical Phase 2B-2S Excel UOM fix report; root mirror excluded. |

---

## 3. Explicit Exclusion List (`10 EXCLUDE` + `25 Sensitive Originals` + `26 Publication-Review Files`)

### A. Duplicate & Obsolete Artifacts (`10 EXCLUDE` — Never Stage)
1. `PHASE_2B2M_PATCH_APPLICATION_REPORT.md` *(root duplicate)*
2. `PHASE_2B2N_TEST_VERIFICATION_REPORT.md` *(root duplicate)*
3. `PHASE_2B2O_STATIC_AUDIT_REPORT.md` *(root duplicate)*
4. `PHASE_2B2P_P0_REMEDIATION_REPORT.md` *(root duplicate)*
5. `PHASE_2B2Q_INDEPENDENT_REMEDIATION_VERIFICATION.md` *(root duplicate)*
6. `PHASE_2B2R_COMPLETION_REPORT.md` *(root duplicate)*
7. `PHASE_2B2S_IMPLEMENTATION_REPORT.md` *(root duplicate)*
8. `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_PROPOSED.patch` *(obsolete main-checkout patch)*
9. `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_PROPOSED_CHANGE.md` *(docs for obsolete patch)*
10. `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_WORKTREE.patch` *(already applied to worktree)*

### B. Sensitive Original Reports (`25 NEEDS_APPROVAL` — Preserved Unchanged, Do NOT Stage)
- All 25 original reports remain untouched in the worktree and **must NOT enter Commits 1–4**.

### C. Publication-Review Drafts & Manifest (`26` files under `docs/reports/publication_review/` — Excluded from Commits 1–4)
- All `25` redacted drafts in `docs/reports/publication_review/redacted/` and this manifest (`docs/reports/publication_review/PUBLICATION_REVIEW_MANIFEST.md`) remain **excluded from Commits 1–4**.

---

## 4. Redaction & Publication Approval Register (`25` Redacted Drafts: `19` `APPROVAL_REQUIRED`, `6` `NOT_SUITABLE_FOR_PUBLICATION`)

| # | Original Path | Redacted Draft Path (`docs/reports/publication_review/redacted/...`) | Redactions Performed | Information Retained | Remaining Publication Risks | Recommendation |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `APPLICATION_HEALTH_CHECK_EXECUTIVE_SUMMARY.md` | `APPLICATION_HEALTH_CHECK_EXECUTIVE_SUMMARY_REDACTED.md` | Generalized `[REDACTED INFRASTRUCTURE DETAILS]` and report references | Inspection counts, 31 API case summary, AH-01..AH-17 verdicts, `NOT AUTHORIZED` status | Summarizes historical high findings (`AH-01`, `AH-02`, `AH-03`) | `APPROVAL_REQUIRED` |
| 2 | `docs/reports/application_health_check/ADMIN_APPLICATION_HEALTH_CHECK_REPORT.md` | `ADMIN_APPLICATION_HEALTH_CHECK_REPORT_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (process IDs, container/DB/role names, ports), sandbox heat IDs, and credential mismatch details | Isolation check, synthetic record counts, 31 API summary, `NOT AUTHORIZED` status | References UAT runtime topology and historical pre-fix errors | `APPROVAL_REQUIRED` |
| 3 | `docs/reports/application_health_check/APPLICATION_DEFECT_REGISTER.md` | `APPLICATION_DEFECT_REGISTER_REDACTED.md` | Removed `[REDACTED SUPPLIER IDENTIFIERS]`, `[REDACTED PRIMARY DB BASELINE]`, `[REDACTED SANDBOX IDENTIFIERS]`, setup doc name, and exploit payloads | AH-01..AH-20 severities, categories, Phase 2B-2M/2P/2S remediation updates | Catalogs open backlog items (`AH-01`, `AH-02`, `AH-08`, `AH-15`, `AH-16`) | `APPROVAL_REQUIRED` |
| 4 | `docs/reports/application_health_check/APPLICATION_MODULE_COVERAGE_MATRIX.md` | `APPLICATION_MODULE_COVERAGE_MATRIX_REDACTED.md` | Removed `[REDACTED SANDBOX IDENTIFIERS]` stock balance string and query parameter details | 19-page module coverage matrix, stub/500 statuses, missing API modules | Notes PO stub status and `AH-03` schema lag | `APPROVAL_REQUIRED` |
| 5 | `docs/reports/application_health_check/DATA_INTEGRITY_AND_COSTING_VALIDATION_REPORT.md` | `DATA_INTEGRITY_AND_COSTING_VALIDATION_REPORT_REDACTED.md` | Removed `[REDACTED SANDBOX IDENTIFIERS]` and `[REDACTED INTERNAL FINANCIAL DATA]` (stored and comparison rates) | Sandbox read consistency, UOM segregation observation, unvalidated costing scope | Notes unresolved historical costing discrepancy | `APPROVAL_REQUIRED` |
| 6 | `docs/reports/application_health_check/END_TO_END_WORKFLOW_TEST_REPORT.md` | `END_TO_END_WORKFLOW_TEST_REPORT_REDACTED.md` | Removed `[REDACTED INTERNAL FINANCIAL DATA]`, `[REDACTED EXPLOIT PAYLOADS]`, and static dashboard strings | 31 API case breakdown (22 pass / 5 defect / 3 inconclusive / 1 blocked), D1–D7 matrix | Reflects pre-fix blocked/failing workflows | `APPROVAL_REQUIRED` |
| 7 | `docs/reports/application_health_check/RECOMMENDED_REMEDIATION_ROADMAP.md` | `RECOMMENDED_REMEDIATION_ROADMAP_REDACTED.md` | Generalized `[REDACTED INFRASTRUCTURE DETAILS]` and credential cleanup wording | P0–P3 remediation order and Phase 2B-2M cross-references | Identifies unresolved P1–P3 security/build tasks | `APPROVAL_REQUIRED` |
| 8 | `docs/reports/application_health_check/SECURITY_AND_PERMISSION_TEST_REPORT.md` | `SECURITY_AND_PERMISSION_TEST_REPORT_REDACTED.md` | Removed route-by-route response map and `[REDACTED CREDENTIAL NOTICE]` | Unauthenticated 401/403 summary, untested scope, historical AH-13 finding | Summarizes security weaknesses (`AH-08`, `AH-09`, `D-003`, `D-013`) — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |
| 9 | `docs/reports/application_health_check/SYNTHETIC_TEST_DATA_REGISTER.md` | `SYNTHETIC_TEST_DATA_REGISTER_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (ports, PIDs, volume name) and `[REDACTED SANDBOX IDENTIFIERS]` (dev accounts, record IDs) | 9 synthetic counts, 0 ledger entries, SQL parity check, cleanup scope | Internal sandbox state register | `APPROVAL_REQUIRED` |
| 10 | `docs/reports/application_health_check/UI_UX_AUDIT_REPORT.md` | `UI_UX_AUDIT_REPORT_REDACTED.md` | Removed `[REDACTED INTERNAL FINANCIAL DATA]` (heat metrics) and `[REDACTED SANDBOX IDENTIFIERS]` (static dashboard KPIs) | UI findings (`AH-02`, `AH-04`..`AH-06`), desktop layout observations | References `AH-02` demo fallback | `APPROVAL_REQUIRED` |
| 11 | `docs/reports/phase_2b2m/PHASE_2B2M_ADMIN_SECURITY_INVESTIGATION.md` | `PHASE_2B2M_ADMIN_SECURITY_INVESTIGATION_REDACTED.md` | Removed `[REDACTED SECURITY DETAILS]` (line-level bypass route map and sandbox steps) | AH-13 drift root cause, maker-checker coverage, Phase 2B-2P/2R links | Pre-fix RBAC security analysis | `APPROVAL_REQUIRED` |
| 12 | `docs/reports/phase_2b2m/PHASE_2B2M_API_VALIDATION_INVESTIGATION.md` | `PHASE_2B2M_API_VALIDATION_INVESTIGATION_REDACTED.md` | Removed `[REDACTED EXPLOIT PAYLOADS]` and `[REDACTED SANDBOX IDENTIFIERS]` (doc/sequence IDs) | AH-14 (remediated), AH-15, and AH-16 summary matrix | Identifies open `AH-15`/`AH-16` validation backlog | `APPROVAL_REQUIRED` |
| 13 | `docs/reports/phase_2b2m/PHASE_2B2M_CONSOLIDATED_REMEDIATION_PLAN.md` | `PHASE_2B2M_CONSOLIDATED_REMEDIATION_PLAN_REDACTED.md` | Generalized `[REDACTED SANDBOX IDENTIFIERS]` and unapproved decision specifics | Confirmed vs. suspected triage, P0–P3 plan, 4 management decisions | Pre-fix remediation backlog inventory | `APPROVAL_REQUIRED` |
| 14 | `docs/reports/phase_2b2m/PHASE_2B2M_COSTING_REGRESSION_ANALYSIS.md` | `PHASE_2B2M_COSTING_REGRESSION_ANALYSIS_REDACTED.md` | Scoped to architectural summary (zero secrets in original) | Intentional status change, `HeatCostStatus` enum mismatch, `FIN-DEC-06` pending status | Discloses unapproved costing status rollout | `APPROVAL_REQUIRED` |
| 15 | `docs/reports/phase_2b2m/PHASE_2B2M_MIGRATION_008_REVIEW.md` | `PHASE_2B2M_MIGRATION_008_REVIEW_REDACTED.md` | Removed `[REDACTED SANDBOX IDENTIFIERS]` (item override code) and `[REDACTED INFRASTRUCTURE DETAILS]` (schema diff details) | Linear `001`→`008` graph, non-destructive `008` analysis, `009`–`012` dependency risk | Exposes unapplied DB migration posture | `APPROVAL_REQUIRED` |
| 16 | `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_REVIEW.md` | `PHASE_2B2M_TEST_ISOLATION_REVIEW_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (managed DB hostname, local DB URIs/ports, live-test paths) | Root cause and fail-closed isolation design (`conftest.py` + `isolation_guard.py`) | References pre-fix test leakage mechanism | `APPROVAL_REQUIRED` |
| 17 | `docs/reports/phase_2b2m/PHASE_2B2M_UI_UX_INSPECTION_REPORT.md` | `PHASE_2B2M_UI_UX_INSPECTION_REPORT_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (dev host URL) and `[REDACTED SANDBOX IDENTIFIERS]` | UI-1..UI-6 desktop viewport results (`1920×1080`, `1366×768`, `1280×720`) | Minor UI backlog notes | `APPROVAL_REQUIRED` |
| 18 | `docs/reports/phase_2b2o/PHASE_2B2O_STATIC_AUDIT_REPORT.md` | `PHASE_2B2O_STATIC_AUDIT_REPORT_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` and `[REDACTED SECURITY DETAILS]` (line-level SQL/RBAC exploit paths) | 914 passed baseline, 9 finding summaries (`AH-08`..`GOV-01`), Phase 2B-2P/2S links | Catalogs open pre-UAT `GOV-01` & schema items | `APPROVAL_REQUIRED` |
| 19 | `docs/reports/system_audit/ADMIN_MASTER_SYSTEM_AUDIT_REPORT.md` | `ADMIN_MASTER_SYSTEM_AUDIT_REPORT_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (checkout path) and `[REDACTED PRIMARY DB BASELINE]` (ledger counts, heat IDs) | `NOT PRODUCTION READY` baseline (2026-11-05), 116 OpenAPI ops, high findings summary | Historical pre-fix `NOT PRODUCTION READY` verdict | `APPROVAL_REQUIRED` |
| 20 | `docs/reports/system_audit/API_SECURITY_AUDIT.md` | `API_SECURITY_AUDIT_REDACTED.md` | Removed `[REDACTED CREDENTIAL DETAILS]` (key length), `[REDACTED SECURITY DETAILS]` (HMAC/guard internals & route detail) | Fail-closed auth architecture, maker-checker coverage, `D-012`..`D-015` summary | Internal security architecture & auth concerns — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |
| 21 | `docs/reports/system_audit/CRITICAL_DEFECT_REGISTER.md` | `CRITICAL_DEFECT_REGISTER_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]`, `[REDACTED SECURITY DETAILS]` (CORS/dev-login exploit chain & account ID), `[REDACTED INTERNAL FINANCIAL DATA]` | D-001..D-015 defect matrix & severity/impact summary | Lists open security/build/stub defects — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |
| 22 | `docs/reports/system_audit/DATABASE_INVARIANT_REPORT.md` | `DATABASE_INVARIANT_REPORT_REDACTED.md` | Removed `[REDACTED PRIMARY DB BASELINE]` (row counts, SHA-256 hash, per-UOM stock totals, heat list) and `[REDACTED INFRASTRUCTURE DETAILS]` | Alembic `007` baseline, immutability trigger verification, UOM segregation rule | Discloses schema posture (`007` vs `008`) — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |
| 23 | `docs/reports/system_audit/FINANCIAL_INTEGRITY_AUDIT.md` | `FINANCIAL_INTEGRITY_AUDIT_REDACTED.md` | Removed `[REDACTED INTERNAL FINANCIAL DATA]` (material unit prices, heat/part costs, weights, heat ID) and `[REDACTED PRIMARY DB BASELINE]` | Structural ledger/journal parity note, `METAL_TAPPED` vs charge basis discrepancy | Internal costing & financial discrepancy notes — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |
| 24 | `docs/reports/system_audit/MODULE_TEST_COVERAGE_MATRIX.md` | `MODULE_TEST_COVERAGE_MATRIX_REDACTED.md` | Removed `[REDACTED SANDBOX IDENTIFIERS]` (disputed sample heat ID) | 2026-11-05 module test/coverage table & missing-API summary | Reflects historical pre-fix test failures | `APPROVAL_REQUIRED` |
| 25 | `docs/reports/system_audit/PRODUCTION_READINESS_ASSESSMENT.md` | `PRODUCTION_READINESS_ASSESSMENT_REDACTED.md` | Removed `[REDACTED INFRASTRUCTURE DETAILS]` (backup directory path, backup date, main-checkout drift metadata) | `NOT READY` checklist, governance/migration/build blockers | Exposes production-readiness & backup gaps — restricted to internal management/audit review | `NOT_SUITABLE_FOR_PUBLICATION` |

---

## 5. Publication Approval & Restriction Summary

- **19 Drafts (`APPROVAL_REQUIRED`):** Redacted technical/audit/UI summaries eligible for internal distribution or controlled release only after explicit management review and approval.
- **6 Drafts (`NOT_SUITABLE_FOR_PUBLICATION`):** Restricted strictly to internal management and audit review only (`SECURITY_AND_PERMISSION_TEST_REPORT_REDACTED.md`, `API_SECURITY_AUDIT_REDACTED.md`, `CRITICAL_DEFECT_REGISTER_REDACTED.md`, `DATABASE_INVARIANT_REPORT_REDACTED.md`, `FINANCIAL_INTEGRITY_AUDIT_REDACTED.md`, `PRODUCTION_READINESS_ASSESSMENT_REDACTED.md`). Must remain excluded from any external publication or Git commit manifest.

---

## 6. Git Synchronization Blockers & Remote Integration Warnings

1. **Preserve Fail-Closed Authentication (`App.tsx`, `client.ts`, `SignInModal.tsx`):** `origin/main` (`b68cda6`) introduced automatic dev-admin / demo-token fallback on auth failures and ships a `SignInModal.tsx` lacking the `import.meta.env.DEV` production guard and listing Admin `canCreate: ['All Transactions']`. **Do not** merge/rebase `origin/main` in a way that restores fail-open auth fallback or overwrites local `SignInModal.tsx`.
2. **Preserve `Purchase`-Only Vendor Management (`VendorMasterView.tsx`):** Local `VendorMasterView.tsx` enforces `canManageVendors = currentRole === 'Purchase'`. Remote `origin/main` also modified `VendorMasterView.tsx`; local Purchase-only gating must win conflict resolution.
3. **Pending Governance Decision (`OPENING_BALANCE_POST`):** Currently retained on `UserRole.ADMIN` pending management sign-off on `docs/reports/phase_2b2r/OPENING_BALANCE_PERMISSION_DECISION_PAPER.md` (`PENDING_MANAGEMENT_APPROVAL`). Remote `test_opening_balances.py` relies on Admin opening-balance authentication.
4. **Do Not Assume Static `origin/main`:** Remote `origin/main` (`b68cda6`) was observed at last audit only; re-verify remote `HEAD` before any future fetch/integration step.
5. **No Blanket Staging:** Never run `git add -A` or `git add .`; stage only the exact 30 paths across Commits 1–4.
