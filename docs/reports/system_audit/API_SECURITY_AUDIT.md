# API security audit (Phase 1)

## Inventory
116 operations in the OpenAPI document across 20 route groups (see `ADMIN_MASTER_SYSTEM_AUDIT_REPORT.md`). Two operations (`GET /` and `GET /health`) were the only top-level routes with no dependencies; versioned routes were enumerated through OpenAPI.

## Design observations (from code, not from live requests)
- Authentication: `app/core/auth.py` fails closed with 401 when no production provider is configured. The dev provider is allowed only for ENVIRONMENT in {development, test}, and the app refuses to start with it in production.
- RBAC: permission matrix in `app/core/security.py`. Admin holds administrative and read-only permissions only.
- Earlier in this project, `GET /api/v1/items` and `GET /api/v1/item-codes/rules` returned 401 without credentials (observed on the local dev server, 2026-10-26).

## Code-level review of authentication and RBAC (Phase 3, read-only; no logins were performed)
Reviewed `app/core/auth.py`, `app/core/security.py`, `app/services/maker_checker.py`, the endpoint dependencies and the approval services.

**Sound**
- Identity comes only from a verified bearer credential; no `X-User-*` header, query or body field sets identity or role. Actor ids used in the services I checked come from the verified user (`user.user_id`), including heel verification.
- Tokens are HMAC-SHA256 signed, checked with `hmac.compare_digest`, with expiry (`ACCESS_TOKEN_EXPIRE_MINUTES`, default 480) and an unknown-role check that returns 401.
- Fail-closed design: no provider resolves to 401 on every protected route, and the app refuses to start in production with `AUTH_PROVIDER=dev` or the default `SECRET_KEY`. The checkout's `SECRET_KEY` is not the default (65 characters).
- Every versioned route file references `require_permission` or `get_current_user_context`; the route counts per file match the guard counts. `GET /health` is public, and `/health/db-check` requires `audit:read`.
- Role matrix: Admin holds only administrative and read-only permissions. Receipt, issue, waste and stock-adjust creation sits with Stores only, and approvals with Management only, so creator and approver are different roles for GRN, issue and waste by design.
- Maker-checker (creator cannot approve) is enforced in the services for GRN, issue, waste, physical audit, material alias, item request and opening valuation. Heel verification also blocks the recorder from verifying their own heel.

**Concerns** (see register D-012 to D-015)
- Purchase-order endpoints are stubs (D-012).
- Passwordless role selection in development, combined with the primary database (D-003, D-013).
- Heel verification skips the maker-checker test when no recorder is stored (D-014).
- `AUTH_PROVIDER` defaults to `dev` in `config.py:20`, while the `auth.py` docstring says the default is `none` (D-015).
- Ledger reversal (`ledger:reverse`, Management only) has no creator-versus-reverser check in the code paths I read. The business rule cited (L5) says "authorized supervisor", so this may be intended; it is noted, not rated.
- The role matrix is marked PROVISIONAL in `security.py` (pending Plant Head sign-off, backlog SW-02), so these permissions are not business-approved.

## Not executed
Per-endpoint valid/invalid/unauthenticated/forbidden sweep, JWT and token-expiry behaviour, session expiry, role self-escalation, client-supplied actor override, maker-checker self-approval, boundary and duplicate-request tests, route coverage percentage. These need an authorized test administrator identity on an isolated database, and none was set up. Status: BLOCKED.

## Findings
D-003 (primary database targeted from a development configuration), D-004, D-008 in `CRITICAL_DEFECT_REGISTER.md`.
