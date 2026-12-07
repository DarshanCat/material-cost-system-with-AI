# Defect register (Phase 1 evidence only)

No CRITICAL defects were demonstrated in this phase. Absence of evidence is not a pass: the authenticated, concurrency, costing and live-PostgreSQL tests were not executed.

| ID | Module | Severity | Summary |
|---|---|---|---|
| D-001 | Test suite / RBAC | HIGH | 32 workflow tests fail with 403 because they authenticate as Admin, which no longer holds domain permissions |
| D-002 | Frontend build | HIGH | `npm run build` fails on a TypeScript error |
| D-003 | Environment | HIGH | Real-checkout `.env` targets the Supabase primary database while `ENVIRONMENT=development` |
| D-004 | Test suite | MEDIUM | `test_every_route_is_classified` fails in the full run |
| D-005 | Frontend | MEDIUM | CSS checker reports classes with no rule |
| D-006 | Test coverage | MEDIUM | 16 live-PostgreSQL tests skipped |
| D-009 | Schema / deployment | HIGH | ORM models require columns that no applied migration creates (proposals 010 and 012 only) |
| D-010 | Test suite | MEDIUM | Trigger-immutability PG test fails on an empty ledger table |
| D-012 | Purchase orders | HIGH | PO API is a stub: create returns a fabricated PO with 201 and saves nothing; approvals always return 404 |
| D-013 | Authentication | MEDIUM | Dev sign-in picks any role with no password; loopback test relies on the client address |
| D-014 | Heat liquid heel | MEDIUM | Heel verification skips maker-checker when no recorder is stored |
| D-015 | Configuration | LOW | `AUTH_PROVIDER` default is `dev`, contradicting the documented default `none` |
| D-011 | Costing | HIGH | Heat `H-20261022-0001` cost uses a metal-tapped denominator larger than the charge; reference costs 45.94 and 46.64 not reproducible |
| D-007 | Frontend | LOW | oxlint warnings |
| D-008 | API docs | LOW | OpenAPI declares no security scheme on any of the 116 operations |

> **Update 2026-11-07:** the Admin permission set in `security.py` has since been widened (see AH-13 in `docs/reports/application_health_check/`), so the root cause below describes the file as I first read it. The same GRN, waste, physical-audit, Excel and reversal tests still fail; the suite now shows 38 failures.

## D-001 — Admin workflow tests fail with 403
- **Reproduce:** from `backend/`, with `DATABASE_URL=sqlite:///:memory:`, run `python -m pytest -p no:cacheprovider -q`.
- **Expected:** GRN, waste, physical-audit, Excel import, reversal and item-update tests pass.
- **Actual:** 32 failures; 25 are `403` assertions and 3 show `Role 'Admin' lacks permission 'receipt:create'`; 5 are follow-on `KeyError: 'id'`.
- **Root cause:** `tests/test_grn.py:455` authenticates as Admin ("workflow tests exercise domain rules as Admin"), but `app/core/security.py:94-96` says Admin now holds only administrative and read-only permissions. The tests are stale against the new role matrix, or the matrix is wrong; business intent needs confirming.
- **Impact:** the regression coverage for GRN, waste, physical audit, Excel import and reversals is currently red, so those paths are unverified.
- **Fix (not applied):** run those tests as the permitted maker and checker roles.

## D-002 — Production build fails
- **Reproduce:** `npm run build` in `frontend/` (script is `tsc -b && vite build`).
- **Actual:** `src/components/HeatLogManagementView.tsx(917,62): error TS2304: Cannot find name 'currentUserId'`. The prop is declared at line 28 but not destructured in scope.
- **Evidence:** `vite build` alone succeeds into a scratch directory, so only the type check blocks.
- **Fix (not applied):** destructure or pass `currentUserId` in the component.

## D-003 — Primary database targeted from a development configuration
- **Evidence:** `backend/.env` resolves to host `aws-0-ap-southeast-2.pooler.supabase.com`, database `postgres`, with `ENVIRONMENT=development`; the dev token provider is permitted in that environment. Earlier in this project the same file targeted a local database on 127.0.0.1:5439.
- **Risk:** running the API or the test tooling from this checkout can write to the primary database under development authentication. The audit avoided this by overriding `DATABASE_URL` for tests and using read-only transactions for baselines.
- **Fix (not applied):** confirm intent; use a separate environment file for development.

## D-004 — Route classification test fails in the full run
`tests/test_security_routes.py::test_every_route_is_classified` failed in the full run but produced no failure when run alone, which points to order-dependent state. Not root-caused.

## D-009 — Models are ahead of the migration chain
- **Evidence:** a disposable PostgreSQL 16 container (127.0.0.1:55432/vspl_mm_test) was migrated with `alembic upgrade head` (008 only; no proposal was applied). SQLAlchemy `compare_metadata` then reported 92 differences, including `material_items.reconciliation_category`, ten `heat_headers` liquid-heel columns (`opening_liquid_heel_kg`, `closing_liquid_heel_kg`, `heel_verification_status`, `is_cold_start`, and others), and many indexes and foreign keys. The code for these lives in `migrations/proposed/010_…`, `011_stock_ledger_valuation.py` and `012_heat_liquid_heel.py`, which are not in `versions/`.
- **Primary database:** a read-only check shows none of the checked columns exist there (Alembic `007`).
- **Impact:** deploying this code against the primary will fail on any query that selects `material_items.reconciliation_category` or the heel columns. Deployment order and migration approval are a hard dependency.
- **Test impact:** 13 live-PostgreSQL concurrency tests fail with `column "reconciliation_category" of relation "material_items" does not exist` (`test_ledger_issues.py` ×10, `test_document_reversals.py` ×2, `test_opening_valuations.py` ×1). They cannot be run without applying proposals 010 and 012, which this audit was told not to apply. Status: BLOCKED.
- **Fix (not applied):** approve and sequence 010–012 for the test DB, then the primary.

