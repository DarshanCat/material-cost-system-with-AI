> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/system_audit/CRITICAL_DEFECT_REGISTER.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `NOT_SUITABLE_FOR_PUBLICATION` (redact-only draft for management review; historical main-checkout defect list with hostnames, exploit details, and exact costs removed)

# Defect Register (Phase 1 System Audit, 2026-11-05) [Redacted Draft]

No `CRITICAL` defects were demonstrated in Phase 1, though authenticated, concurrency, costing, and live-PostgreSQL suites were largely unexecuted.

| ID | Module | Severity | Summary |
| :--- | :--- | :--- | :--- |
| `D-001` | Test suite / RBAC | HIGH | 32 workflow tests failed with 403 due to Admin role alignment *(resolved for 2B-2P matrix in worktree)* |
| `D-002` | Frontend build | HIGH | `npm run build` failed on TypeScript error (`currentUserId` scope in `HeatLogManagementView.tsx`) |
| `D-003` | Environment | HIGH | Main-checkout `.env` configured with `ENVIRONMENT=development` against `[REDACTED: primary managed PostgreSQL host]` |
| `D-004` | Test suite | MEDIUM | Order-dependent failure observed on `test_every_route_is_classified` |
| `D-005` | Frontend CSS | MEDIUM | Unstyled CSS classes flagged by `check:css` |
| `D-006` | Test coverage | MEDIUM | 16 live-PostgreSQL tests skipped when `TEST_POSTGRES_URL` unset |
| `D-009` | Schema / migrations | HIGH | ORM models reference columns requiring unpromoted migrations `010` and `012` |
| `D-010` | Test suite | MEDIUM | Append-only trigger test failed on empty ledger table |
| `D-011` | Costing | HIGH | Sample heat cost basis (`METAL_TAPPED` > charged weight) and alternate reference rates unreconciled (`[REDACTED: exact unit costs]`) |
| `D-012` | Purchase orders | HIGH | PO endpoints implemented as non-persisted stubs |
| `D-013` | Authentication | MEDIUM | Passwordless dev sign-in reliance on client host check poses elevation exposure if paired with remote access & dev DB config (`[REDACTED: exploit chain & account IDs]`) |
| `D-014` | Heat liquid heel | MEDIUM | Heel verification skips maker-checker check when recorder field is empty |
| `D-015` | Configuration | LOW | `AUTH_PROVIDER` default mismatch between `config.py` (`dev`) and `auth.py` docstring (`none`) |
| `D-007` | Frontend | LOW | `oxlint` warnings |
| `D-008` | API docs | LOW | OpenAPI schema omits explicit security scheme declarations |

*(Detailed endpoint reproduction payloads, hostnames, CORS origin details, and exact monetary figures redacted.)*
