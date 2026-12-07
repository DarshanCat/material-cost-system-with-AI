# Multi-role login and access-control QA report

Date: 2026-11-11. Controlled role-based QA, **not** formal UAT. Nothing was staged, committed, pushed or merged, and no application code was modified. Verdicts: PASS, FAIL, BLOCKED, NOT TESTED.

## 1. Environment and isolation
- **The earlier UAT environment was not available.** At the start the backend (port 8000), the frontend (5173) and the `vspl_mm_uat_sandbox` container were all stopped. **BLOCKED** for that environment. I did not start the sandbox and used no sandbox, UAT or production credentials. Supabase and the primary database were not contacted.
- **What I tested instead (isolated by construction):** a purpose-built local backend serving the real application code over an **in-memory SQLite database** with seed reference data only (8 departments, 7 UOMs), `ENVIRONMENT=test`, development token provider. The launcher asserts the application engine is SQLite before serving. Before shutdown I checked the processes' connections: **zero non-loopback connections** (PASS). All processes I started (two backends, the Vite dev server) were stopped afterwards.
- **Two code versions were tested through the API**, because they differ: the **main checkout working tree** (port 8000) and the **active worktree** (port 8001). The browser UI was tested only against the main-checkout code. Note: during this task the worktree's tracked files showed 18 modifications (for example `security.py`, `grn_service.py`, `ledger_service.py`, several tests) that I did not make; they appear to come from another session, and the "worktree code" below is that modified state.
- **Test accounts:** the five fixed development users created server-side by `/auth/dev-login` (no passwords, no real credentials). No accounts or role assignments were created or changed. No tokens or secrets appear in this report.
- The app's own health line shows `DEGRADED (DB: OFFLINE)` and `/health/db-check` returns 503 in this environment because the application's engine is SQLite; that is an artefact, not a defect.

## 2. Roles actually defined
Five: **Stores, Foundry, Purchase, Management, Admin** (`UserRole` in `security.py`). No other role exists. The 24-line "frontend role list" is the same five.

| Role | Dev account | Main working tree | Worktree |
|---|---|---|---|
| Stores | `usr_stores_01` | 20 permissions | 20 |
| Foundry | `usr_foundry_01` | 13 | 13 |
| Purchase | `usr_purchase_01` | 11 | 11 |
| Management | `usr_mgmt_01` | 31 | 30 |
| Admin | `usr_admin_01` | **25** | **14** |

The Admin sets differ. Main tree: Admin additionally holds `ITEM_CREATE/UPDATE/APPROVE/REJECT`, `ITEM_REQUEST_CREATE/SUBMIT/CANCEL`, `VENDOR_MANAGE`, `ALIAS_CREATE/APPROVE/DEACTIVATE`, `STOCK_AUDIT_APPROVE`. Worktree: Admin holds `USER_MANAGE`, `AUDIT_READ`, `OPENING_BALANCE_POST` and read permissions only, which matches the description in `docs/reports/phase_2b2p/PHASE_2B2P_P0_REMEDIATION_REPORT.md`. The main tree does not match that report.

## 3. Login testing
| Test | Result |
|---|---|
| Login succeeds for each role (API, 5 of 5) | **PASS** (HTTP 200) |
| Identity correct: `/auth/me` returns `usr_*_01`, correct role and department (API) | **PASS** ×5 |
| UI sign-in through the app's own dialog shows the right user and the server confirms it | **PASS** ×5 (Stores, Foundry, Purchase, Management, Admin) |
| Refresh keeps the session (token in `sessionStorage`) | **PASS**; the header shows "Guest" for about 1.5 s before identity is restored (QA-08) |
| UI sign-out clears the client token and shows Guest | **PASS** |
| Sign-out invalidates the session on the server | **FAIL** (QA-03): the old token still returned 200 after sign-out; there is no logout or revoke endpoint |
| Unknown or empty role at login | **PASS** (400) |

## 4. Authorization matrix (API; main tree, 117 operations, each requested as anonymous and as all five roles)
Method: GET with placeholder ids; non-GET with placeholder id 999999999 and an empty body (permission is checked first, so a permitted caller gets 404 or 422). Expected results were derived from each route's `require_permission` dependency and compared with the live status.

