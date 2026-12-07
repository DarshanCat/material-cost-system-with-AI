# Application defect register (health check, 2026-11-07)

Nothing here was fixed. "Blocks business use" is my judgement.

| ID | Sev | Type | Module | Summary |
|---|---|---|---|---|
| AH-01 | High | Security / Data | Frontend build | A snapshot of business data ships inside the production JavaScript |
| AH-02 | High | Data integrity | Frontend (dev/UAT) | API failures are silently replaced with demo data, with no banner |
| AH-03 | High | Functional | Heats, costing | `GET /heats`, `/costing/heats`, `/costing/parts` return 500 on the sandbox |
| AH-04 | Medium | UX | Dashboard | Static "~741 Items" and "~12,280 Rows" figures contradict the sandbox |
| AH-05 | Medium | Accessibility | 15 pages | Form controls without labels or accessible names |
| AH-06 | Low | UI | Navigation | Phase badges and phase text are inconsistent with module status |
| AH-07 | Medium | Functional | Purchase orders | API is a stub (see register D-012 of the system audit); page not exercised |
| AH-08 | Medium | Security | Backend startup | UAT isolation guard is a substring check |
| AH-09 | Low | Security | Docs | Plaintext sandbox password in a setup plan, and stale |
| AH-10 | Low | Performance | Frontend | Every page issues each request twice |
| AH-11 | Low | Config | Frontend dev server | Not reachable on 127.0.0.1:5173 |
| AH-12 | Medium | Coverage | All | No write workflow could be exercised |

## Added after writes were authorized (2026-11-07)

| ID | Sev | Type | Module | Summary |
|---|---|---|---|---|
| AH-13 | High | Security / RBAC | Roles | Admin now holds operational permissions; code comment and repo test say administrative-only |
| AH-14 | Medium | Data integrity | GRN | A draft GRN accepts a line UOM different from the item's UOM |
| AH-15 | Medium | Validation | GRN | A receipt dated 2099-01-01 is accepted and numbered from that date |
| AH-16 | Medium | Functional | GRN | Quantity 10^15 returns HTTP 500 |
| AH-17 | Medium | Functional | Item approvals | Approval returns 503 because the item-code registry is not installed (clear message) |
| AH-18 | Medium | Test suite | Backend | 38 failures, including costing status expectations and tests that read the live primary database |
| AH-19 | Low | Coverage | GRN API | No line amount, GST amount or totals are returned, so rate and amount arithmetic cannot be verified via the API |
| AH-20 | Low | Inconclusive | GRN | Duplicate invoice produced a `validation_warnings` field on creation; a later read shows it empty |

