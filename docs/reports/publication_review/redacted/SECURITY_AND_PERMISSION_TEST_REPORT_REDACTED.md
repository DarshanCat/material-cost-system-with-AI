> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/SECURITY_AND_PERMISSION_TEST_REPORT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `NOT_SUITABLE_FOR_PUBLICATION` (redact-only draft for internal review; details pre-fix auth/guard weaknesses and route response map)

# Security and Permission Test Report [Redacted Draft]

**Scope:** 35 parameter-free GET endpoints checked as anonymous and across the 5 application roles (`Stores`, `Foundry`, `Purchase`, `Management`, `Admin`) — 210 read-only requests evaluated against `ROLE_PERMISSIONS`.

## Summary Results
- **Unauthenticated access:** Protected GET endpoints returned HTTP 401; only health/auth-status routes were open.
- **Authenticated `/auth/me`:** Returned HTTP 200 across active role tokens.
- **Role checks:** Read-only role scoping matched `ROLE_PERMISSIONS` on sampled endpoints; `/heats` and `/costing/*` returned HTTP 500 on the sandbox due to schema lag (`AH-03`).
- **No role-switch escalation endpoint** was observed within the GET route set.

## Update (2026-11-07 — Sandbox Write Permission Observations)
- Unauthenticated creates returned 401; unauthorized role writes (e.g., Stores vendor create, Management GRN create, Stores approvals) returned 403.
- **Historical `AH-13` finding:** At inspection time, Admin could write vendor and item-request drafts contrary to least-privilege comments and `test_admin_holds_administrative_permissions_only_and_no_role_defaults` *(subsequently remediated in Phase 2B-2P)*.

## Untested Scope
- Live maker-checker self-approval via API, token tampering/expiration, repeated submissions, and user-management endpoints (unimplemented in UI/API).

## Security Findings Referenced
- `AH-01`: Snapshot data embedded in frontend production bundle.
- `AH-08`: Runtime UAT URL guard relies on substring matching.
- `AH-09`: Stale plaintext sandbox credential notice in setup documentation (`[REDACTED: document name & password note]`).
- Carried forward: `D-003` (environment isolation), `D-013` (dev sign-in exposure if reachable remotely).