- **Mismatches between live status and the code-derived permission map: 0** (main tree 117 operations; worktree 97). **PASS**
- **Unauthenticated requests: 401** on every protected operation; only `/` , `/health` and `/auth/status` are open. **PASS**
- **Insufficient permission: 403** in every case checked. **PASS**
- 5xx findings: `POST /grn/{id}/reject` and `POST /grn/{id}/payment` return 500 for Management (QA-07). `/health/db-check` 503 is the environment artefact.

Module access (R = read operations permitted, W = write operations permitted by the permission check; main tree):

| Module (ops R/W) | Stores | Foundry | Purchase | Management | Admin |
|---|---|---|---|---|---|
| costing (13/4) | none | none | none | R13 W4 | R13 W0 |
| grn (2/7) | R2 W3 | none | R2 W0 | R2 W4 | R2 W0 |
| heats (5/5) | R5 W0 | R5 W5 | none | R5 W5 | R5 W0 |
| issues (2/5) | R2 W3 | R2 W0 | none | R2 W2 | R2 W0 |
| waste (2/4) | R2 W2 | none | none | R2 W2 | R2 W0 |
| purchase-orders (2/7) | R2 W3 | none | R2 W0 | R2 W4 | R2 W0 |
| opening-balances (1/2) | none | none | none | R1 W2 | none |
| physical-audits (2/3) | R2 W2 | R2 W0 | R2 W0 | R2 W1 | R2 W1 |
| vendors (2/2) | R2 W0 | none | R2 W2 | R2 W0 | R2 W2 |
| items (4/1) | R4 W0 | R4 W0 | R4 W0 | R4 W1 | R4 W1 |
| item-requests (3/6) | R2 W4 | R2 W4 | R2 W4 | R3 W6 | R3 W6 |
| ledger (5/1) | R5 W0 | R5 W0 | R5 W0 | R5 W1 | R5 W0 |
| reconciliation (2/4) | R2 W0 | R2 W3 | none | R2 W4 | R2 W0 |
| material-aliases (1/4) | R1 W2 | R1 W1 | R1 W0 | R1 W4 | R1 W4 |
| user / role management | NOT IMPLEMENTED: the `user:manage` permission exists (Admin) but no route or screen uses it |
| Reports | NOT IMPLEMENTED as a module |

Worktree differences: Admin has no write access outside opening balances (R-only elsewhere); Management cannot post opening balances; Admin can.

