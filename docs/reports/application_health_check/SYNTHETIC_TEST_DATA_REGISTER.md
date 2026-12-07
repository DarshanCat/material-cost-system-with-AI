# Synthetic test data register

Written only to the sandbox database `vspl_mm_uat_sandbox` (127.0.0.1:5434), through the sandbox-connected backend on port 8000 (process 13056, connection to 127.0.0.1:5434 re-verified immediately before writing). You authorized these writes on 2026-11-07. Every record is labelled `SYNTHETIC_TEST`. Roles used are the development accounts (usr_stores_01, usr_purchase_01, usr_admin_01); no approval was posted, so nothing here represents a management approval.

**Records created: 9. Ledger entries created: 0. Items created: 0.**

| Kind | Id / number | State | Notes |
|---|---|---|---|
| Vendor | 1 `SYNTHETIC_TEST TEST-VENDOR-001` | active | created by Purchase |
| Vendor | 2 `SYNTHETIC_TEST TEST-VENDOR-002` | active | created by Purchase |
| Vendor | 3 `SYNTHETIC_TEST ADMIN` | active | created by the Admin account (see AH-13) |
| Item request | #1 `REQ-20261107-0001`, "SYNTHETIC_TEST TEST-MAT-001 Pig Iron" | SUBMITTED | Stores; approval returned 503 (AH-17) |
| Item request | #2, same name | DRAFT | created by the Admin account; submit returned 409 |
| GRN | 1 `GRN-20261107-0001` | DRAFT | valid: vendor 1, item FDY-RM-001, KG 100 at 50, GST 18% |
| GRN | 2 `GRN-20261107-0002` | DRAFT | line UOM NOS on a KG item, accepted (AH-14) |
| GRN | 4 `GRN-20990101-0001` | DRAFT | receipt date 2099-01-01, accepted (AH-15) |
| GRN | 5 `GRN-20261107-0003` | DRAFT | same vendor and invoice number as GRN 1 |

The GRN rows used existing sandbox item `FDY-RM-001` (id 1, KG); that item was not modified. GRN sequence id 3 was consumed by the request that returned HTTP 500 (AH-16); no GRN 3 exists.

Cross-check (read-only SQL on the container): 3 vendors, 2 item requests, 4 GRN headers, 4 GRN lines, 0 ledger entries. These match the API lists.

## Cleanup
Documents are not deletable through the application. A sandbox-only cleanup means recreating the container's disposable volume (`vspl_mm_uat_sandbox_data`), which needs your approval. Nothing outside the sandbox was changed.

## Planned but not created
`TEST-MAT-002` to `TEST-MAT-006`, `TEST-ISS-001`, `TEST-HEAT-001`, return-scrap and costing records. Item creation is blocked until the item-code registry migration is applied (AH-17); heat and issue-to-heat flows are blocked by the 500 on `/heats` (AH-03).
