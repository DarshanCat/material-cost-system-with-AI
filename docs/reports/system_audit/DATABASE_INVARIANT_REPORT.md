# Database invariant report

Target: Supabase PostgreSQL (host and credentials not recorded here). All queries used `default_transaction_read_only=on` plus `SET TRANSACTION READ ONLY`, with a 20 s statement timeout.

## Baseline (2026-11-05)
- Alembic revision: `007_opening_val_versioning` (single row). Code head: `008_item_code_registry`, unapplied. Revision graph in the tree is linear 001→008 with one head; 009 exists only as a proposal under `migrations/proposed/`; 011 and 012 do not exist.
- Ledger entries: 43 (ids 1–43). Negative-balance item/UOM pairs: 0.
- By movement type: OPENING_BALANCE 24, INWARD_RECEIPT 5, OUTWARD_ISSUE 11, PHYSICAL_AUDIT_ADJUSTMENT 2, INTERNAL_RECOVERY 1.
- Ledger append-only triggers present: `trg_stock_ledger_entries_no_update_delete`, `trg_stock_ledger_entries_no_truncate`.
- Row counts: material_items 24, item_cost_journal_entries 43, heat_headers 7, grn_headers 5, material_issue_headers 5, waste_disposition_headers 2, physical_audit_headers 2, vendors 12, item_opening_valuations 24.
- Heat numbers: H-20261015-0001, H-20261016-0001, H-20261022-0001, 102603-3801, 102603-3802, 102603-4901, 102603-4902.

### Quantity by UOM (never summed across UOMs)
| UOM | Entries | Net quantity delta |
|---|---|---|
| KG | 22 | 112,955.0000 |
| LTR | 3 | 2,050.0000 |
| NOS | 17 | 1,894.0000 |
| SET | 1 | 80.0000 |

The mixed-UOM arithmetic sum is 116,979.0000. It is not a kilogram total.

### Ledger fingerprint (sha256 over id, entry number, posting group, item, UOM, date, movement type, quantity, source document fields, poster, reversal link)
`763c0520d0f1f99ae3711a0353c4c5dc41053b819f17d0e728d301890a25c61a`

## Isolated test database (2026-11-05)
A disposable container `vspl_mm_pg_test_audit` (PostgreSQL 16.15, 127.0.0.1:55432, database `vspl_mm_test`, no volume) was created for the audit. `alembic upgrade head` was run against it only, after a guard asserted the target host, port and database. Result: revision `008_item_code_registry`, 41 public tables, six append-only triggers (ledger ×2, item code registry ×2, item master audit logs ×2). No proposed migration was applied. Schema comparison against the models shows 92 differences (see D-009 in the defect register).

## End-of-audit comparison
Re-queried at the end of the audit with the same read-only method:
- Ledger entries: 43 (unchanged). Fingerprint `763c0520…5c61a` identical to baseline. Per-UOM quantities identical. Alembic still `007_opening_val_versioning`.
- Row counts for all non-empty tables identical to baseline (stock ledger, heat tables, GRN, issue, waste, audit, valuation).
- Git: still `main` at `b68cda6` with the same 99 entries.

Limits of this check: it covers the 43 ledger rows via a fingerprint of the columns listed above (not `posted_at` or `created_at`), table row counts, and the revision. Values in other tables were not hashed, so an in-place edit that kept row counts equal would not be detected. No write was attempted by the audit, and all backend tests ran against in-memory SQLite.
