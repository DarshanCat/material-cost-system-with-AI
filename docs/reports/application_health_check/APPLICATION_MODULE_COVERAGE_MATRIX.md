# Application module coverage matrix

Status key: **Loaded** = the page rendered and made API calls; **Blocked** = interactive or write testing was not possible; **Not tested**. No workflow was run end-to-end.

| Module (sidebar) | Page id | Main API | Pages / calls observed | Status |
|---|---|---|---|---|
| System Dashboard | `dashboard` | `/health` | loads; static figures (AH-04) | Loaded |
| Material Master | `material-master` | `/items`, `/items/categories`, `/departments` | 7 items, 200s | Loaded; create/edit Blocked |
| Vendor Master | `vendor-master` | `/vendors` | 0 vendors | Loaded; create Blocked |
| Item Approvals | `item-requests` | `/item-requests`, `/item-codes/rules` | 0 requests | Loaded; workflow Blocked |
| Depts & UOMs | `references` | `/departments`, `/uoms` | 8 and 7 | Loaded |
| Material Aliases | `material-aliases` | `/material-aliases` | loads | Loaded |
| Purchase Orders | `purchase-orders` | `/purchase-orders/` | stub API (AH-07) | Loaded; NOT IMPLEMENTED in backend |
| Goods Receipt (GRN) | `grn-management` | `/grn/` | 0 GRNs | Loaded; create/approve Blocked |
| Material Issues | `material-issue` | `/issues/`, `/heats` | `/heats` 500 (AH-03) | Loaded with error |
| Waste & Scrap | `waste-disposition` | `/waste/` | 0 | Loaded; Blocked |
| Live Inventory Ledger | `inventory-ledger` | `/ledger/balances`, `/ledger/summary-by-uom` | KG 0.0000, 0 journal entries | Loaded |
| Opening Balances | `opening-balances` | `/opening-balances/*` | no calls on load | Loaded; Blocked |
| Physical Stock Audits | `physical-audits` | `/physical-audits/` | 0 | Loaded; Blocked |
| Furnace Heat Log | `heat-log` | `/heats` | 500; page shows demo heats (AH-02) | Loaded with error |
| Heat Reconciliation | `heat-reconciliation` | `/reconciliation/runs` | loads | Loaded |
| Heat Excel Import | `heat-import` | `/heats/import/*` | template only | Loaded; import Blocked |
| Excel Bulk Import | `excel-import` | `/excel-import/*` | no calls on load | Loaded; Blocked |
| Costing & Valuation | `costing` | `/costing/valuation/historical` | loads; `/costing/heats`, `/parts` 500 | Loaded with error |
| System Diagnostics | `system-health` | `/health/db-check` | loads | Loaded |

## Roles and permissions
Five roles exist (Stores, Foundry, Purchase, Management, Admin). The GET role matrix was exercised; see `SECURITY_AND_PERMISSION_TEST_REPORT.md`. User management has no API or page. Foundry grades, part masters and process/stage masters were not found as separate modules in the sidebar. Scrap and returns is not a separate page. Reports and exports (Excel/PDF) were not exercised.