## D-010 — Trigger immutability test depends on existing rows
`test_postgres_live_migration_006_append_only_triggers_enforce_immutability` failed with `DID NOT RAISE DatabaseError` on a freshly migrated, empty ledger. Its `UPDATE` and `DELETE` use row-level triggers, which do not fire when no rows match. The triggers themselves exist (`trg_stock_ledger_entries_no_update_delete`, `trg_stock_ledger_entries_no_truncate` confirmed in `pg_trigger`). This is a test weakness, not proof of a missing guard; I did not insert a ledger row to prove it.

## D-011 — Heat cost denominator and unreproducible reference costs
- **Evidence:** see `FINANCIAL_INTEGRITY_AUDIT.md`. Stored cost 40.7604/kg = 305,703.06 / 7,500 kg tapped; charge is only 7,155 kg, so tapped exceeds charged by 345 kg with no recorded heel.
- **Expected:** a heat's per-kg cost reconciles to a documented basis, and any displayed alternative figures trace to a defined calculation.
- **Actual:** the stored figure is reproducible, but 45.94 and 46.64 are not, and the provisional part cost inherits the tapped basis.
- **Severity note:** rated HIGH (incorrect or unexplained costing) but not CRITICAL, since the record is flagged provisional and material-only. Root cause not established; needs the unapproved costing policy and heel data.
- **Fix (not applied):** none until the costing policy is approved.

## D-012 — Purchase-order API is not implemented
- **Evidence (`app/api/v1/endpoints/purchase_orders.py`):** `POST /purchase-orders/` (line 31) returns HTTP 201 with a hard-coded object (`id=1`, `po_number` `PO-<yyyymm>-0001`, `vendor_name="Demo Vendor"`, `department_name="Foundry"`, zero totals) and writes nothing. `GET /` returns `[]`. `GET /{id}`, `submit`, `approve-dept`, `approve-scm`, `approve-mgmt` and `reject` all raise 404 "Purchase Order not found". There is no purchase-order service or model.
- **Impact:** a user creating a PO receives a plausible number and a success status, but no PO exists. The three approval levels in the docstrings cannot run, and they all use the single `receipt:approve` permission held only by Management, so level separation is not enforced by role either. The commit message `ea40b39` says a purchase orders workflow was implemented.
- **Expected:** persisted POs with approvals, or an explicit not-implemented response.
- **Fix (not applied):** return 501 for the stubs, or implement the workflow with its own permissions and an audit trail.

## D-013 — Development sign-in
`POST /auth/dev-login` issues a token for any of the five fixed development users, chosen by role name only, with no password. The only restriction is `request.client.host` being loopback. A local reverse proxy (including the Vite dev proxy) presents its own loopback address, so that check does not distinguish remote callers behind it. `backend/.env` has `ENVIRONMENT=development` against the Supabase primary database, and CORS allows a public Vercel origin; so whether the backend is reachable from outside this machine decides the exposure, and I did not test that. If it is reachable, a caller could sign in as Management and approve or reverse documents against primary data. Management is `usr_mgmt_01`.

## D-014 — Heel verification
`heat_service.py` (around lines 513 to 517) blocks self-verification only when `heat.heel_recorded_by` is truthy. A heat with no recorded recorder can be verified by anyone holding `heat_log:create`, so a verification can precede or replace a recording. The relevant columns do not exist in the primary database yet (D-009), so this could not be exercised.

## D-015 — Configuration defaults
`config.py:20` sets `AUTH_PROVIDER: str = "dev"`, but `auth.py` documents the default as `none` ("the fail-closed production default"). The production startup check still refuses `dev` in production, so this is a documentation and safety-default mismatch rather than an exploit.

## D-005 — Unstyled classes
`npm run check:css` reports classes with no rule (for example `.view-container`, `.workflow-actions-bar`, `.workflow-stepper`, `.workflow-stepper-container` in `PurchaseOrdersView.tsx`). Full count not captured.

## D-006 — Skipped tests
16 tests were skipped in the default run because `TEST_POSTGRES_URL` is unset. After an isolated test database was created and migrated to 008, the five files containing them ran: 67 passed, 14 failed (13 from D-009, 1 from D-010). The remaining live-PostgreSQL tests (document numbers, item-code generator, and the non-concurrent ones) passed.

## D-007 / D-008
oxlint warnings include `react(set-state-in-effect)`, `react(purity)` (`Date` during render, `HeatLogManagementView.tsx:49`) and `react-hooks(exhaustive-deps)`. OpenAPI shows no security scheme on any operation; enforcement is by dependency, so this is a documentation gap unless a route lacks a dependency (not verified).

## Artifact of this audit (not a defect)
`tests/test_config.py::test_configuration_defaults` fails only because the audit set `DATABASE_URL=sqlite:///:memory:`; it expects a `postgresql+psycopg://` default.
