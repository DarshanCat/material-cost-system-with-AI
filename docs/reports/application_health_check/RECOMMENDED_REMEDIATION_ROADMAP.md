# Recommended remediation roadmap (not approved, nothing implemented)

**P0: before any further sandbox testing**
1. AH-02: make the frontend show a visible error instead of substituting demo data, and remove the demo login fallback. Without this, test results can't be trusted.
2. AH-03 and system audit D-009: bring the sandbox schema in line with the code (an approved migration plan for 008 and the proposed 010 to 012 on the sandbox first), then re-check `/heats` and `/costing/*`.
3. Decide how write access to the sandbox backend should be granted for testing, so the blocked workflows can be exercised.

**P1: before any public or production frontend build**
4. AH-01: stop bundling `demoData.json`; confirm what the public Vercel build currently contains and whether business data has been exposed.
5. System audit D-003, D-013: separate configurations and credentials per environment.

**P2**
6. AH-08: parse host, port and database name in the UAT guard instead of substring matching.
7. AH-09: remove the plaintext password from the setup plan.
8. AH-07 and D-012: implement or clearly disable the purchase-order API.
9. AH-05: label form controls; AH-06 and AH-04: fix badges and static dashboard figures.

**P3**
10. AH-10, AH-11: duplicate requests; dev server address.

After P0, re-run this health check with synthetic data in the sandbox.
