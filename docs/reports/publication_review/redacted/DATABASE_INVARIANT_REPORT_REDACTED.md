> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/system_audit/DATABASE_INVARIANT_REPORT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `NOT_SUITABLE_FOR_PUBLICATION` (redact-only draft for management review; primary DB baselines, hashes, and inventory totals removed)

# Database Invariant Report [Redacted Draft]

**Target:** `[REDACTED: primary managed PostgreSQL database]` queried strictly in `READ ONLY` transaction mode with 20s statement timeout.

## Baseline Checks (2026-11-05)
- **Schema Revision:** Active database at Alembic revision `007_opening_val_versioning`; code head `008_item_code_registry` unapplied; `009` in `migrations/proposed/`.
- **Ledger Invariants:** Non-empty ledger baseline (`[REDACTED: exact row counts across tables & heat ID list]`), **zero** negative-balance item/UOM pairs.
- **Immutability Triggers Verified:** `trg_stock_ledger_entries_no_update_delete` and `trg_stock_ledger_entries_no_truncate` confirmed present.
- **UOM Segregation:** Per-UOM net quantities recorded separately (`KG`, `LTR`, `NOS`, `SET`); `[REDACTED: exact stock quantities & mixed-UOM sum]`.
- **Integrity Hash:** Ledger columns SHA-256 fingerprint `[REDACTED: ledger fingerprint hash]` recorded before and after audit; matched identically at audit close with zero modifications.

## Isolated Test Container Check
- Created disposable local PostgreSQL container (`[REDACTED: temporary container & port]`), upgraded cleanly to `008_item_code_registry` (41 public tables, 6 append-only triggers).
- Metadata comparison identified 92 schema-vs-model differences tied to unpromoted proposals (`D-009`).
