# Phase 2B-2M: API validation investigation (AH-14, AH-15, AH-16)

No further records were created. Findings come from code, schema and the nine existing sandbox records. Nothing was approved or posted.

## AH-14: NOS accepted for a KG item (GRN 2)
- **Layer where it should be caught:** the service, `grn_service.create_grn` (lines 63 to 100). It loads the item and the UOM, checks the UOM exists, checks decimal places for that UOM (`validate_and_flag_quantity`), and checks rates. It never compares `line.uom_id` with `item.base_uom_id`.
- **Schema:** `GRNLineItemBase.uom_id: int`, no relation to the item. **Database:** `grn_line_items.uom_id` is a foreign key to `uoms.id` only; nothing ties it to the item's base UOM.
- **Where the check exists elsewhere:** only `opening_balance_service.py:63-69` compares `item.base_uom_id` with the UOM. A search of the services found no equivalent in issue, waste, physical audit or heat charge creation (confirmed absence in code, not exercised).
- **Posting (confirmed by reading, not executed):** `ledger_service` writes `uom_id=_line.uom_id` for each entry. `get_material_stock_balance` sums `quantity_delta` for an item with no UOM filter, while the per-UOM summary assigns each item to its base UOM. An approved NOS line on a KG item would therefore be added into the KG balance as if it were kilograms.
- **Affects:** draft creation (confirmed), approval and posting (suspected, because approval was out of scope).
- **Expected behaviour:** reject with 422 when `uom_id` is not the item's base UOM, unless a documented, approved conversion exists. Apply in a shared validator used by GRN, issue, waste, physical audit and heat charge.
- **Data-integrity consequence:** silent mixed-UOM contamination of balances and valuation, the exact error the audit rules say must never occur.
- **Fix options:** service-level check (fastest); a database trigger or composite constraint as defence in depth.
- **Regression tests:** NOS line on a KG item returns 422 on every document type; valid UOM passes; a posting-time guard test.

## AH-15: receipt date 2099-01-01 accepted (GRN 4)
- **Layers:** schema `receipt_date: date` (any date); service passes it through; model `Date`. There is no upper bound at any layer. A search of GRN, ledger, posting guard, costing and validator code found no future-date guard (the only `date.today()` uses are in reversal functions).
- **Consequences seen:** the document number is built from the date (`GRN-20990101-0001`, `document_number_service.py:206`), which starts a number series for 2099.
- **Suspected at posting:** the ledger `transaction_date` would be 2099. Balance queries filter `transaction_date <= as_of_date`, so the stock would not appear in today's balance; valuation by date would also be affected.
- **Expected behaviour:** reject dates after today (a configurable small tolerance), reject an invoice date after the receipt date, and decide whether dates before the costing baseline (2026-10-12) need a special authority.
- **Regression tests:** future date returns 422 for GRN, issue, waste, audit; boundary today and yesterday pass; document number series unaffected.

## AH-16: quantity 10^15 returns HTTP 500
- **Layers:** schema `Decimal gt=0` with no upper bound; service validator checks decimal places only (`decimal_validator.py:57-65`); model `Numeric(15, 4)`, which holds at most 11 integer digits (below 10^11). PostgreSQL raises a numeric overflow, no exception handler exists (a search of `main.py`, `core` and the API package found none), and the client receives a bare 500.
- **Affects:** draft creation only. The transaction rolled back: the sandbox shows 4 GRN headers (id 3 was consumed by the failed insert).
- **Suspected, not tested:** `rate_ex_gst` (`Numeric(15,2)`) has the same exposure, as do other quantity fields on issue, waste and audit documents.
- **Expected behaviour:** 422 with a message naming the limit; an upper bound in the schema (and per-UOM business maxima); a global handler that maps database data errors to 422.
- **Consequence if unfixed:** no corruption, but an error that gives no guidance and floods logs; large-value probes look like server faults.
- **Regression tests:** quantities at the limit pass, one above returns 422; same for rate; the handler maps a forced overflow to 422.

## Summary
| ID | Status | Draft | Approval / posting | Severity |
|---|---|---|---|---|
| AH-14 | Confirmed (draft); suspected (posting) | affected | likely corrupts balance | High |
| AH-15 | Confirmed (draft) | affected | suspected wrong-date posting | Medium |
| AH-16 | Confirmed | 500, no corruption | not reached | Medium |
