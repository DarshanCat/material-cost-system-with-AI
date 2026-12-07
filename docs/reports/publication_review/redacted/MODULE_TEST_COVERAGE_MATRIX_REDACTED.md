> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/system_audit/MODULE_TEST_COVERAGE_MATRIX.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Module Test Coverage Matrix (Phase 1) [Redacted Draft]

**Legend:** **Auto** = covered by offline in-memory suite at Phase 1 audit time (2026-11-05, main checkout); **Not run** = live DB write tests not executed.

| Module | Automated Coverage Status (2026-11-05) | Notes |
| :--- | :--- | :--- |
| Auth / RBAC | Partial | `test_every_route_is_classified` showed order-dependent failure (`D-004`) |
| Item master / codes / requests | Partial | Item update permission test failed (`D-001`) |
| Vendors | Auto only | — |
| Purchase orders | NOT IMPLEMENTED (stub) | Endpoints return stub responses without persistence (`D-012`) |
| GRN | FAILING (at 2026-11-05) | Failed due to Admin RBAC alignment (`D-001`, *subsequently addressed in worktree Phase 2B-2P*) |
| Material issues | Auto only | — |
| Waste | FAILING (at 2026-11-05) | Failed due to Admin RBAC alignment (`D-001`, *subsequently addressed in worktree Phase 2B-2P*) |
| Stock ledger | Partial | Live PostgreSQL trigger tests skipped (`D-006`) |
| Physical audit | FAILING (at 2026-11-05) | Failed due to Admin RBAC alignment (`D-001`, *subsequently addressed in worktree Phase 2B-2P*) |
| Opening balances / valuation | Partial | Live PostgreSQL test skipped |
| Costing | Auto only | Measures A/B/C and disputed heat cost not run live |
| Heats / heat reconciliation | Auto only | Liquid-heel scenarios not run live |
| Excel import | FAILING (at 2026-11-05) | Failed due to Admin RBAC alignment (`D-001`, *addressed in Phase 2B-2P/2B-2S*) |
| Dashboard / live inventory / reports | Partial | Frontend unit tests passed (48/48) |
| User management / Scrap & Returns / Reports & Analytics | NOT IMPLEMENTED (API) | No dedicated API endpoints observed |

- Frontend at 2026-11-05: 48/48 unit tests passed; 1 `tsc` error (`D-002`); browser walkthrough not completed in Phase 1.
