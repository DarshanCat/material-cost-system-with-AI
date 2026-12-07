# OMS rejected material -> MMS conversion stock (design, DRAFT for sign-off)

Status: design only. Nothing built. OMS code has not been reviewed (not on this machine).

## Agreed business rules
1. OMS: after MRB review confirms a lot is REJECTED, OMS sends a notice to MMS.
2. MMS: the notice waits for Stores. The Planner cannot see it yet.
3. Stores creates a GRN for it (type "OMS Rejection"). **No approval step.** Saving the GRN posts the stock.
4. The posted material appears as **Conversion stock**. Units: **pieces**. **No value** for now (added later).
5. Planner sees Conversion stock and decides per lot: **MELTING** or **CONVERSION**.
6. On the decision, Stores gets a notification (**in-app and email**) to issue the material.
7. Stores issues it (normal MMS issue, linked to the decision).

## State flow (one rejected lot)
AWAITING_GRN -> IN_CONVERSION_STOCK -> DECIDED (melting / conversion) -> ISSUED -> CLOSED
(Partial quantities allowed: a lot can be split between melting and conversion.)

## Components
- **Integration inbox** `oms_rejection_notice`: oms_mrb_id (unique, idempotency key), item/part, heat no, qty (pieces), reason, status, timestamps. Written only by the OMS call.
- **Endpoint** `POST /api/v1/integration/oms/rejections`: accepts only a Google service-account ID token from the OMS service. Repeat calls with the same MRB id change nothing. Status updates go back to OMS (received, decided, issued).
- **GRN type "OMS Rejection"**: linked to a notice, no vendor, no QA, no payment, no approval. Posts to the ledger on save into a separate stock category `CONVERSION_STOCK`, value 0, excluded from costing and valuation reports.
- **Controls replacing approval**: only Stores can create; quantity cannot exceed the notified quantity less quantity already received; one GRN line per notice line; fully audited; wrong entries are fixed with the existing append-only reversal, never edited.
- **Planner role** (new): read Conversion stock, record/change decision until issued. Cannot issue stock.
- **Disposition decision** `conversion_disposition`: lot, qty pieces, MELTING | CONVERSION, remarks, decided_by, decided_at, status.
- **Notifications**: in-app queue "Disposition to issue" for Stores + email to all active Stores users (addresses read from the user list by role, never hard-coded). Also notify Stores when a notice arrives, so they know to create the GRN.
- **Issue link**: the Stores issue references the disposition; issue posting moves the lot to ISSUED.

## Decisions recorded (latest)
- OMS sends its **MRB results** (confirmed-rejected lots). Exact fields still to be confirmed against OMS.
- Conversion/melting completion is **tracked by the Planner** (Planner marks the decision completed). No work order number required for now.
- **Weight is entered by Stores** (at GRN / issue), since stock is counted in pieces.
- Email sender: **data.analyst@vijayspheroidals.com**. (Sending as a personal mailbox needs Workspace SMTP relay or Gmail API access set up by the Workspace admin; a shared mailbox such as a no-reply address is recommended.)
- **Reversals: Admin only.**

## Open items (need answers before build)
(Items 2-5 below are now answered above; item 1 still open: OMS-side field list and calling method.)
1. OMS access: the OMS code or a description of its MRB data and how it can call MMS.
2. What CONVERSION produces, and whether a work order number is attached to the decision.
3. Melting: the foundry heat log works in kg; pieces need a weight rule (per-piece weight or weigh at issue).
4. Email sending: Google Cloud has no built-in sender. Options: Google Workspace SMTP relay, SendGrid, or the Gmail API from a company mailbox. Needs a decision and a sender address.
5. Who may reverse a wrongly created rejection GRN.

## Proposed build order
1. Notice inbox + endpoint + migration (MMS only, tested with a fake OMS call)
2. OMS Rejection GRN type and Conversion stock view
3. Planner role + decision screen
4. Notifications (in-app first, then email)
5. Stores issue link and status feedback to OMS
6. Connect to real OMS after OMS-side review