Key operations (anon / Stores / Foundry / Purchase / Management / Admin), main tree: `POST /opening-balances/post` 401/403/403/403/**422**/403; `POST /costing/runs` 401/403/403/403/**200**/403; approve GRN, issue, waste 401/403/403/403/404/403; approve item request 401/403/403/403/404/404; `POST /vendors` 401/403/403/422/403/**422**; `POST /grn/` 401/422/403/403/403/403. (422 or 404 means the permission check passed and the probe was rejected for its invalid body or id.)

## 5. Negative security tests
| Test | Result |
|---|---|
| Garbage bearer, Basic scheme, no credential: 401 | **PASS** |
| Forged role in the token payload with the original signature: 401 (API and browser) | **PASS** |
| Payload edited with the signature stripped, or another token's signature, or an unknown role: 401 | **PASS** |
| Edited (past) expiry with the original signature: 401 | **PASS** (signature check). A genuinely expired but validly signed token cannot be minted without the secret: **NOT TESTED** live; covered by repository tests only |
| Spoof headers `X-User-Id` / `X-User-Role` and `?role=Admin` do not change identity or grant access (403 or 401) | **PASS** |
| Tampered token placed in browser storage: the app discards it and shows Guest | **PASS** |
| Frontend role state cannot grant backend permissions | **PASS** (identity and role come from the verified token; every restricted call returned 403) |
| Authentication failure never falls back to a synthetic Admin | **FAIL** (QA-02) |
| Demo login / role switching only in development | **PASS by code** (`SignInModal.tsx:96` gates the switcher on `import.meta.env.DEV`; `client.ts:104,119` throw in production builds; `auth.py` refuses to start with the dev provider in production). A production build was **NOT TESTED** in a browser |
| Restricted UI actions hidden or disabled | **FAIL** (QA-01) |
| Admin permissions follow least privilege | **FAIL** for the main tree (QA-05); the worktree matches the stated policy |
| `OPENING_BALANCE_POST` blocked pending governance | **FAIL** in both versions (QA-06) |
| A user cannot approve their own transaction (maker-checker) | **NOT TESTED — MUTATION REQUIRES AUTHORIZATION** (code and repository tests only) |

## 6. UI role walk-through (main code, 19 pages per role)
Every role sees **all 19 sidebar modules, and so does a signed-out Guest** (navigation is not role-filtered). Backend denials are shown cleanly where the page reads data (for example Stores on Costing: "Access denied: Role 'Stores' lacks permission 'costing:read'"; Foundry on Vendor Master). The create and approve buttons are shown regardless of role, for example Foundry, Purchase, Management and Admin all see "New GRN Entry", "Create Issue Slip" and "New Waste Entry"; Admin sees "Execute Costing Run"; Stores, Foundry, Purchase and Management see "Register New Vendor" or "Create Purchase Order". I did not click any action button.

## 7. Defects
| ID | Severity | Type | Finding |
|---|---|---|---|
| QA-01 | Medium | UI / access | Action buttons and all modules are visible irrespective of role; the backend returns 403, so this is a hiding and least-privilege signal failure, not a bypass |
| QA-02 | High | Security (dev build) | When the server login fails, the dev frontend signs the user in as a synthetic identity (a simulated 503 produced `usr_admin_01` with a `mock_demo_…` token); the server rejects that token (401) but the UI shows Admin with no error. `client.ts:103-123`; production builds throw |
| QA-03 | Medium | Security | Sign-out does not invalidate the session; no logout or revoke endpoint; token lifetime defaults to 480 minutes |
| QA-04 | Medium | Security (dev build) | "Standard Credential Login" ignores the username and password and signs in as whichever role is chosen in a dropdown (`SignInModal.tsx:122-127`) |
| QA-05 | High | Authorization | Main-tree Admin holds 25 permissions including master-data creation and approval; the remediation report says Admin is administrative-only and the worktree implements that |
| QA-06 | High | Governance | `OPENING_BALANCE_POST` is held by Management (main) or Admin (worktree) with no governance gate; the permission check passed (422) for the holder. Documents conflict on who holds it (Phase 1A: Management; Phase 2B-2P: Admin) |
| QA-07 | Medium | Functional | `grn.py:182,197` uses `HTTPException` without importing it; `POST /grn/{id}/reject` and `/payment` return 500 (NameError) for a missing GRN. Confirmed from the backend log; main tree only |
| QA-08 | Low | UX | Header shows "Guest" for about 1.5 s after a refresh |
| QA-09 | Info | Coverage | No user-management or reports module exists |

## 8. Deviations and honesty notes
- **Three non-GET probes succeeded** in the throwaway in-memory databases (both code versions): `POST /costing/runs` (Management, 200, created run `CRUN-20261111-0001` over zero items), `POST /reconciliation/run` (Foundry and Management, 201) and `POST /item-codes/preview` (all roles, 200, a preview). My probes were meant to be non-mutating; these accept an empty body. They touched only the discarded in-memory databases, and none of the transaction types you excluded (GRNs, issues, opening balances, ledger, item or vendor masters, purchase orders) was created.
- UI testing used the main-checkout code only; the API results for the worktree code come from its own isolated backend.
- Not tested: approvals and posting, expired-but-valid tokens, a production browser build, Excel imports, exports.

## 9. Overall assessment
Backend authentication and authorization behave consistently with the code-derived permission map in both versions (0 mismatches over 214 role-by-operation probes, anonymous 401, forbidden 403, forged tokens rejected, spoofed headers ignored). The weaknesses are around that core: no server-side logout, a development frontend that can display a synthetic Admin when login fails, buttons shown to roles that cannot use them, an Admin role that differs between the two code states and from the stated policy, and an opening-balance permission with no governance gate. Not suitable for any broader role-based testing until QA-02, QA-05 and QA-06 are decided. This is controlled QA, not UAT approval.
