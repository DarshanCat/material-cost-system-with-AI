# Decision note: Admin permission scope (QA-05) and opening-balance posting (QA-06)

Read-only analysis. No code, tests, documents or databases were changed. Formal UAT remains NOT AUTHORIZED. This note recommends; it does not decide.

## 1. What the sources say
| Source | Date | Admin | Who may post opening balances (`OPENING_BALANCE_POST`) |
|---|---|---|---|
| Committed code (`75eaca1` and main `b68cda6`) | 10-25 | **Every permission** (`set(Permission)`) | Admin (by "all"); Management does not hold it |
| Phase 1A report (`external_review/PHASE_1A_AUTH_RBAC_REMEDIATION_REPORT.md`) | 11-04 | Only `USER_MANAGE`, `AUDIT_READ` and reads; the report lists "No ITEM_CREATE/UPDATE/APPROVE/REJECT, no ALIAS_*, no VENDOR_MANAGE" | **Management**; "Admin cannot post opening balance records" |
| Phase 1D2 certification report | 11-04 | Admin gets 403 on opening posting and valuation | **Management** |
| Repo tests, main tree | | `test_audit_findings_remediation.py:541`: Admin must **not** hold it; `test_opening_stock_audit.py`: "only MANAGEMENT" | Management |
| Main-checkout working tree `security.py` (last edited 11-05 14:36) | 11-05 | **25 permissions**: the admin and read set **plus** item create, update, approve, reject, item-request create/submit/cancel, `VENDOR_MANAGE`, alias create/approve/deactivate, `STOCK_AUDIT_APPROVE` | Management (so it follows Phase 1A here) |
| `BUSINESS_RULES.md` (main, modified) | | Rules say item changes and item-request approval are by "Management (or Admin)"; Rule L8: physical-audit approval "by Management or Admin" | not stated |
| Phase 2B-2P report (`phase_2b2p/…P0_REMEDIATION_REPORT.md`) and the **active worktree** code | 11-09 | `USER_MANAGE`, `AUDIT_READ`, **`OPENING_BALANCE_POST`** and reads (14 permissions) | **Admin** (reverses Phase 1A); worktree tests post opening balances as Admin |
| Business decision register | | MGT-01 (role matrix and segregation of duties): **open**, Approver Managing Director / Plant Head. Option A: Admin strictly administrative, no transaction create or approve. Option B: Admin emergency override with mandatory comment. **Recommendation: Option A**, because approvals should sit with functional department heads | MGT-02 (certify the 12 Oct 2026 opening stock and valuation: 43 entries, ₹46,52,929.18): **open**, Approvers Managing Director, Finance Controller, Head of Stores; sign-off pending in `PHASE5_UAT_OPERATIONAL_APPROVAL_REGISTER.md` |

The role matrix is still marked provisional (backlog `SW-02`). I found **no recorded approval** for either state of the matrix.

## 2. What went wrong
- Three states exist and none is approved: (a) committed "Admin = everything"; (b) the main working tree, a hybrid that widened Admin's rights on 11-05, after Phase 1A had explicitly removed them; (c) the worktree and the 2B-2P report, which move opening-balance posting back to Admin.
- QA-05 and QA-06 are two views of the same disagreement. The three code states and the repo's own tests contradict one another: the main-tree tests expect Admin to lack the permission (and the policy test forbids `STOCK_AUDIT_APPROVE` for Admin), while worktree tests expect Admin to post.
- The 2B-2P report says it "restricted Admin" and "resolved" AH-13, yet the main working tree does not contain that change, and the change reverses Phase 1A on opening balances.

## 3. Options
**QA-05: Admin scope**
- **A (recommended):** Admin = `USER_MANAGE`, `AUDIT_READ` and read-only inspection. Matches Phase 1A, MGT-01 Option A and the sign-in dialog text. Needs `BUSINESS_RULES.md` (item rules, Rule L8) and the vendor screen aligned.
- **B:** Admin also approves master data, aliases and physical audits (the main-tree state and the "or Admin" wording in the rules). Needs MGT-01 decided in this direction, mandatory comments and audit for every Admin approval, and the policy test rewritten. Admin would hold both create and approve rights for item requests (a self-approval check exists in the service, but one account can still act as maker on one document and checker on another).
- **C:** Admin holds everything (committed state). Rejected by every report; not an option I'd recommend.

**QA-06: `OPENING_BALANCE_POST`**
- **1 (recommended):** Management only (Phase 1A, 1D2, main-tree tests) **plus a fail-closed gate**: posting is refused (preview stays allowed) unless a configuration switch, default off, is turned on after MGT-02 is certified. The switch makes "blocked until the governance decision is approved" true in code instead of relying on who holds a role.
- **2:** Remove the permission from every role until MGT-02 is approved. Simple, but it is a role-matrix change that must be reversed later, and tests that post would need a test-only enabling.
- **3:** Admin holds it (the 2B-2P and worktree state). Not recommended: it contradicts Phase 1A and MGT-01's rationale, lets the IT administrator post an inventory baseline, and the opening posting is a ledger transaction.

Existing protection either way: a second post for an already initialised item is rejected (Rule L7, step 4), and the 43-entry baseline already exists in the primary database, so a gate mainly protects the next baseline or a re-initialisation.

## 4. Recommendation
QA-05 **Option A** and QA-06 **Option 1**, as one decision: Admin administers and audits; Management posts openings once MGT-02 is certified; nothing posts without the gate. Approver: Managing Director / Plant Head for MGT-01; MD, Finance Controller and Head of Stores for MGT-02.

## 5. Changes this would require (not made)
- **Code:** `security.py` (Admin set; remove the opening permission from Admin if present; add the posting gate in the opening-balance endpoints or service). Fix the vendor screen (`VendorMasterView.tsx` shows vendor management to Stores and Management, which the backend refuses). Align the sign-in dialog text with the final matrix. One matrix source for backend, tests and UI.
- **Documents:** `BUSINESS_RULES.md` lines on item approval and Rule L8; record the decision in the decision register; correct the 2B-2P report's claim; reconcile the worktree and main checkout (the worktree currently carries the opposite opening-balance rule).
- **Tests:** one role-by-permission table test generated from the approved matrix; Admin 403 on every operational write route (live API loop, as done in this QA); Admin 403 and Management 200 on opening posting with the gate on; refusal with the gate off for every role; preview still allowed; self-approval across two users; rewrite the worktree tests that post as Admin.

## 6. Risks
Tightening Admin breaks tests and workflows that log in as Admin (the roughly 32 workflow tests flagged earlier); the two checkouts diverge until reconciled, so a fix applied to one will not reach the other; a gate default of off blocks any planned re-baseline until someone approves it; the single development Management account cannot demonstrate checker separation.

## 7. Decisions needed from management
1. MGT-01: Option A or B for Admin (and, if B, which approvals and what override controls).
2. Who holds `OPENING_BALANCE_POST`, and whether to add the fail-closed gate.
3. MGT-02: has the 12 Oct 2026 baseline been certified? If so, record it, because it determines whether the gate can be switched on.
4. Which checkout (main working tree or worktree) is the source of truth for `security.py`.
