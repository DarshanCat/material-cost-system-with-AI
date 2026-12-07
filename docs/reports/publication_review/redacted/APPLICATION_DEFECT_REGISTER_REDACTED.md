> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/APPLICATION_DEFECT_REGISTER.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Historical Context:** Captures defects observed on 2026-11-07 prior to Phase 2B-2M..2B-2S remediations.

# Application Defect Register (2026-11-07) [Redacted Draft]

## Summary Table

| ID | Severity | Type | Module | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `AH-01` | High | Security / Data | Frontend build | Static snapshot of internal business/supplier data bundled into production JS output. |
| `AH-02` | High | Data integrity | Frontend (dev/UAT) | API failures silently fall back to demo data without user warning. |
| `AH-03` | High | Functional | Heats, costing | Heat and costing GET endpoints return HTTP 500 on sandbox due to schema lag. |
| `AH-04` | Medium | UX | Dashboard | Static hardcoded item/row counts contradict actual database contents. |
| `AH-05` | Medium | Accessibility | UI (15 pages) | Form controls/buttons missing accessible labels. |
| `AH-06` | Low | UI | Navigation | Phase badges inconsistent with module status. |
| `AH-07` | Medium | Functional | Purchase orders | Backend PO endpoints are unpersisted stubs. |
| `AH-08` | Medium | Security | Backend startup | UAT isolation guard relies on substring matching rather than strict URL parsing. |
| `AH-09` | Low | Security | Docs | Stale plaintext sandbox password documented in `[REDACTED: internal setup guide]`. |
| `AH-10` | Low | Performance | Frontend | Duplicate API calls per page load in dev mode. |
| `AH-11` | Low | Config | Frontend dev server | Loopback host binding discrepancy (`localhost` vs IPv4 loopback). |
| `AH-12` | Medium | Coverage | All | Write workflows initially blocked prior to sandbox write authorization. |
| `AH-13` | High | Security / RBAC | Roles | Admin role held operational permissions contradicting stated policy *(remediated in Phase 2B-2P)*. |
| `AH-14` | Medium | Data integrity | GRN | Draft GRN accepted a UOM differing from item base UOM *(remediated in Phase 2B-2P/2B-2S)*. |
| `AH-15` | Medium | Validation | GRN | Distant future receipt dates accepted without upper bound. |
| `AH-16` | Medium | Functional | GRN | Unbounded large numeric quantity triggers unhandled HTTP 500 instead of HTTP 422. |
| `AH-17` | Medium | Functional | Item approvals | Approval blocked with HTTP 503 pending Migration `008_item_code_registry`. |
| `AH-18` | Medium | Test suite | Backend | Pre-isolation suite showed 38 failures including costing status drift and live-DB reads *(isolation fixed in Phase 2B-2M)*. |
| `AH-19` | Low | Coverage | GRN API | Line amounts, GST, and totals omitted from GRN read response. |
| `AH-20` | Low | Inconclusive | GRN | Transient `validation_warnings` behavior on duplicate invoice check. |

## Redacted Technical Details
- **`AH-01` (Production Bundle Disclosure):** Static import of demo JSON in frontend mock layer caused sample vendor names (`[REDACTED: named external suppliers]`), sample item/GRN/issue/heat records (`[REDACTED: internal baseline counts & heat numbers]`) to remain in compiled JS output despite runtime guards.
- **`AH-02` (Silent Demo Fallback & Dev Auth Fallback):** Non-production frontend HTTP error handling replaced backend 4xx/5xx/network errors with mock records and fell back to mock tokens; masks real backend errors during testing.
- **`AH-03` & `AH-17` (Schema / Migration Lag):** Sandbox revision `007_opening_val_versioning` lacks item-code registry tables (`008`) and heat heel / item reconciliation columns (proposed `010`/`012`).
- **`AH-08` & `AH-09` (Environment & Setup Hygiene):** UAT DB URL guard should parse structured host/port/db components instead of substrings; stale sandbox credentials should be scrubbed from documentation.
- **`AH-13`, `AH-14`, `AH-15`, `AH-16` (Controls Summary):** Detailed route/payload reproduction steps redacted; server-side RBAC least privilege (`AH-13`) and GRN/Excel base-UOM enforcement (`AH-14`) were subsequently addressed in Phase 2B-2P and Phase 2B-2S, while date upper-bounds (`AH-15`) and numeric overflow mapping (`AH-16`) remain open backlog items.

## Positive Controls Observed
- Protected GET endpoints returned HTTP 401 when unauthenticated.
- Tested GET role access matched `ROLE_PERMISSIONS` on sampled routes.
- All 19 UI views rendered without uncaught runtime JS errors at tested viewport width.
