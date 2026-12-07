> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/system_audit/API_SECURITY_AUDIT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `NOT_SUITABLE_FOR_PUBLICATION` (redact-only draft for management review; summarizes authentication design and internal security gaps without secret/exploit detail)

# API Security Audit (Phase 1) [Redacted Draft]

## Inventory & Coverage
- 116 operations across 20 versioned route groups (`GET /` and `GET /health` unauthenticated; protected routes enforce `require_permission` or `get_current_user_context`).

## Code-Level Authentication & RBAC Review (Read-Only)
- **Fail-Closed Design:** Production mode (`auth.py`) rejects `AUTH_PROVIDER=dev` and default `SECRET_KEY` at startup; unconfigured production provider returns HTTP 401 on protected routes. Verified checkout `SECRET_KEY` is non-default (`[REDACTED: exact key length]`).
- **Token Integrity:** Tokens use HMAC-SHA256 checked with `hmac.compare_digest` with configured expiry and unknown-role rejection (401). Actor IDs derive from verified token context rather than client headers.
- **Maker-Checker Enforcement:** Self-approval prevention implemented in services for GRN, material issue, waste, physical audit, material alias, item request, opening valuation, and heel verification (when recorder populated).

## Security Concerns & Backlog Items
- `D-012`: Purchase-order endpoints are non-persisted stubs returning fabricated responses.
- `D-003` / `D-013`: Passwordless development sign-in risk when combined with non-isolated database target configuration.
- `D-014`: Heel verification skips maker-checker check if no recorder is recorded.
- `D-015`: Config default (`AUTH_PROVIDER="dev"`) differs from docstring (`none`), though production startup check blocks `dev`.
- Provisional RBAC matrix (`security.py`) awaits formal Plant Head sign-off (`SW-02`).

## Not Executed (Blocked at Time of Audit)
- Live per-endpoint auth/403 sweep, token expiry, role escalation attempts, concurrency, and boundary sweeps were not executed in Phase 1.
