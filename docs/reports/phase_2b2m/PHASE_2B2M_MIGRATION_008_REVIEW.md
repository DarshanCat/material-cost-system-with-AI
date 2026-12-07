# Phase 2B-2M: migration 008 and dependency chain review

Nothing was applied. The revision graph was read with Alembic's script API and no database connection.

## Graph (confirmed)
- `migrations/versions/`: linear 001 → 002 → 003 → 004 → 005 → 006 → 007 → **008** (single head `008_item_code_registry`, single base `001_phase2_master_data`, no duplicate revision ids).
- `migrations/proposed/` (outside Alembic's location): 009_material_item_cost_head → 010_material_item_reconciliation_category → 011_stock_ledger_valuation → 012_heat_liquid_heel, each revising the previous one. Moving them into `versions/` in order gives one linear chain with head 012; no branches.
- The repo test `test_audit_003_alembic_migration_graph_linearization` uses paths relative to the repository root, so it passes when run from the repo root and fails when run from `backend/` (confirmed both ways). It also asserts a head of 012, which is only true once the proposals are moved.

## Migration 008 contents (confirmed)
- Parent `007_opening_val_versioning`. Creates three new tables: `item_code_sequences` (primary key department and category code, `last_serial` between 0 and 999), `item_code_registry` (unique index on `item_code`, unique `material_item_id`, foreign keys to `material_items` and `item_requests`, serial 1 to 999) and `item_master_audit_logs` (foreign keys, two indexes).
- PostgreSQL only: an append-only function and BEFORE UPDATE/DELETE and BEFORE TRUNCATE triggers on the registry and the audit log (four triggers, as in the loader allowlist).
- No existing table or row is altered; no data backfill. The generator derives its serial floor from `material_items`, the registry and the sequence table, so no backfill is needed.
- Downgrade drops the triggers, function, indexes and tables; once registry or audit rows exist, a downgrade destroys the permanent code history.

## Safe for the isolated sandbox? Yes in principle (confirmed by reading)
The sandbox is at 007 with 7 items and an empty registry. Creating new tables is non-destructive, DDL is transactional in PostgreSQL, the foreign-key targets exist, and the sandbox user owns the objects it creates. I could not test the apply, as instructed. Needs your approval and a fresh backup first.

## Dependencies and risks
1. **Unblocking items:** the item approval fails with 503 until 008 is applied (AH-17).
2. **Unblocking heats and costing needs more than 008.** The models require `material_items.reconciliation_category` (010) and the heel columns (012). Because the chain is 008 → 009 → 010 → 011 → 012, applying 012 forces 009 (a cost-head column and a conservative backfill), 010 (a column with a seeded override for `FDY-RM-021`) and **011 (adds three nullable columns to the append-only `stock_ledger_entries`)**. The ledger model does not use 011's columns, so 011 is required by the chain, not by the code. Options: apply all four, or re-parent 012 after approval. Either is a management decision.
3. **Loader pin:** `scripts/load_reference_master.py:60` still pins `007_opening_val_versioning`; it will refuse a database at 008 until the one-line pin is changed.
4. **Stale text:** 008's docstring says the loader accepts only 007. Application roles need the REVOKE step noted in the docstring (outside Alembic).
5. **Primary database:** also at 007 and also lacks 008 to 012; applying anything there is out of scope.

## Recommended order (for approval, not executed)
Backup sandbox volume → move 008 chain decision → apply to sandbox only → re-run `/heats`, `/costing/*`, item approval → compare model and schema (92 differences before) → repeat reviews before any production plan.

## Regression tests required
Schema-versus-model comparison test (zero differences at head), trigger tests on a non-empty table (see test-isolation report), downgrade test on a disposable database, and the graph test made cwd-independent.
