> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_COSTING_REGRESSION_ANALYSIS.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Governance Note:** Costing policy decisions (`FIN-DEC-02`, `FIN-DEC-06`) remain unapproved (`PENDING_MANAGEMENT_APPROVAL`).

# Phase 2B-2M: Costing Status Regression Analysis [Redacted Draft]

## Verdict
- An intentional domain-state transition rather than an accidental calculation regression, but incompletely reflected across schema enums, UI badges, and two older unit tests. Underlying policy approval remains unrecorded.

## Key Technical Findings
- `heat_calculations.py` and `costing_service.py` emit status strings aligned with unapproved draft rule `FIN-DEC-06` (`FINAL`, `PROVISIONAL`, `INCOMPLETE`, `PROVISIONAL_HISTORICAL`), replacing older status defaults (`COMPLETE`, `DENOMINATOR_UNAVAILABLE`).
- `HeatCostStatus` enum in `models/costing.py` still defines only legacy enum values, leaving new values outside ORM enum constraints.
- Two legacy costing tests fail against the updated status vocabulary (`test_heat_cost_uses_rates_as_of_heat_date`, `test_missing_metal_tapped_prevents_cost_per_kg`).
- An `INCOMPLETE` badge was missing from `CostingDashboard.tsx`, and missing-denominator specificity may require preservation at measure level.

## Recommendation
- Hold expected-result updates until Finance/Management confirms `FIN-DEC-06`. Upon approval, align `HeatCostStatus` enum, DB check constraints, UI status badges, and regression tests.
