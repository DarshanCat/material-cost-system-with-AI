# Phase 2B-2M: Admin security investigation (AH-13)

Investigation only. No code, test or configuration was changed. Formal UAT status: NOT AUTHORIZED.

## Confirmed facts
- **History of `UserRole.ADMIN` in `app/core/security.py`:** the committed version (HEAD) is `set(Permission)`, every permission. The working tree has two later edits: first an "administrative and read-only only" set (what my earlier audit read on 2026-11-05), then the current 25-permission set under the heading "Master Data Management & Approvals".
- **Operational permissions Admin holds today:** `ITEM_CREATE`, `ITEM_UPDATE`, `ITEM_APPROVE`, `ITEM_REJECT`, `ITEM_REQUEST_CREATE/SUBMIT/CANCEL`, `VENDOR_MANAGE`, `ALIAS_CREATE/APPROVE/DEACTIVATE`, `STOCK_AUDIT_APPROVE`; plus `USER_MANAGE`, `AUDIT_READ` and read permissions.
- **What Admin cannot do:** create or approve GRNs, issues or waste; post opening balances; reverse ledger entries; log or reconcile heats; run costing; adjust stock (none of those permissions are in its set). `GET /opening-balances/template` returned 403 for Admin.
- **Routes using Admin-held write permissions:** `POST/PUT /vendors` (`vendors.py:90,143`); item-request approve and reject (`item_requests.py:119,246,272`); item update (`items.py:148`); alias approve (`material_aliases.py:74,93`); physical audit approval (`physical_audits.py:166`).
- **Live behaviour:** with the Admin development token, `POST /vendors` and `POST /item-requests` returned 201 in the sandbox.
- **The repo's policy test fails only on `STOCK_AUDIT_APPROVE`.** `test_admin_holds_administrative_permissions_only_and_no_role_defaults` (`test_security_routes.py:324`) forbids a list of operational permissions; the intersection with Admin's set is exactly `STOCK_AUDIT_APPROVE`. It does not forbid the vendor, item or alias grants.
- **Stale statements:** the comment at `security.py:96` ("Admin holds only administrative and read-only inspection permissions") and the sign-in dialog text (`SignInModal.tsx`: "Prohibited from operational document creation and approval", `canCreate: []`, `canApprove: []`).

## Intent: largely intentional, with stale artefacts (confirmed from documents, not from a person)
`docs/BUSINESS_RULES.md` (modified in the working tree) says: item changes need `item:update` "(Management, Admin)"; "Stores raises item requests; Management (or Admin) approves them"; Rule L8: physical audit approval "by Management or Admin"; alias review by an "authorized supervisor". So approval rights for Admin match the documents. Not documented anywhere I found: Admin creating item requests, creating or managing vendors, or creating and deactivating aliases. The whole matrix is labelled PROVISIONAL pending Plant Head sign-off (backlog SW-02).

## Backend versus frontend
- Frontend views already treat Admin as an approver: `ItemRequestsView.tsx:478`, `MaterialAliasView.tsx:270`, `MaterialMasterView.tsx:59`. This agrees with the backend and contradicts the sign-in dialog text.
- **Mismatch:** `VendorMasterView.tsx:53` shows vendor management to Stores, Purchase, Management and Admin, but the backend allows only Purchase and Admin (Stores and Management get 403).
- No role-gating was found in `PhysicalAuditView.tsx`; the backend decides.

## Maker-checker
- Enforced in services: item requests (`item_request_service.py`: requester cannot approve their own; returns 403 "Self-approval violation"), material alias, physical audit, GRN, issue, waste, opening valuation.
- Not covered: vendor create and update (direct write, no approval step), item update by Management or Admin (needs `change_reason` for rename or retirement but no second person), ledger reversal (no creator-versus-reverser check).
- My live self-approval attempt was inconclusive (the Admin request was not submittable), so enforcement was verified by code and by the passing repo test only.

## Recommended matrix (not implemented; needs management decision)
Principle: Admin administers and checks, never makes.

| Capability | Stores | Foundry | Purchase | Management | Admin |
|---|---|---|---|---|---|
| Create item request / alias | Yes | Yes | Request only | Yes | **No** (remove) |
| Approve item request / alias | No | No | No | Yes | Decision: Yes only if kept as a documented fallback (rule text says "or Admin") |
| Update item / rename / retire | No | No | No | Yes | Decision (rule text says Admin) |
| Manage vendors | No | No | Yes | No | **No** (remove) |
| Approve physical audit | No | No | No | Yes | Decision (Rule L8 says Admin; policy test says no) |
| Create / approve GRN, issue, waste, opening balance, reversal | per current matrix | | | approve only | No |
| User management, audit-log read, read-only inspection | No | No | No | Audit read | Yes |

## Management decisions needed
1. Does Admin approve item requests, aliases and physical audits (as Rule L8 and the item rules say), or is Admin purely administrative (as the test and comment say)?
2. May Admin create item requests and manage vendors? The documents are silent; I recommend no.
3. Should vendor management be shown to Stores and Management in the UI? I recommend aligning the UI to the backend.

## Regression tests required
Role-by-permission table test generated from the approved matrix; a route-by-route 403 test for Admin on every operational write route; the policy test updated to the approved matrix; sign-in dialog text derived from the same matrix; self-approval tests for every approvable document, including through the HTTP API with two distinct users.

## Risks of implementing
Removing grants can break the 32 failing workflow tests that log in as Admin (they would need maker and checker roles); changes in the sandbox flows I created; one Management dev user means a second approver account is needed to test checker separation.

**Confirmed defect:** backend, comment, policy test and dialog text disagree. **Suspected:** none beyond the intent question.
