> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/application_health_check/APPLICATION_MODULE_COVERAGE_MATRIX.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Application Module Coverage Matrix [Redacted Draft]

**Status Key:** **Loaded** = page rendered and made API calls; **Blocked** = write/interactive workflow blocked at inspection time; **Loaded with error** = backend returned HTTP 500 or fallback state.

| Module (Sidebar) | Page ID | Main API | Status Summary |
| :--- | :--- | :--- | :--- |
| System Dashboard | `dashboard` | `/health` | Loaded (static placeholder metrics `AH-04`) |
| Material Master | `material-master` | `/items`, `/items/categories`, `/departments` | Loaded (sandbox master rows 200); create/edit blocked |
| Vendor Master | `vendor-master` | `/vendors` | Loaded; create initially blocked |
| Item Approvals | `item-requests` | `/item-requests`, `/item-codes/rules` | Loaded; workflow blocked (`008` not applied) |
| Depts & UOMs | `references` | `/departments`, `/uoms` | Loaded |
| Material Aliases | `material-aliases` | `/material-aliases` | Loaded |
| Purchase Orders | `purchase-orders` | `/purchase-orders/` | Loaded; backend API unimplemented stub (`AH-07`) |
| Goods Receipt (GRN) | `grn-management` | `/grn/` | Loaded; create/approve initially blocked |
| Material Issues | `material-issue` | `/issues/`, `/heats` | Loaded with error (`/heats` 500 `AH-03`) |
| Waste & Scrap | `waste-disposition` | `/waste/` | Loaded; blocked |
| Live Inventory Ledger | `inventory-ledger` | `/ledger/balances`, `/ledger/summary-by-uom` | Loaded (empty sandbox balances) |
| Opening Balances | `opening-balances` | `/opening-balances/*` | Loaded; blocked |
| Physical Stock Audits | `physical-audits` | `/physical-audits/` | Loaded; blocked |
| Furnace Heat Log | `heat-log` | `/heats` | Loaded with error (`/heats` 500, masked by `AH-02` demo data) |
| Heat Reconciliation | `heat-reconciliation` | `/reconciliation/runs` | Loaded |
| Heat Excel Import | `heat-import` | `/heats/import/*` | Loaded (template only); import blocked |
| Excel Bulk Import | `excel-import` | `/excel-import/*` | Loaded; blocked |
| Costing & Valuation | `costing` | `/costing/valuation/historical` | Loaded with error (`/costing/heats`, `/parts` 500) |
| System Diagnostics | `system-health` | `/health/db-check` | Loaded |

## Roles and Coverage Gaps
- Five application roles verified on GET paths (`Stores`, `Foundry`, `Purchase`, `Management`, `Admin`).
- No dedicated API/UI module found for user management or standalone scrap-and-returns; Excel/PDF exports were not exercised.
