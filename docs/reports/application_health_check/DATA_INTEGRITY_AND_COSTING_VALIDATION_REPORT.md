# Data integrity and costing validation

**No synthetic transaction exists**, so UI-to-API-to-database reconciliation was not performed for any transaction.

## What was checked
- Sandbox state through three paths agrees where compared: the API reports 7 items, 8 departments, 7 UOMs, 0 vendors, 0 GRNs, 0 issues and 0 ledger entries, and direct read-only SQL by `docker exec` agrees (7 items, 0 vendors, 0 ledger rows).
- Heats: the database has 2 heats (`102603-4901`, `102603-4902`) while the Heat Log page showed 5 other heats. **The UI did not agree with the database** (AH-02).
- The Live Inventory Ledger page shows KG 0.0000 with 5 items and NOS 0 with 2 items, separated by UOM, with 0 journal entries; no mixed-UOM total was shown.

## Not validated
Measures A, B and C, weighted-average cost, scrap credit, zero good-casting handling, missing-backing issue, abnormal melt-loss warnings, duplicate ledger movement, reversals. The relevant endpoints returned 500 on this sandbox or require writes. For the one heat cost investigated earlier, see the system audit financial report (stored 40.7604 per kg; 45.94 and 46.64 not reproducible).

## Rounding and discrepancies
None observed, because no calculation was exercised here.
