# Phase 2 independent re-verification report

Date: 2026-11-12. Verification only. No source, test, configuration, document or Git change was made in the target checkout, and no database was contacted. Statuses are PASS, FAIL, BLOCKED, NOT TESTED. "Executed" means a command was run in this session; "Inspected" means code was read, not run. **Production readiness is not claimed.**

Report location: this file is in the active worktree (`.claude\worktrees\material-management-impl-e89b77\docs\reports\role_based_qa\`), because edits to the target checkout from this session are write-guarded. Copy it to `C:\VSPL_MM\Material managment system\docs\reports\role_based_qa\` if you want it beside the earlier Phase 2 reports.

## 1. Repository identity and baseline
| Check | Status | Evidence |
|---|---|---|
| Path `C:\VSPL_MM\Material managment system`, branch `main` | PASS | executed `git branch --show-current` |
| HEAD `b68cda6e489298bcc7b0cf744f4ab53f5e8ebe0b` | PASS | executed `git rev-parse HEAD`, exact match |
| Staging area empty | PASS | `git diff --cached --name-only` returned nothing |
| Working tree: 144 entries (60 modified, 84 untracked) | PASS (consistent) | executed `git status --short`; the closure audit records 144 current entries, and the count was still 144 after all my test and build runs |
| Every one of the 127 recorded baseline entries preserved | **NOT TESTED** | the list of the 127 baseline entries is not available to this session (no snapshot file exists; only counts are recorded in the reports). Only counts and timestamps could be checked. My own earlier 54-entry list from 2026-11-07 is obsolete, because those files were committed afterwards (HEAD moved) |
| New or changed files after the previous closure audit | PASS | no file in the repository (including inside untracked directories) is newer than `PHASE_2_FINAL_AUDIT.md` (2026-11-12 13:30:50); deletions cannot be detected this way |

## 2. Files inspected
Backend: `app/core/auth.py`, `app/core/security.py`, `app/core/config.py`, `app/api/v1/endpoints/grn.py`, `app/db/*` references; tests `test_grn.py`, `test_security_routes.py` (revocation, logout, missing-GRN, Admin policy tests), `test_security_remediation.py` (run), `test_health.py` (run), `conftest.py`. Frontend: `src/api/client.ts`, `client.auth.test.ts`, `src/App.tsx`, `components/SignInModal.tsx`, `src/auth/permissions.ts`, `api/mockHandler.ts`. Reports: `PHASE_2_SECURITY_REGRESSION_HARDENING_REPORT.md`, `PHASE_2_FINAL_AUDIT.md`.

## 3. Exact commands and results (all executed)
Backend commands ran from `backend\` with `DATABASE_URL=sqlite:///:memory:` set in the shell, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`.

| # | Command | Exit | Result |
|---|---|---|---|
| 1 | `pytest tests/test_grn.py -p no:cacheprovider -q -rA` | 0 | **7 passed**, 0 failed, 0 skipped: `test_grn_creation_and_approval_lifecycle`, `test_grn_external_vendor_mandatory_rate_rule`, `test_grn_duplicate_invoice_warning_flag`, `test_grn_intra_document_duplicate_lines_warning`, `test_internal_grn_sourcing_and_stock_impact`, `test_grn_gst_rate_separation_and_non_blending`, `test_admin_cannot_create_grn_without_receipt_create` |
| 2 | `pytest tests/test_security_routes.py -k "revocation or logout or missing_record or token_revocation"` | 0 | **11 passed**, 823 deselected: logout 401/forged-header/role-matrix cases, `test_logout_revokes_bearer_token_and_blocks_replay`, `test_token_revocation_isolates_distinct_tokens_and_stays_rejected`, `test_revocation_registry_prunes_expired_entries_and_remains_bounded`, `test_grn_missing_record_permissions_and_404_responses` |
| 3 | `pytest tests/test_security_routes.py tests/test_security_remediation.py tests/test_grn.py tests/test_health.py -p no:cacheprovider -q -rfEs` | 1 | **855 passed, 1 failed, 0 skipped**. The failure: `test_security_routes.py::test_admin_holds_administrative_permissions_only_and_no_role_defaults` (QA-05) |
| 4 | `node --test src/api/client.auth.test.ts` (in `frontend\`) | 0 | **8 passed**, 0 failed, 0 skipped |
| 5 | `npm run lint` | 0 | 41 warnings, **0 errors** (oxlint) |
| 6 | `npm run test` | 0 | **62 passed**, 0 failed, 0 skipped |
| 7a | `npx tsc -b` | 0 | passed, no type errors |
| 7b | `npx vite build --outDir <scratch> --emptyOutDir` | 0 | built in 403 ms |

**Deviation:** the literal `npm run build` was **not run**, because it writes `frontend/dist`, which would overwrite existing files. Steps 7a and 7b are its two halves, with the output redirected to a scratch directory; `frontend/dist` still holds 6 files. Treat `npm run build` as **NOT TESTED** as written and the equivalent as PASS.

## 4. Backend security findings
| Item | Status | Basis |
|---|---|---|
| Fail-closed when authentication fails (default provider `none`; any bad token returns no identity; protected routes return 401) | PASS | inspected `auth.py`, plus executed role-matrix and logout tests |
| Token type | n/a | tokens are HMAC-signed development tokens (`dev1.<payload>.<signature>`), **not JWTs**. A production provider is unapproved |
| Signature, expiry and unknown-role checks; constant-time compare | PASS | inspected |
| Credential login `POST /auth/login` | PASS (fails closed) | inspected: always HTTP 501 "not configured" |
| Logout and revocation: `POST /auth/logout` revokes by token hash and `jti`; the revoked token is rejected (401) on repeat; another token of the same role and another role stay valid | PASS | executed tests 2 and 3 |
| Registry pruning and bounded size (`_MAX_REVOKED_TOKENS` = 10000, expired entries removed on every lookup) | PASS | executed (`test_revocation_registry_prunes_expired_entries_and_remains_bounded`) |
| Behaviour after process restart and with multiple workers | NOT TESTED (by code: **limitation**) | the registry is two in-memory dictionaries; a restart clears it, workers do not share it, so a logged-out token becomes valid again after a restart until its own expiry (default 480 minutes). Not exercised against a live restart |
| Identity-header spoofing and query-parameter role overrides | PASS | inspected: no `X-User-*` or query input reads identity anywhere in `app/`; executed `test_forged_identity_headers_never_authenticate` |
| Role defaults or synthetic Admin in the backend | PASS | inspected: `get_current_user_context` returns 401 when the provider returns nothing |
| `security.py` and role permissions unchanged by Phase 2 | PASS | last modified 2026-11-05 14:36; `git diff` shows only the earlier baseline change (32 insertions, 2 deletions) |
| Observation (not a Phase 2 item): `AUTH_PROVIDER` defaults to `dev` in `config.py:20`; the UAT startup guard in `auth.py:191-202` still matches substrings (`"5434"` or the sandbox name) and now also embeds a literal Supabase project identifier in the source | noted | inspected, unchanged |
| Observation: when the registry exceeds the cap, the entry with the earliest expiry is evicted, which would silently un-revoke that token (only at more than 10,000 live revocations) | noted | inspected |

## 5. Frontend authentication findings
| Item | Status | Basis |
|---|---|---|
| No synthetic Admin or demo token when the backend fails (`devLogin` throws; no mock) | PASS (code and tests) | inspected `client.ts:118-136`; executed the 8 tests (unavailable backend and HTTP 500 both reject with no token). **Not re-tested in a browser** |
| Credential login reports unavailable authentication honestly (501 message propagated; the modal and `App.tsx` rethrow and show the error) | PASS (code and tests) | inspected `SignInModal.tsx:134-152`, `App.tsx:90-108`; executed test for HTTP 501 |
| Invalid (401), expired and unavailable authentication never creates a user; 401 clears the stored token and raises `vspl:unauthorized` | PASS | executed tests; `fetchCurrentUser` returns null |
| Logout sends the bearer token to `/api/v1/auth/logout` and clears local state even if the request fails | PASS | executed (`signOut sends bearer token…`) |
| Auth routes are excluded from the mock fallback | PASS | inspected `client.ts:66,78,87` |
| Protected navigation follows the backend model: a mirror of the permission matrix (`auth/permissions.ts`) drives module access | PASS for module access | executed a comparison: the frontend mirror equals the backend matrix for all 5 roles (20, 13, 11, 31, 25 permissions, no differences). It is a hand-maintained copy with no sync mechanism |
| Action-level buttons follow backend permissions | NOT TESTED | no browser run this session; the earlier role QA found buttons shown regardless of role (QA-01) |
| No unauthorized role fallback | PASS (code) | inspected `App.tsx` auth state (signed-out on any failure) |
| **Non-auth mock fallback removed** | **FAIL (still present, as documented)** | `client.ts:77-88` still calls `handleMockRequest` in non-production builds for non-auth routes on 404, 405, 5xx, HTML or network errors, and `mockHandler.ts` still has POST and PUT handlers. In addition, a production build output still contains the demo data (a demo heat number appears twice in the scratch bundle) |

## 6. GRN findings
| Item | Status | Basis |
|---|---|---|
| Create and submit run as Stores (autouse fixture `_authenticate_as_stores`, `test_grn.py:454`) | PASS | inspected and executed |
| Approval runs as Management (`management_headers` on all four `/approve` calls) | PASS | inspected (lines 77, 288, 343, 378) and executed |
| Maker-checker intact (creator and approver are different identities) | PASS | executed lifecycle tests; approval is not possible with the creating identity |
| Admin without `receipt:create` gets 403 on `POST /grn/` | PASS | executed `test_admin_cannot_create_grn_without_receipt_create` |
| Missing-GRN: permission first (403), then 404, across GET, submit, cancel, approve, reject, payment and reverse | PASS | executed `test_grn_missing_record_permissions_and_404_responses` |
| GRN accounting and business assertions unchanged | PASS (inspection) | `test_grn.py` differs from HEAD by 36 insertions and 3 deletions; the changes are the fixture and the new Admin test |
| Earlier role-QA finding QA-07 (`HTTPException` not imported in `grn.py`, causing a 500 on reject and payment) | PASS (fixed in the current code) | `grn.py:7` now imports `HTTPException`; the missing-GRN test covers reject and payment |

## 7. Git preservation and staging
Staged: 0 entries. HEAD matches. Entries: 144 (60 modified, 84 untracked), unchanged by this verification. I wrote only to my scratch directory and to the worktree's `docs/reports/`. No `git add`, `commit`, `checkout`, `stash`, `reset`, `fetch`, `pull`, `clean` or other mutating command was run; no `__pycache__` was written. The per-entry preservation of the 127 baseline entries is NOT TESTED (section 1).

## 8. Governance blockers
- **QA-05 (Admin permissions, including `STOCK_AUDIT_APPROVE`): BLOCKED, Management decision.** Reconfirmed in the code: Admin holds 25 permissions including `STOCK_AUDIT_APPROVE`, `VENDOR_MANAGE`, `ITEM_*` and `ALIAS_*`, and the repository's own policy test fails on exactly that (the sole failure in command 3). No code change was made.
- **QA-06 (opening-balance posting authority and opening-stock certification): BLOCKED, unresolved.** In the current tree only Management holds `OPENING_BALANCE_POST`; there is still no code gate, and decisions MGT-01 and MGT-02 remain open in the decision register. `opening_balances.py` is unmodified (2026-10-22).

## 9. Remaining technical limitations
1. Token revocation is process-local and non-persistent (section 4).
2. Credential authentication is unconfigured (`/auth/login` returns 501); no production identity provider is approved or verified.
3. The non-auth mock fallback is not removed and demo data still ships in a production bundle (section 5).
4. The frontend permission mirror is a manual copy that must be kept in step with `security.py`.
5. The repository's `conftest.py` does not force a test database (the isolation patch is not applied, `tests/isolation_guard.py` is absent). `test_health.py::test_health_endpoint_response_structure` issues a real `SELECT 1` through the application engine, so without a shell override it would use the database named in `backend/.env`. The Phase 2 reports do not say how isolation was ensured for their runs, so whether those runs touched a real database is **NOT TESTED**. My runs forced in-memory SQLite.
6. The lint run has 41 warnings (0 errors); `npm run build` as written was not run (section 3).
7. Browser behaviour (sign-in, logout, action buttons) was not re-tested.
8. Not performed, by design: production database access, migrations, inventory, GRN, costing or ledger posting.

## 10. Differences from the previous reports
- **Reproduced exactly:** GRN 7/7; four-file suite 855 passed and 1 failed (same test); `client.auth.test.ts` 8/8; frontend 62/62; lint exit 0; build steps exit 0; HEAD, empty staging area and 144 entries; the limitations list; the QA-05 failure explanation.
- **Not reproduced as stated:** (a) the closure audit's "all 127 baseline entries preserved" cannot be confirmed independently (no list; counts consistent); (b) `npm run build` was split to avoid overwriting `dist`, so its exact "Exit 0 (471ms)" was not reproduced (the equivalent ran in 403 ms); (c) the "247 targeted subset" cannot be reproduced because its selector is not recorded; my own targeted selection (11 tests) passes.
- **Not mentioned in the Phase 2 reports:** the production bundle still contains the demo data; the test-database isolation gap; the hard-coded Supabase project identifier in `auth.py`; the cap-eviction un-revocation edge case.
- **Earlier role-QA defects now resolved in code:** QA-02 (synthetic Admin on login failure), QA-03 (no server-side logout), QA-04 (credential form ignoring credentials), QA-07 (missing `HTTPException` import). Open: QA-01 (action-level gating, unverified), QA-05, QA-06.
- No claim in the two Phase 2 reports was found to contradict the current implementation, tests or Git state, other than the unverifiable items above.

## 11. Final status and recommended next action
**Phase 2: technically verified, with governance blockers open.** Technical scope (fail-closed authentication, server-side logout and revocation within its stated limits, GRN regression hardening, frontend fail-closed behaviour): PASS on executed tests and inspected code. QA-05 and QA-06: BLOCKED. Production readiness: **NOT CLAIMED.**

Recommended next action: obtain the management decisions (MGT-01, MGT-02, the role matrix and the opening-balance gate); keep a copy of the baseline `git status --short` list next time so per-entry preservation can be proven; apply the test-isolation patch (or require the `DATABASE_URL` override) before the next backend run; then plan removal of the non-auth mock fallback and the bundled demo data.
