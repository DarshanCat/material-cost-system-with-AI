> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/ADMIN_APPLICATION_HEALTH_CHECK_REPORT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Status Preserved:** Technical health check only (2026-11-07). Formal operational UAT gate remains `NOT AUTHORIZED — PENDING MANAGEMENT APPROVAL`.

# Admin Application Health Check [Redacted Draft]

## Environment Verification
- **Primary managed PostgreSQL database:** Not contacted during this task.
- **Running backend:** Local `uvicorn` UAT process (`[REDACTED: local process PID and port]`, reporting `environment: uat`), verified to hold a database connection exclusively to `[REDACTED: local UAT sandbox PostgreSQL instance]` with zero remote connections.
- **Sandbox container inspection:** `[REDACTED: local postgres:16-alpine sandbox container, DB name, and DB user]` inspected read-only: 38 public tables, Alembic revision `007_opening_val_versioning`, 8 departments, 7 UOMs, 7 material items, `[REDACTED: sandbox heat count & sample IDs]`, 0 vendors, 0 ledger entries.
- **Frontend dev server & startup guard notes:** Frontend dev server (`[REDACTED: local Vite PID]`) showed loopback host binding discrepancy (`AH-11`); backend UAT startup guard used substring URL matching (`AH-08`).
- **Credential note:** `[REDACTED: stale setup-plan credential mismatch note — direct TCP login avoided]`.

## Inspection Scope
- Walked 19 frontend pages, 20 API route groups, and 116 OpenAPI operations.
- Executed 35 parameter-free GET endpoints across anonymous and development identities (210 read-only requests).
- Compared UI display state against sandbox DB contents and inspected production bundle output.

## Update (2026-11-07 — Authorized Sandbox Write Checks)
- After verifying database isolation, 9 synthetic records were created through the backend (3 vendors, 2 item requests, 4 draft GRNs), with 0 ledger entries created.
- 31 API test cases executed: 22 as expected, 5 defects (`AH-13`..`AH-16`), 3 inconclusive, 1 blocked.
- Historical SQLite backend suite baseline at check time: 38 failed, 1,293 passed, 16 skipped (prior to Phase 2B-2M/2B-2P fixes).

## Earlier Read-Only Blocking Note
- Prior to write authorization, write workflows (D1–D6), maker-checker self-approval, negative-input tests, and reconciliation were blocked by role/process boundaries.

## Result
- **Technically healthy (at check time):** No.
- **Readiness for further sandbox testing:** Contingent on addressing silent demo-data fallback (`AH-02`), production bundle data leakage (`AH-01`), and schema alignment for heat/costing HTTP 500s (`AH-03`).
