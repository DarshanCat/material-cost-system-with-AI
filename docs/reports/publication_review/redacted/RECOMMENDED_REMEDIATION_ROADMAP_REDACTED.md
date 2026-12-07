> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/RECOMMENDED_REMEDIATION_ROADMAP.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Status Preserved:** Draft remediation priorities from 2026-11-07 prior to Phase 2B-2M..2B-2S fixes.

# Recommended Remediation Roadmap [Redacted Draft]

**P0: Before Further Sandbox Testing**
1. **`AH-02`:** Replace silent demo-data substitution with explicit error UI and remove demo login fallbacks so test behavior reflects true backend state.
2. **`AH-03` / `D-009`:** Align sandbox schema migrations (`008` and approved `010`–`012` sequence) cleanly on sandbox first, then re-verify `/heats` and `/costing/*`.
3. **Sandbox write-testing governance:** Formalize authorized test identity scoping for blocked workflows.

**P1: Before Any Public or Production Frontend Build**
4. **`AH-01`:** Remove static bundling of `demoData.json` from production build artifacts and verify public deployments do not retain snapshot data.
5. **`D-003` / `D-013`:** Strictly isolate per-environment configuration and credentials so non-production environments never point to production data stores.

**P2: Security Hygiene, Validation & Functional Gaps**
6. **`AH-08`:** Replace substring URL validation in UAT startup guard with structured host/port/database parsing *(test isolation guard implemented in Phase 2B-2M; runtime auth guard remains recommended)*.
7. **`AH-09`:** Scrub stale plaintext sandbox password references from internal setup documentation.
8. **`AH-07` / `D-012`:** Implement or explicitly disable purchase-order stub routes.
9. **`AH-05` / `AH-06` / `AH-04`:** Add accessible form labels, normalize phase badges, and remove static dashboard figures.

**P3: Performance & Dev Tooling**
10. **`AH-10` / `AH-11`:** Investigate duplicate dev-mode requests and dev server host binding.
