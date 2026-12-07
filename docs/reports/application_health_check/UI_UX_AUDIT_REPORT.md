# UI/UX audit

Method: built-in browser, signed in through the app's own development sign-in as Admin, walked all 19 sidebar pages, scripted checks of text, overflow, labels and network calls. Resolution requested: 1366×768 (the pane later changed width, which cleared the setting); **1920×1080 and 1280×720 were not tested.** Screenshots were taken of the dashboard and the sign-in dialog only; no screenshot evidence exists for the other findings, which come from scripted measurements.

## Findings
- **AH-02 (High):** the Heat Log shows heats that are not in the sandbox, with no indication they are demo data.
- **AH-04 (Medium):** dashboard KPIs "~741 Items" and "~12,280 Rows" are static text.
- **AH-05 (Medium):** unlabelled form controls on 15 pages; two unnamed buttons on Material Master.
- **AH-06 (Low):** "PHASE 2" and "PHASE 6" badges on working modules; inconsistent phase wording.
- **Heat Log content:** the demo rows show a tapped weight larger than the charge (for example `H-20261022-0001`, "Excess Tapped: 345", melt loss "-4.82%"), flagged with a warning. This is shown for data the page did not load from the sandbox.

## Observations (no defect)
- No horizontal overflow on the dashboard or on any page at 1366 px (document width never exceeded the viewport).
- The sign-in dialog lists the roles and their permitted actions. After selecting Admin the header shows the active identity; the dialog states Admin cannot create operational documents.
- Pages with no data show messages such as "No issue slips match current criteria" and "No active records found for: Vendors. Ask an administrator to add them in the master data screens", which are helpful empty states. The Heat Log and Material Issues pages do not show the 500 error that occurred.

## Not assessed
Modals, confirmation dialogs, validation messages, toasts, tables with data, sorting, pagination, export buttons, keyboard navigation, colour contrast.
