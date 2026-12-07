# Security and permission test report

Scope: 35 parameter-free GET endpoints requested as anonymous and as the development users Stores, Foundry, Purchase, Management and Admin (210 requests, reads only). Compared by eye against `ROLE_PERMISSIONS` in `app/core/security.py`; no automated expected-versus-actual script was run.

## Results
- **Anonymous:** 401 on 33 endpoints; 200 only on `/auth/status` and `/health`.
- **Authenticated:** `/auth/me` returns 200 for every role.
- **Matrix checks that matched:** Foundry 403 on `/grn/`, `/vendors`, `/waste/`; Purchase 403 on `/waste/`, `/issues/`, `/heats`; Stores 403 on every `/costing/*`; Admin 403 on `/opening-balances/template` while Management gets 200; Admin and Management reach `/health/db-check`, others get 403.
- **Errors:** `/heats` returned 500 for four roles, `/costing/heats` and `/costing/parts` 500 for Management and Admin; `/costing/runs/compare` and similar returned 422 for missing parameters (expected).
- No role-switch or privilege-escalation endpoint was found in the GET set.

## Update 2026-11-07: write-path permission checks (sandbox)
- Anonymous create: 401 (vendors, GRN). Stores create vendor: 403. Management create GRN: 403. Stores approve a request or GRN: 403.
- **Admin create vendor and item request: 201.** The current `ROLE_PERMISSIONS` gives Admin those rights (AH-13), but the code comment and the repo test `test_admin_holds_administrative_permissions_only_and_no_role_defaults` say otherwise. The earlier comparison in this report was against the matrix as I first read it; Admin results should be re-read against the current set.

## Not tested (blocked)
Maker-checker self-approval, creation by an unauthorized role, session expiry, token tampering, repeated submissions, invalid payloads, the Admin user-management area (none exists in the UI or API).

## Findings
- AH-01: business data embedded in the production bundle (information disclosure).
- AH-08: UAT isolation guard uses substring matching.
- AH-09: stale plaintext sandbox password in repository documentation.
- Carried over from the system audit: D-003, D-013.
