# VSPL MMS — Admin Master System Audit (Phase 1: discovery, baseline, safe automated tests)

Audited: 2026-11-05. Source tree: `C:\VSPL_MM\Material managment system`, branch `main`, HEAD `b68cda6`, with 99 uncommitted entries (42 modified tracked files, +4183/-710). Nothing was committed, staged, reset or stashed.

## Scope actually executed
This is a partial audit. Only read-only discovery, a read-only primary-database baseline, and the existing automated suites (backend on in-memory SQLite, frontend unit/typecheck/lint/build to a scratch directory) were run. The sections below that say NOT EXECUTED were not run, and nothing in them should be read as a pass.

## Executive summary
- **Overall health: NOT PRODUCTION READY.** Two blockers appear below (D-001, D-002), plus one environment risk (D-003).
- Backend: 1265 passed, 33 failed, 16 skipped. Frontend: 48/48 unit tests pass; `tsc` reports 1 error, so `npm run build` fails; `vite build` alone succeeds; oxlint reports warnings.
- Primary database (Supabase, read-only baseline): 43 ledger entries, Alembic `007_opening_val_versioning`. Matches the stated baseline.
- Code head is `008_item_code_registry`. Migration 008 is not applied. Migrations 011 and 012 do not exist in this tree.

## Modules
Discovered via OpenAPI (116 operations): auth, costing (17), departments, excel-import, grn (9), health, heats (10), issues (7), item-codes, item-requests (9), items, ledger (6), material-aliases, opening-balances, physical-audits, purchase-orders (9), reconciliation (6), uoms, vendors, waste (6). No dedicated routes were found for User Management, Scrap and Returns, or Reports and Analytics; they are classed NOT IMPLEMENTED at API level pending a frontend check (frontend views not exhaustively mapped).

## Authentication note
The dev token provider is allowed when ENVIRONMENT is `development` or `test` (`app/core/auth.py:38`) and the app refuses to start with it when ENVIRONMENT=production. See D-003.

## Not executed (BLOCKED or out of scope this phase)
Authenticated per-endpoint sweep, live login/JWT/expiry tests, maker-checker self-approval tests, concurrency tests, live-PostgreSQL trigger tests (16 skipped: `TEST_POSTGRES_URL` unset), heat liquid-heel formula verification against live data, Measure A/B/C costing verification, `H-20261022-0001` cost-conflict investigation, Excel large-file tests, performance tests, browser walkthrough of every page.

## Findings
See `CRITICAL_DEFECT_REGISTER.md` (D-001 to D-015). Nothing is rated CRITICAL. Six are HIGH: D-001 (RBAC drift, 32 failing tests), D-002 (build fails), D-003 (primary database under a development configuration), D-009 (models need unapplied migrations 010 and 012), D-011 (heat cost basis unexplained) and D-012 (purchase-order API is a stub).

Later phases (same day): an isolated PostgreSQL 16 container was created, migrated to 008 and removed; live tests there gave 67 passed and 14 failed in the five relevant files (13 blocked by D-009). Authentication and RBAC were reviewed by code only. Frontend review for mock data, hard-coded rates and role navigation was NOT done.

## Integrity at end of audit
See `DATABASE_INVARIANT_REPORT.md` for the before/after ledger fingerprint comparison.
