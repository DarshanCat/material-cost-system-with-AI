> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_API_VALIDATION_INVESTIGATION.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Historical Status:** Pre-Phase 2B-2P investigation based on code review and existing sandbox records.

# Phase 2B-2M: API Validation Investigation (`AH-14`, `AH-15`, `AH-16`) [Redacted Draft]

## Summary of Validated Gaps (Historical Baseline)
| Finding | Scope | Draft Impact | Ledger Impact | Severity | Status Note |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`AH-14`** | UOM mismatch on GRN (`line.uom_id != item.base_uom_id`) | Accepted invalid draft UOM | Mixed-UOM stock ledger corruption risk | **High** | **Remediated** for GRN & Excel preview in Phase 2B-2P / 2B-2S; shared validation inventory in `UOM_CONTROL_COVERAGE_MATRIX.md`. |
| **`AH-15`** | Unbounded future receipt date (`receipt_date`) | Accepted distant future dates; distorted numbering series | Misaligned `as_of_date` inventory/valuation queries | **Medium** | Open backlog (requires upper-bound schema validator). |
| **`AH-16`** | Extreme numeric quantity / rate overflow (`Numeric(15, 4)` overflow) | Unhandled SQL/DB exception returned bare HTTP 500 instead of HTTP 422 (rolled back safely) | No DB corruption; poor error handling | **Medium** | Open backlog (requires schema upper bounds & global DB `DataError` -> 422 handler). |

*(Exact API endpoint reproduction payloads and sandbox record identifiers redacted.)*
