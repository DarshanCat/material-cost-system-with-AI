# End-to-end workflow test report

## Update 2026-11-07: writes authorized, 31 API cases run in the sandbox

| Area | Pass | Defect found | Inconclusive | Blocked |
|---|---|---|---|---|
| Vendors (7) | 6: create x2, duplicate name 409, bad GSTIN 422, empty name 422, anonymous 401, Stores 403 | 1: Admin can create (AH-13) | | |
| Item requests (8) | 4: create, bad category 422, missing justification 422, Stores approve 403 | 1: Admin can create (AH-13) | 2: Admin submit returned 409; self-approval attempt hit "not submitted" (400) | 1: approval returns 503 (AH-17) |
| Draft GRN (16) | 12: valid draft (KG 100 at 50, GST 18%), qty 0 and negative 422, 6 decimals 422 (limit 4 for KG), unknown item 404, no lines 422, missing vendor 422, missing rate 422, GST 150% 422, anonymous 401, Management create 403, Stores approve 403 | 3: wrong UOM accepted (AH-14), 2099 date accepted (AH-15), quantity 10^15 gives 500 (AH-16) | 1: duplicate invoice (AH-20) | |
| **Total (31)** | **22** | **5** | **3** | **1** |

Reconciliation: after the run the API and the sandbox database agree on 3 vendors, 2 item requests, 4 GRN headers, 4 GRN lines and 0 ledger entries. No approval or ledger posting was performed.

**Self-approval (maker-checker) was not conclusively tested.** The Admin request #2 could not be submitted (409) and so could not be approved; the repo's own test for self-approval of an item request passes.

| Workflow | Result |
|---|---|
| D1 Purchase / receipt / GRN | Draft creation and validation tested (above); approval and ledger traceability **not run** |
| D2 Material issue | **BLOCKED**; the heat reference list also returns 500 (AH-03) |
| D3 Return scrap | **BLOCKED** |
| D4 Heat log | **BLOCKED**; `GET /heats` returns 500 on this sandbox |
| D5 Costing (Measures A, B, C) | **BLOCKED**; `/costing/heats` and `/costing/parts` return 500 |
| D6 Inventory and ledger | Read only: balances page shows KG 0.0000 with 0 journal entries; the ledger endpoints return empty 200s. Reversals, negative-stock prevention and immutability not exercised |
| D7 Reports and dashboard | Pages load. Export buttons, filters, search, sorting and pagination were not exercised. The dashboard's "~741 Items" figure contradicts the sandbox (AH-04) |

**Tested and passed:** page rendering (19 of 19, no JavaScript errors) and read-only API access control.
**Tested and failed:** `/heats`, `/costing/heats`, `/costing/parts` (500).
**Blocked:** everything that creates or approves a record.
**Not implemented:** purchase-order persistence (system audit D-012).
**Not tested:** exports, filters, pagination, 1920×1080 and 1280×720 layouts, session expiry, repeated clicks, large values.
