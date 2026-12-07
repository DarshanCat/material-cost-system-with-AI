> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_MIGRATION_008_REVIEW.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Phase 2B-2M: Migration 008 and Dependency Chain Review [Redacted Draft]

**Scope:** Read-only inspection of Alembic revision graph (no migrations applied).

## Confirmed Revision Graph
- `migrations/versions/` contains a linear chain `001` → `008_item_code_registry` (single head, single base).
- `migrations/proposed/` contains `009_material_item_cost_head` → `010_material_item_reconciliation_category` → `011_stock_ledger_valuation` → `012_heat_liquid_heel`, which form a linear extension once promoted.
- `test_audit_003_alembic_migration_graph_linearization` depends on repo-root CWD and expects promoted head `012`.

## Migration `008_item_code_registry` Review
- Non-destructive addition of 3 tables (`item_code_sequences`, `item_code_registry`, `item_master_audit_logs`) and append-only PostgreSQL triggers on registry/audit tables; alters no existing rows.
- Requires management approval and backup before applying in sandbox; post-apply updates needed for `load_reference_master.py` revision pin and PostgreSQL role `REVOKE` permissions.

## Dependency & Risk Summary
- Unblocking item approvals requires `008`; unblocking heats/costing requires model-aligned columns from `010` and `012` (with `011` modifying nullable columns on `stock_ledger_entries` due to chain ordering unless `012` is re-parented).
- Existing primary vs. sandbox schema lag (`[REDACTED: database schema diff details]`) requires controlled migration sequencing prior to production deployment.
