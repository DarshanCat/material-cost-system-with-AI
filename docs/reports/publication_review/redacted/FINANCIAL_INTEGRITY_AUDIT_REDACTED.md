> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/system_audit/FINANCIAL_INTEGRITY_AUDIT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `NOT_SUITABLE_FOR_PUBLICATION` (redact-only draft for management review; internal material prices, heat costs, part costs, and stock totals removed)

# Financial Integrity Audit (Phase 1) [Redacted Draft]

**Status:** `NOT EXECUTED beyond baseline.` No costing, valuation, or ledger posting tests were run against live data, and no historical values were modified.

## Baseline Checks (Read-Only)
- Count parity verified at aggregate level between ledger rows and cost journal entries (`[REDACTED: exact row & baseline counts]`), with row-level linkage not yet verified.
- Opening valuations, cost snapshots, heat cost records, part cost records, and costing runs inspected read-only (`[REDACTED: exact counts]`).
- Confirmed UOM reporting rule: quantities must remain segregated per UOM (`KG`, `LTR`, `NOS`, `SET`); `[REDACTED: mixed-UOM sum]`.

## Read-Only Investigation of Sample Heat Costing Discrepancy
- Sample heat (`[REDACTED: heat ID and database record IDs]`) showed internal raw-material cost lines weighted-averaged and summed to `[REDACTED: total material cost]` using `WEIGHTED_AVG` basis.
- **Methodology & Physical Discrepancy Observed:**
  - Stored per-kg unit cost used `METAL_TAPPED` as the denominator, which exceeded the recorded solid charge weight (`[REDACTED: exact charge/tapped/casting weights & +4.8% mass variance]`) without recorded heel data, causing unit cost on tapped basis to be lower than solid-charge basis (`[REDACTED: exact ₹/kg rates and part unit/total costs]`).
  - Two additional reference rates cited during review could not be reproduced from stored inputs and remain open (`[REDACTED: reference ₹/kg figures]`).
  - Measure B (liquid heel) and Measure C (scrap credit) could not be computed due to missing heel columns in `007` and absence of approved scrap credit inputs.

## Not Executed / Pending Governance
- Boundary tests for Measures A, B, and C, WAC roll-forward checks, UI/API/report reconciliation, and formal reconciliation of conflicting heat reference costs.
- Proposed costing policy remains unapproved and was used as a validation specification only.
