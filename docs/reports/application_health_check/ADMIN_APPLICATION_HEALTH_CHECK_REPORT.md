# Admin application health check (technical, not formal UAT)

Date: 2026-11-07. Formal operational UAT gate remains **NOT AUTHORIZED — PENDING MANAGEMENT APPROVAL**. This report claims no UAT completion, business acceptance, production readiness or management approval. No application code was changed.

## Environment verification
- **Primary Supabase database: not contacted in this task.**
- Running backend: process 13056 (`uvicorn`, port 8000, `/api/v1/health` reports `environment: uat`). Its only database connection is to `127.0.0.1:5434`, and it has no connection to any remote host.
- Sandbox: container `vspl_mm_uat_sandbox` (postgres:16-alpine), published on `127.0.0.1:5434` only, database `vspl_mm_uat_sandbox`, user `sandbox_tester`. Read-only inspection by `docker exec`: 38 public tables, Alembic `007_opening_val_versioning`, 8 departments, 7 UOMs, 7 material items, 2 heats (`102603-4901`, `102603-4902`), 0 vendors, 0 ledger entries.
- The frontend (Vite, pid 11764) answers on `http://localhost:5173` but not on `http://127.0.0.1:5173` (see AH-11). The backend startup guard for UAT mode is a substring check (AH-08).
- The sandbox password in the repo's setup plan is rejected by the container, so I did not connect to the sandbox database directly over TCP; all application interaction went through the running backend.

## What was done
- Discovered 19 frontend pages, 20 API route groups, 116 operations.
- Called the 35 parameter-free GET endpoints as anonymous and as the five development users (210 requests, reads only).
- Opened all 19 pages in the built-in browser as the development Admin, recording the requests each makes.
- Compared the Heat Log page with the sandbox database and inspected the production build output.

## Update 2026-11-07: writes authorized
You authorized synthetic writes through the sandbox-connected backend. Isolation was re-verified first (process 13056 holds a connection only to 127.0.0.1:5434). 9 records were created (3 vendors, 2 item requests, 4 draft GRNs), 0 ledger entries. 31 API cases ran: 22 as expected, 5 defects (AH-13 to AH-16, with Admin creating records counted twice), 3 inconclusive, 1 blocked. See `END_TO_END_WORKFLOW_TEST_REPORT.md` and `SYNTHETIC_TEST_DATA_REGISTER.md`. The backend suite was re-run on SQLite: 38 failed, 1293 passed, 16 skipped.

Everything below this line describes the earlier read-only phase.

## What was blocked (writes)
Creating synthetic vendors, item requests, GRNs, issues, heats and costing runs through the running backend was **denied by the permission system** because the backend and its database are a shared resource I did not start. I did not work around it. **Zero synthetic records were created**, so every transaction workflow (D1 to D6), maker-checker self-approval, negative-input testing and data-integrity reconciliation is BLOCKED, not passed.

## Result
Technically healthy: **No**. Suitable for further sandbox testing: **Not until AH-01 to AH-03 are resolved or understood**, because the frontend can display demo data in place of sandbox data, and heat and costing pages return HTTP 500 on this sandbox.

See `APPLICATION_DEFECT_REGISTER.md` for AH-01 to AH-12.
