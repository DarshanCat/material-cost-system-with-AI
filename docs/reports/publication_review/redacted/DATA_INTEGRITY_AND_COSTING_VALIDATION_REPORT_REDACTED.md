> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/DATA_INTEGRITY_AND_COSTING_VALIDATION_REPORT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Data Integrity and Costing Validation [Redacted Draft]

**Scope Note:** At the time of this read-only health check, no synthetic financial transactions existed in the sandbox, so end-to-end UI-to-API-to-database transaction reconciliation could not be performed.

## Observations
- **Sandbox Consistency (Read-Only):** API responses and direct read-only SQL inspection agreed on sandbox baseline entity counts (`7` items, `8` departments, `7` UOMs, `0` vendors, `0` GRNs, `0` issues, `0` ledger entries).
- **UI vs. Database Discrepancy (`AH-02`):** Sandbox held 2 seed heats (`[REDACTED: sandbox heat IDs]`), whereas the Furnace Heat Log page displayed 5 demo heats due to silent fallback masking backend HTTP 500 responses.
- **UOM Segregation Display:** Live Inventory Ledger separated balances by UOM (`KG`, `NOS`) without performing an invalid cross-UOM sum.

## Not Validated
- Costing Measures A, B, and C, weighted-average cost (WAC), scrap credits, zero good-casting edge cases, missing-backing issues, abnormal melt-loss warnings, duplicate ledger movement prevention, and reversals were not exercised because relevant endpoints returned HTTP 500 (`AH-03`) or required authorized writes.
- Historical single-heat cost discrepancy (`[REDACTED: stored per-kg cost and non-reproducible comparison figures]`) remains governed by pending costing policy review.
