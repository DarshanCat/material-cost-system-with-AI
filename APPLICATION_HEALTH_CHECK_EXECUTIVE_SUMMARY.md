# Application health check: executive summary (2026-11-07)

Technical health check only. Formal UAT remains NOT AUTHORIZED — PENDING MANAGEMENT APPROVAL. Nothing here is business acceptance or production readiness.

- **Technically healthy:** No. **Further sandbox testing:** yes, but only after the frontend's silent demo-data fallback (AH-02) is understood, and with the heat and costing 500s (AH-03) and the missing item-code registry (AH-17) expected.
- **Environment:** the running backend (UAT mode) is connected only to the local sandbox on 127.0.0.1:5434. The primary Supabase database was not contacted in this task.
- **Inspected:** 19 pages, 20 API route groups, 116 operations; 35 GET endpoints requested as six identities (210 requests).
- **Created in the sandbox (authorized):** 9 records (3 vendors, 2 item requests, 4 draft GRNs), 0 ledger entries, 0 items.
- **API cases run:** 31. Passed 22, defects 5, inconclusive 3, blocked 1.
- **Backend suite (SQLite):** 38 failed, 1293 passed, 16 skipped. Frontend: 48 of 48 unit tests pass, `tsc` has 1 error.
- **High:** AH-01 (business data in the production bundle), AH-02 (demo data shown for sandbox data), AH-03 (500 on heats and costing), AH-13 (Admin holds operational rights contrary to the stated policy and the repo's own test).
- **Medium:** UOM mismatch and a 2099 date accepted on a GRN draft, a 500 on a very large quantity, item approval blocked by migration 008.
- **Not run:** approvals and ledger posting, issues, waste, heats, costing, return scrap, exports, maker-checker self-approval, 1920×1080 and 1280×720 layouts.
- **Details:** `docs/reports/application_health_check/` (nine reports).
