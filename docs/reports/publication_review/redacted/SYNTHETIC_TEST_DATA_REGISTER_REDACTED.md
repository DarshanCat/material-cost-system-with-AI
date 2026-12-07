> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/SYNTHETIC_TEST_DATA_REGISTER.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Synthetic Test Data Register [Redacted Draft]

**Scope:** Written solely to `[REDACTED: local UAT sandbox PostgreSQL instance]` via the sandbox-bound backend (`[REDACTED: local process PID and port]`) after verifying zero connection to primary databases. Authorized on 2026-11-07 using synthetic test role sessions (`[REDACTED: dev user IDs]`). No approvals or ledger postings occurred.

**Records Created:** 9 synthetic records total — 0 ledger entries, 0 approved material items.

| Entity Kind | Count | State | Notes |
| :--- | :---: | :--- | :--- |
| Synthetic Vendors | 3 | Active (sandbox only) | 2 via Purchase; 1 via Admin (`AH-13` historical check) |
| Synthetic Item Requests | 2 | 1 Submitted, 1 Draft | Approval blocked by HTTP 503 (`AH-17` Migration `008`) |
| Synthetic GRN Drafts | 4 | Draft (unposted) | Valid draft (1); `AH-14` mixed-UOM test (1); `AH-15` future-date test (1); duplicate-invoice warning test (1) |

- One additional overflow probe (`AH-16`) rolled back with HTTP 500 without persisting a GRN header.
- Direct read-only SQL check on the sandbox container confirmed exact alignment (3 vendors, 2 item requests, 4 GRN headers, 4 GRN lines, 0 ledger entries).

## Cleanup Status
- Application documents cannot be deleted through the UI/API; cleanup requires recreating `[REDACTED: disposable sandbox Docker volume]`, pending authorization. Nothing outside the local sandbox was affected.

## Deferred Synthetic Scenarios
- Additional items, issues, heats, return-scrap, and costing runs remain blocked until Migration `008` (`AH-17`) and heat/costing schema fixes (`AH-03`) are resolved in the sandbox.
