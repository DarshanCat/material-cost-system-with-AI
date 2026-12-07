> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_CONSOLIDATED_REMEDIATION_PLAN.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Historical Status:** Phase 2B-2M planning document (`NOT AUTHORIZED` UAT baseline prior to 2B-2M..2B-2S execution).

# Phase 2B-2M: Consolidated Remediation Plan [Redacted Draft]

## Finding Status Summary (At Time of Phase 2B-2M)
- **`AH-13` (Admin RBAC):** Confirmed policy/code/UI mismatch *(subsequently remediated in Phase 2B-2P)*.
- **`AH-14` (UOM mismatch):** Confirmed at draft *(subsequently remediated for GRN & Excel preview in Phase 2B-2P / 2B-2S)*.
- **`AH-15` & `AH-16` (Future date & quantity overflow 500):** Confirmed; remains open for schema/exception hardening.
- **Test Isolation:** Root cause confirmed *(remediated via Phase 2B-2M patch)*.
- **Migrations (`008`–`012`):** Non-destructive review completed; unapplied in sandbox/primary.
- **Costing Statuses (`FIN-DEC-06`):** Code uses updated status strings outside model enum pending management sign-off.
- **Layout Clipping:** Confirmed minor table clipping on Item Approvals at `1280×720`.

## Prioritized Plan Outline
- **P0:** Test isolation (`conftest.py` + `isolation_guard.py` — completed in 2B-2M); eliminate silent demo fallback (`AH-02`); confirm RBAC & migration governance decisions.
- **P1:** Enforce UOM integrity (`AH-14` — completed for GRN in 2B-2P/2B-2S); add date/numeric schema bounds (`AH-15`, `AH-16`); align sandbox migrations after backup.
- **P2:** Harden UAT URL guard (`AH-08`), scrub setup doc credentials (`AH-09`), remove bundled demo data (`AH-01`).
- **P3:** Finalize `FIN-DEC-06` costing enum/UI alignment and resolve minor UI layout/accessibility polish items.

## Management Decisions Required
1. Final sign-off on Admin scope (`OPENING_BALANCE_POST` tracked separately in Phase 2B-2R).
2. Migration sequence approval for `008`–`012`.
3. Formal sign-off on `FIN-DEC-06` costing policy.
4. Handling of public frontend build demo snapshot (`AH-01`).
