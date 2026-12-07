# Financial integrity audit (Phase 1)

Status: **NOT EXECUTED beyond the baseline.** No costing, valuation or posting test was run against live data, and no financial value was modified.

## Observed (read-only baseline)
- 43 ledger entries and 43 `item_cost_journal_entries` rows, so every ledger entry has a journal row at the count level (row-level linkage not verified).
- 24 opening valuations and 24 cost snapshots; 5 heat cost records, 17 heat cost lines, 8 part cost records, 1 costing run.
- Quantities must be reported per UOM (KG, LTR, NOS, SET); the 116,979.0000 mixed-UOM sum is not a total.

## Read-only investigation of `H-20261022-0001` (primary database, heat id 3, cost record 4, costing run 2)
Stored values:
- Lines: Pig Iron Gr1 4,500 kg × 45.6622 = 205,479.90; CRC Scrap 2,600 kg × 36.2000 = 94,120.00; FeSi 75% 55 kg × 110.9665 = 6,103.16. All three use `WEIGHTED_AVG_2026-10-22`. Sum = 305,703.06, which equals `total_material_cost`.
- Solid charge = 7,155 kg. Metal tapped = 7,500 kg. Good castings = 64 × 105 = 6,720 kg (one GOOD line, VSPL-FW-04).
- The stored record uses denominator `METAL_TAPPED`: 305,703.06 / 7,500 = **40.7604/kg**. The part record carries the same 40.7604/kg; unit cost 4,279.8420 = 105 × 40.7604 and total 273,909.89 = 64 × 4,279.842 (both check out).

Recomputed from the same stored data (specification only, not approved policy):
- Measure A (solid charge): 305,703.06 / 7,155 = **42.7259/kg**.
- Good-casting basis before any scrap credit: 305,703.06 / 6,720 = **45.4915/kg**. No approved scrap credit exists in the data, so Measure C cannot be completed.
- Measure B needs opening and closing heel values; the primary database has no heel columns, so it cannot be computed.

Findings:
- The three reference figures: **40.76 is the stored value** and is reproducible. **45.94 and 46.64 are not reproducible** from the stored lines, quantities or weights, and I did not locate which calculation produces them. This remains open.
- Metal tapped (7,500 kg) exceeds solid charge (7,155 kg) by 345 kg (+4.8%), which is physically a gain, not a melt loss. With no heel data recorded, this is unexplained. Dividing by tapped metal therefore understates cost per kg relative to the charge basis (40.76 versus 42.73).
- No historical value was rewritten.

## Not executed
- Measures A, B and C against the specified formulas, including zero denominators, missing WAC, missing heel valuation, partial backing and scrap credits.
- Investigation of the conflicting costs for `H-20261022-0001` (₹40.76, ₹45.94, ₹46.64 per kg). The three sources were not located or reconciled in this phase.
- Check that inventory value is a roll-forward and not closing quantity × rounded average rate.
- API, frontend and report consistency for costing.

The proposed costing policy is unapproved and was treated as a validation specification only.
