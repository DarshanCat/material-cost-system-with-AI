# Phase 2B-2M: consolidated remediation plan (not approved, nothing implemented)

Formal UAT status: NOT AUTHORIZED. Sandbox and its nine synthetic records preserved. No approvals, postings, migrations or primary-database access in this phase.

## Confirmed versus suspected
| Item | Status |
|---|---|
| AH-13 Admin policy inconsistency | Confirmed (code, test, comment, dialog text disagree); intent largely supported by BUSINESS_RULES.md but unconfirmed by a person |
| AH-14 UOM mismatch | Confirmed at draft; posting effect suspected from code reading |
| AH-15 future date | Confirmed at draft; posting effect suspected |
| AH-16 quantity 500 | Confirmed; rate field exposure suspected |
| Migration 008 | Confirmed safe-looking for the sandbox by reading; apply not tested |
| Chain dependency (012 requires 011) | Confirmed |
| Test isolation | Mechanism confirmed; primary connection deliberately not exercised |
| Costing statuses | Intentional change confirmed by code and documents; enum/UI gaps confirmed; information loss suspected |
| Layout clipping (Item Approvals at 1280) | Confirmed |

## Prioritised plan
**P0: before more testing**
1. Test isolation (root cause in test-isolation report): force an explicit test database, reject remote hosts, move the two live-primary tests out of pytest. Dependency: none. Risk: touches `conftest.py`, which needs your permission. Tests: isolation tests.
2. AH-02: visible error instead of silent demo data; remove demo login fallback. (From the health check.)
3. Decide the Admin matrix and the migration path (below), because they gate everything else.

**P1: data integrity**
4. AH-14: reject UOM that is not the item's base UOM on every document; add a posting-time guard. Dependency: none. Risk: existing drafts with mismatched UOM (GRN 2) must be handled. Tests: per document type.
5. AH-15 and AH-16: date bounds and numeric bounds in schemas; global mapping of data errors to 422. Tests: boundary values.
6. Migration path: after approval and backup, apply 008, then decide on 009 to 012 for the sandbox (012 forces 009, 010 and 011; 011 alters the append-only ledger table). Re-check `/heats` and `/costing/*`. Change the loader pin to 008. Make the graph test independent of the working directory.

**P2: security and policy**
7. Admin matrix (security report): update `security.py`, the policy test, the dialog text and the vendor screen together, from one approved matrix.
8. AH-08 and AH-09: parse the UAT database URL; remove the stale password from the setup document.
9. AH-01: stop bundling the demo data; check the published frontend build.

**P3: costing and UI**
10. Costing: await FIN-DEC-06 approval, then add statuses to the enum, update stale tests, keep a distinct missing-denominator reason, add badge.
11. UI items (clipped table, small text, labels, dashboard figures, phase badges).

## Dependencies
Migration 008 → item approval and item-code tests. 009 → 010 → 011 → 012 chain → heat and costing pages and tests. Matrix decision → Admin tests, the 32 workflow tests that log in as Admin, and the sign-in text. FIN-DEC-06 approval → costing tests.

## Risks of implementation
- The 32 workflow tests depend on Admin permissions; changing the matrix will move them.
- Schema changes touch append-only tables.
- Tightening validation can reject data already in the sandbox and in imports.
- Existing sandbox records (GRN 2 and 4, vendor 3, request #2) are examples of invalid or out-of-policy data; they must stay as evidence until you approve cleanup.

## Management decisions required
1. Admin scope (approve item requests, aliases, physical audits? create item requests or manage vendors?).
2. Approval to apply migration 008 (and the 009 to 012 chain, or re-parenting 012) to the sandbox.
3. Whether the costing policy FIN-DEC-06 is approved.
4. Permission to edit `conftest.py` and the test configuration.
5. How to treat the public frontend build and its embedded demo data.