### AH-13 — Admin permissions contradict the stated policy
- **Evidence:** `app/core/security.py` lines 181 to 210 now give Admin `ITEM_CREATE`, `ITEM_UPDATE`, `ITEM_APPROVE`, `ITEM_REJECT`, `ITEM_REQUEST_CREATE/SUBMIT/CANCEL`, `VENDOR_MANAGE`, `ALIAS_CREATE/APPROVE/DEACTIVATE` and `STOCK_AUDIT_APPROVE`. The comment at line 96 still says "Admin holds only administrative and read-only inspection permissions", and the repo test `test_admin_holds_administrative_permissions_only_and_no_role_defaults` fails against this set.
- **Live proof:** with the Admin development token, `POST /vendors` returned 201 (vendor 3) and `POST /item-requests` returned 201 (request #2). The backend process started after the file's last change, so it runs this code.
- **Impact:** Admin can create and approve master data, which the written policy and test forbid. Self-approval of an item request is separately blocked by the service ("Self-approval violation"), and a repo test for that passes.
- **Note:** my earlier system audit (D-001 root cause, API security audit) described Admin as read-only. That was true of the file when I read it; it has changed since, and those statements are superseded.
- **Blocks business use:** needs a decision on intended Admin scope. Reproducible: yes.

### AH-14 — UOM mismatch accepted
`POST /grn/` with `uom_id` 17 (NOS) for item `FDY-RM-001` (KG) returned 201 (GRN 2). A draft is not posted, and the approval path (which posts to the ledger) was not run, so it is unknown whether approval rejects it. Mixed-UOM posting would be a stock error.

### AH-15 — Future date
`receipt_date` 2099-01-01 returned 201 and produced `GRN-20990101-0001`. No upper bound on the date.

### AH-16 — Unhandled overflow
A line quantity of 1000000000000000 returned a bare `500 Internal Server Error`. Expected: 422 with a message. No record was created.

### AH-17 — Item approval blocked
`POST /item-requests/1/approve` as Management returned 503: "Item code registry is not installed (Alembic revision 008_item_code_registry has not been applied)". The behaviour is safe and the message is clear. Item creation cannot be tested in this sandbox until migration 008 is applied.

### AH-18 — Backend suite (SQLite, refreshed)
38 failed, 1293 passed, 16 skipped (was 33, 1265, 16 on 2026-11-05).
- Artifacts of my environment override (`DATABASE_URL=sqlite`): `test_configuration_defaults` and the two `test_live_primary_database_ledger_invariants*` tests. These two tests open a `SessionLocal()` on the application's real database URL, so without an override they connect to the primary database. They are read-only counts, but a test suite should not touch the primary database.
- Costing: `test_heat_cost_uses_rates_as_of_heat_date` expects `COMPLETE`, gets `PROVISIONAL`; `test_missing_metal_tapped_prevents_cost_per_kg` expects `DENOMINATOR_UNAVAILABLE`, gets `INCOMPLETE`. Either the engine changed or the tests are stale.
- Others: `test_audit_003_alembic_migration_graph_linearization`, `test_reconciliation_item_override_management_api`, the Admin policy test (AH-13), and the same GRN, waste, physical-audit, Excel and reversal tests as before (they log in as Admin).

## AH-01 — Business data embedded in the production bundle
- **Steps:** `src/api/mockHandler.ts` imports `demoData.json` (142 KB) statically. Build with `vite build` and search the output.
- **Expected:** no business records in a production build.
- **Actual:** the 686 KB `index-*.js` from a production build contains heat numbers `102603-3802` and `H-20261022-0001`. `demoData.json` holds 12 vendors (named suppliers, for example Tata Metaliks, SAIL, Sarda Energy), 24 items, 5 GRNs, 5 issues, 5 heats, 5 heat costs and a costing run, matching the primary database's row counts. The `import.meta.env.PROD` guard stops the mock being used, but not shipping the data.
- **Root cause:** static import of demo data; the dead-code branch isn't removed.
- **Fix (recommended):** dynamic import only in development, or remove the data from the repo and bundle.
- **Evidence:** scratch-directory build output (session scratchpad). **Reproducible:** yes. **Blocks use:** yes if the public Vercel build is published with it.

## AH-02 — Silent fallback to demo data
- **Steps:** with the sandbox backend returning 500 for `/heats?limit=100`, open Furnace Heat Log as Admin.
- **Expected:** an explicit error.
- **Actual:** five heats are listed (`102603-3802`, `102603-3801`, `H-20261022-0001`, `H-20261016-0001`, `H-20261015-0001`) while the sandbox database contains only `102603-4901` and `102603-4902`. No banner appears. Dev sign-in also falls back to a fake `demo_token_*` user if the server login fails (`client.ts:119-123`).
- **Root cause:** `client.ts:66-76` substitutes a mock for 404, 405, 5xx and network errors in any non-production build.
- **Impact:** every UAT-style run in a dev build can show figures that are not the sandbox's, and masks AH-03. Reproducible: yes. Blocks use: yes for testing integrity.

## AH-03 — Heat and costing endpoints return 500
- `GET /heats`: 500 for Stores, Foundry, Management and Admin. `GET /costing/heats` and `/costing/parts`: 500 for Management and Admin. The Heat Log and Material Issues pages request `/heats?limit=100` and receive 500.
- **Likely cause:** the sandbox schema is at revision 007 and lacks the heel columns the models require (system audit D-009). Not confirmed from server logs, which I could not read.
- **Blocks use:** yes for heat, costing and issue-to-heat workflows.

## AH-04 — Misleading dashboard figures
The dashboard states "~741 Items" and "~12,280 Rows (Phase 7 Migration Target)". The sandbox has 7 items and no ledger rows. Likely static text.

## AH-05 — Accessibility
15 of 19 pages have inputs or selects with no `id`-linked label, `aria-label` or wrapping label (for example Opening Balances 4, Material Master 3, Costing 1). Material Master has 2 buttons with no text or accessible name.

## AH-06 — Terminology
The sidebar labels working modules "PHASE 2" (Material Master, Vendor Master, Item Approvals, Depts & UOMs) and "PHASE 6" (Costing & Valuation), while others read "ACTIVE". The dashboard says "Phases 1–3 operational, phases 4–6 implemented".

## AH-07 — Purchase orders
The backend create endpoint returns a fabricated PO and persists nothing (system audit D-012). The page loaded (0 POs, vendor list empty message) but no PO action was tried because writes were blocked.

## AH-08 — UAT guard
`app/core/auth.py` lines 132 to 142 accept any database URL containing `5434` or `vspl_mm_uat_sandbox` as a substring. A mistaken URL that merely contains either string would pass. Host, port and database should be parsed.

## AH-09 — Credentials in docs
`PHASE5_UAT_STEP10_SANDBOX_SETUP_PLAN.md` contains a plaintext sandbox password. It is rejected by the running container, so the document is stale.

## AH-10 — Duplicate requests
Each page load issues every API call twice (for example `/items`, `/departments`, `/uoms`). Probably React StrictMode in dev; not checked in a production build.

## AH-11 — Dev server address
`Test-NetConnection 127.0.0.1:5173` fails and a browser navigation to `127.0.0.1:5173` fails, while `localhost:5173` works. The previously reported URL is not valid on this machine.

## AH-12 — Coverage
Writes were first blocked and later authorized. After authorization, vendors, item requests and draft GRNs were exercised (31 cases); approvals and ledger posting, issues, waste, heats and costing were not (see the workflow report).

## Positive observations
- Anonymous requests to the 33 protected GET endpoints return 401; only `/auth/status` and `/health` are open.
- Role results for the 35 GETs match `ROLE_PERMISSIONS` in the cells I compared by eye (for example Foundry gets 403 on GRN, vendors and waste; Purchase gets 403 on waste, issues and heats; Admin gets 403 on opening-balance templates).
- All 19 pages render without a JavaScript error and without horizontal overflow at 1366 px wide.
