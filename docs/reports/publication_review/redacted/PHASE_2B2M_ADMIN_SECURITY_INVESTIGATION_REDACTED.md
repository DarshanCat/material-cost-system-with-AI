> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_ADMIN_SECURITY_INVESTIGATION.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`  
> **Historical Status:** Pre-Phase 2B-2P investigation only. Formal UAT status at time of report: `NOT AUTHORIZED`.

# Phase 2B-2M: Admin Security Investigation (`AH-13`) [Redacted Draft]

## Confirmed Pre-Remediation Findings
- **Policy Drift Across Artifacts:** At investigation time, `UserRole.ADMIN` in `backend/app/core/security.py` held operational write/approval grants (`ITEM_*`, `ITEM_REQUEST_*`, `VENDOR_MANAGE`, `ALIAS_*`, `STOCK_AUDIT_APPROVE`), contradicting both the inline policy comment, `SignInModal.tsx` disclaimers (`canCreate: []`, `canApprove: []`), and `test_admin_holds_administrative_permissions_only_and_no_role_defaults` *(subsequently remediated in Phase 2B-2P by stripping operational creation/approval grants from Admin)*.
- **Admin Restrictions Preserved:** Even prior to Phase 2B-2P, Admin could not create/approve GRNs, issues, waste, reversals, heats, or costing runs.
- **Frontend vs. Backend Alignment Gap:** `VendorMasterView.tsx` displayed vendor management controls to Stores and Management despite backend restrictions *(remediated in Phase 2B-2P to restrict UI management to Purchase)*.
- **Maker-Checker Summary:** Service-level self-approval checks exist for item requests, aliases, physical audits, GRNs, issues, waste, and opening valuations. Vendor writes and direct item updates lack two-step approval workflows.

## Remaining Governance Question (Carried to Phase 2B-2R)
- `OPENING_BALANCE_POST` permission placement remains `PENDING_MANAGEMENT_APPROVAL` (addressed in `OPENING_BALANCE_PERMISSION_DECISION_PAPER.md`).
