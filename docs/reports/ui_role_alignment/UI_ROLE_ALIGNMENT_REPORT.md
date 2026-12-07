# Role-based screens: what each team sees, and the fix

Date: 2026-11-22. Prepared as a patch (`UI_ROLE_ALIGNMENT.patch`, same folder). **Not applied.** Nothing in the main checkout was changed. Edits there are blocked from this session, so you apply it yourself.

## What was wrong
The menu was already filtered by role (Stores sees 16 of 24 modules, Foundry 12, Purchase 9, Management 23, Admin 21), but **many buttons ignored the real permissions**. Eleven screens contained a rule like "has the permission **or** is Admin". So Admin was shown, and could click, New GRN Entry, Create Issue Slip, New Waste Entry, Log New Heat and Record Physical Count, plus approve and post buttons, which the server then refused. The Add Department and Add UOM buttons were shown to every role that can open that page, though only Management and Admin may create them. In addition, the browser copy of the permission list (`auth/permissions.ts`) still gave Admin `stock_audit:approve`, which the server removed on 19 Nov.

## What the patch changes (15 files, frontend only)
- Removes the "or Admin" shortcut from GRN, Issues, Waste, Physical Audit, Opening Balances, Heat Log, Heat Master, Item Requests, Material Master, Material Aliases and Vendor Master, so only the permission decides.
- Material Issues: one rule, `issue:create` (it previously required Stores or Admin by name).
- Depts & UOMs: Add Department needs `department:manage`, Add UOM needs `uom:manage`.
- Heat Master: removes a redundant role list.
- Purchase Orders: the create flag now states plainly that it mirrors the server's role allow-list (Purchase, Management, Stores, Admin).
- Permission list: removes `stock_audit:approve` from Admin, to match the server.
- Adds `src/auth/actionGating.test.ts` (17 tests): who holds each action permission, that Admin holds none of the operational ones, and a scan that fails if any screen again lets a role name override a permission.

## Results (on a copy of the current main-checkout frontend; real files untouched)
- `npm run test`: **79 passed, 0 failed** (62 before + 17 new). `npx tsc -b`: exit 0. `npm run lint`: exit 0, no errors. Production build to a scratch folder: built.
- Browser check against an isolated local backend (in-memory data, no real database):
  - **Admin** no longer sees GRN, Issue, Waste, Heat or Physical Count buttons. It keeps Vendor, Item Requests, Materials, Aliases, Add Department/UOM, Raise PR, Create PO, Return to Store and the connectivity check, each of which the server allows.
  - **Foundry** sees only Log New Heat, Run Reconciliation, Heat import, Register New Heat, item request, alias and Return to Store.
  - Purchase, Stores and Management were checked by the earlier pass and by the 17 tests, not re-clicked after the patch.
- `git apply --check` of the patch against the main checkout: OK (nothing applied).

## What each role should now see (actions)
| Role | Create or approve actions shown |
|---|---|
| Stores | GRN, Issue, Waste, Physical Count, PR, PO, Return to Store, item request, alias |
| Foundry | Log or register heat, Run Reconciliation, heat Excel import, item request, alias, Return to Store |
| Purchase | PR, PO, vendors, item request |
| Management | Approvals, costing run, opening balances, Run Reconciliation, heats, Add Department/UOM, item request and approvals, PO and PR approvals |
| Admin | Vendors, item requests and approvals, aliases, Add Department/UOM, PR, PO, Return to Store, connectivity check |

## Not changed, and why
- **Menus** already follow a strict role-to-module list; I did not change them. A signed-out visitor still sees locked entries on purpose.
- **Purchase requests, purchase orders and returns** are decided by role names inside the server, not by permissions. The screens mirror them as they are. Note that this lets Admin approve PRs and POs by name, which belongs with the open QA-05 decision.
- **Same look for every user:** the layout, colours and wording are the same for all roles by design. What differs now is only which modules and buttons appear. I did not restyle anything.
- Action buttons I did not re-check with a browser after the patch: Purchase, Stores and Management screens.
- The main checkout keeps changing under other sessions (144 entries this morning, 173 now). The patch applied cleanly at the moment of checking; re-check with `git apply --check` right before applying.

## Apply (run in your CLI session or a terminal)
```
cd "C:\VSPL_MM\Material managment system"
git apply --check "C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77\docs\reports\ui_role_alignment\UI_ROLE_ALIGNMENT.patch"
git apply "C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77\docs\reports\ui_role_alignment\UI_ROLE_ALIGNMENT.patch"
cd frontend; npm run test; npx tsc -b
```
It does not stage or commit anything.
