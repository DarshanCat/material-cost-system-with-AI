# Phase 2B-2M: costing status regression analysis

No costing formula or expected result was changed.

## Verdict
**An intentional domain-state change, not an accidental regression, but incompletely carried through.** Two older tests are stale; the status vocabulary is not consistently defined; and the policy behind it is not recorded as approved.

## Evidence (confirmed)
- A new, untracked module `app/services/heat_calculations.py` decides an overall costing status under a rule labelled FIN-DEC-06: `PROVISIONAL_HISTORICAL` for historical exceptions; `FINAL` when measures A, B and C are valued and the charge is fully backed by issues; `PROVISIONAL` when valued but not fully backed; `INCOMPLETE` when measure B lacks heel valuation, a heel is unverified, or measure A or B is not valued.
- The working-tree diff of `costing_service.py` removes the old default `heat_status = COMPLETE` and the rule that turned `COMPLETE` into `DENOMINATOR_UNAVAILABLE`, and instead uses `costing_measures.costing_status`. It also adds heel continuity logic labelled FIN-DEC-02.
- The decisions FIN-DEC-02 and FIN-DEC-06 are referenced in `docs/reports/external_review/` (the finance policy approval package and the business decision register).
- A new, untracked test file `tests/test_authoritative_costing_engine.py` covers this engine, and `CostingDashboard.tsx` already shows badges for `FINAL`, `PROVISIONAL` and `PROVISIONAL_HISTORICAL`.

## The two failing tests
- `test_heat_cost_uses_rates_as_of_heat_date` expects `COMPLETE`, gets `PROVISIONAL`. The test heat has no backing issues, which the new rule defines as provisional. Consistent with the new policy; the test is stale.
- `test_missing_metal_tapped_prevents_cost_per_kg` (`test_heat_costing.py:211`) expects `DENOMINATOR_UNAVAILABLE`, gets `INCOMPLETE`. The old, specific status was replaced by a general one.

## Remaining concerns
1. **Confirmed:** `HeatCostStatus` (`models/costing.py:59`) still lists only `COMPLETE`, `PARTIAL_COST`, `DENOMINATOR_UNAVAILABLE`, `INSUFFICIENT_COST_DATA`. The new statuses (`FINAL`, `PROVISIONAL`, `INCOMPLETE`, `PROVISIONAL_HISTORICAL`) are raw strings outside the enum, and `costing_service.py:900` compares against raw strings. The stored column defaults to `COMPLETE`.
2. **Suspected information loss:** `INCOMPLETE` replaces the specific "denominator unavailable" reason for a heat with no metal-tapped weight. The reason may survive in the measure-level status (`MISSING_TAPPED_WEIGHT` exists), but the heat-level status no longer says it. Not checked in the API response.
3. **Suspected:** historical records stored as `COMPLETE` and new records stored with the new vocabulary will coexist; the UI badge for `INCOMPLETE` was not found (only the three other statuses).
4. **Policy approval:** the earlier audit instructions describe the costing policy as proposed and unapproved. Implementing its status rules in the engine before approval means live outputs already follow an unapproved policy. I could not find a recorded approval.
5. **Unrelated to this change but related to costing:** the 500 on `/costing/heats` in the sandbox comes from the schema gap (AH-03).

## Recommendation
Do not change expected results to match the engine until finance confirms FIN-DEC-06. Then: add the new states to the enum and a database check; update the two stale tests to the approved statuses; keep a distinct reason code for missing tapped weight; add the `INCOMPLETE` badge; document the transition for stored `COMPLETE` records.

## Regression tests
Status matrix test (every combination of measure statuses to overall status), missing tapped weight keeps a distinct reason, unbacked issue gives `PROVISIONAL`, historical exceptions, UI badge mapping for every status, stored-record compatibility.

## Management decision
Is FIN-DEC-06 approved, and which statuses should reports and exports use?
