# Module test coverage matrix (Phase 1)

Legend: **Auto** = covered by the existing in-memory suite (result shown). **Not run** = no test executed in this audit. Nothing here was exercised against a live database with writes.

| Module | API operations | Existing automated result | Audit status |
|---|---|---|---|
| Auth / RBAC | 3 (`auth`) | `test_security_routes` runs; route classification failed in full run (D-004) | Partial |
| Item master / item codes / requests | 5 + 3 + 9 | passes except `test_item_update_permissions` (D-001) | Partial |
| Vendors | 4 | no failures observed | Auto only |
| Purchase orders | 9 | no failures observed, but the endpoints are stubs (D-012) | NOT IMPLEMENTED (stub, no persistence) |
| GRN | 9 | 6 failures, 403 (D-001) | FAILING |
| Material issues | 7 | no failures observed | Auto only |
| Waste | 6 | 6 failures, 403 (D-001) | FAILING |
| Stock ledger | 6 | no failures observed; PG trigger tests skipped (D-006) | Partial |
| Physical audit | 5 | 7 failures, 403 (D-001) | FAILING |
| Opening balances / valuation | 3 | no failures observed; PG test skipped | Partial |
| Costing | 17 | no failures observed | Auto only; Measures A/B/C and `H-20261022-0001` not run |
| Heats / heat reconciliation | 10 + 6 | no failures observed | Auto only; liquid-heel scenarios not run live |
| Excel import | 3 | 9 failures, 403 (D-001) | FAILING |
| Dashboard / live inventory / reports | via ledger/costing | frontend unit tests 48/48 | Partial |
| User management, scrap and returns, reports and analytics | none found | n/a | NOT IMPLEMENTED (API); confirm in UI |

Frontend: 48 unit tests passed; type check 1 error (D-002); vite build OK to scratch directory; browser walkthrough of every page: Not run.
