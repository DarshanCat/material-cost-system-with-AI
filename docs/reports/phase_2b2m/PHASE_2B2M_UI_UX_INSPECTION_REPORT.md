# Phase 2B-2M: UI/UX inspection (read-only)

Method: built-in browser on `http://localhost:5173`, signed in as the development Admin, 19 sidebar pages, scripted layout checks at three viewport sizes. No frontend component was changed. The pane was reset to its default size afterwards. Evidence is scripted measurements plus one small screenshot (Item Approvals at 1280×720); no other screenshots were taken. Not covered: modals, confirmation dialogs, validation toasts, keyboard behaviour, colour contrast.

## Results per resolution
| Viewport | Document overflow | Pages with content wider than the table box | Other |
|---|---|---|---|
| 1920×1080 | none on 19 pages | none | no clipped text |
| 1366×768 | none | GRN (1101 vs 1026 px), Heat Log (1089 vs 1026), Heat Reconciliation (1137 vs 1026); all in a box with `overflow-x: auto` | no clipped text |
| 1280×720 | none | GRN, Ledger (1011 vs 939), Heat Log, Heat Reconciliation, Costing (1014 vs 939), plus **Item Approvals** (957 vs 939) | header and buttons fine |

## Findings
- **UI-1 (Low, confirmed):** at 1280×720 the Item Approvals table is 957 px inside a 939 px box with `overflow-x: hidden`, so the last 18 px (the Actions column edge) is clipped and cannot be scrolled to. The request number wraps onto three lines (`REQ-20261107-0001`) in the same table.
- **UI-2 (Low, confirmed):** at 1366 and 1280 the GRN, Heat Log, Heat Reconciliation, Ledger and Costing tables need horizontal scrolling inside their box; the action columns sit off-screen until scrolled. Document-level horizontal scrolling never occurs.
- **UI-3 (Low, confirmed):** text under 11 px: Dashboard (26 elements), Furnace Heat Log (24), Costing (7), GRN (4), Item Approvals (2), at every resolution.
- **UI-4 (Medium, carried over):** AH-02 (demo data shown in place of sandbox data with no banner), AH-04 (static dashboard numbers), AH-05 (unlabelled controls on 15 pages), AH-06 (phase badges).
- **UI-5 (Medium, confirmed):** the sign-in dialog says Admin is prohibited from creating or approving, while the screens give Admin approval and vendor actions (AH-13).
- **UI-6 (Low, confirmed):** the vendor screen offers management actions to Stores and Management, who receive 403 from the backend.
- Navigation: all 19 sidebar entries load with no JavaScript errors; the 260 px sidebar is constant; the header is 64 px at 1280. Layout is usable at all three sizes.
- Not checked: whether pages degrade below 1280 px, what the Heat Log and Material Issues pages show to a real user when the API returns 500 (the dev build substitutes demo data; see AH-02).

## Recommended fixes (not implemented)
Make table boxes scroll or wrap instead of clipping; raise the minimum font size; label controls; align displayed actions with permissions; add a visible banner whenever the frontend uses fallback data.
