> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/END_TO_END_WORKFLOW_TEST_REPORT.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# End-to-End Workflow Test Report [Redacted Draft]

## Update (2026-11-07 — Authorized Sandbox API Cases: 31 Total)

| Area | Pass | Defect Found | Inconclusive | Blocked |
| :--- | :--- | :--- | :--- | :--- |
| Vendors (7) | 6 (valid create, duplicate 409, invalid GSTIN 422, empty name 422, unauth 401, Stores 403) | 1 (`AH-13` Admin write access) | — | — |
| Item requests (8) | 4 (create, invalid category 422, missing justification 422, Stores approve 403) | 1 (`AH-13` Admin write access) | 2 (submit 409; self-approval precondition 400) | 1 (`AH-17` approval 503 pending Migration `008`) |
| Draft GRN (16) | 12 (valid draft, invalid qty/decimals/item/lines/vendor/rate/GST checks, unauth 401, role 403 checks) | 3 (`AH-14` wrong UOM, `AH-15` future date, `AH-16` numeric overflow 500) | 1 (`AH-20` duplicate invoice warning) | — |
| **Total (31)** | **22** | **5** | **3** | **1** |

- **Reconciliation:** API responses and sandbox DB agreed on 3 synthetic vendors, 2 synthetic item requests, 4 draft GRNs, 4 GRN lines, and 0 ledger entries. Zero approvals or ledger postings occurred.
- **Self-approval maker-checker:** Not conclusively exercised via HTTP in the sandbox due to precondition status; unit tests for item-request self-approval passed.

## Workflow Status Summary
| Workflow | Result |
| :--- | :--- |
| D1 Purchase / receipt / GRN | Draft validation exercised; approval and ledger posting **not run** |
| D2 Material issue | **BLOCKED** (`/heats` 500 `AH-03`) |
| D3 Return scrap | **BLOCKED** |
| D4 Heat log | **BLOCKED** (`GET /heats` 500 on sandbox schema) |
| D5 Costing (Measures A, B, C) | **BLOCKED** (`/costing/heats` and `/costing/parts` 500) |
| D6 Inventory & ledger | Read-only checks only; reversals, negative stock prevention, and immutability not exercised |
| D7 Reports & dashboard | Views load; export buttons, filters, pagination, and static dashboard figures (`AH-04`) not cleared |

**Not implemented:** Purchase-order persistence (`D-012` / `AH-07`).
