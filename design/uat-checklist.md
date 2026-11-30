# PIF Portal — Staff UAT Checklist

**Created:** 2026-11-30  
**Purpose:** Non-technical acceptance checklist for staff UAT (`TASK-501` / `TASK-502`).  
**Instructions:** Perform each action in order, compare with the expected result, and mark **Pass** or **Fail**. Keep `EMAIL_MODE=test` (not `live`) during UAT so emails go only to the configured test inbox.

---

## A. Staff login and order management

| ID | Test | Expected result | Pass / Fail | Notes |
|---|---|---|---|---|
| UAT-01 | Log in with valid credentials | Order Desk opens | | |
| UAT-02 | Enter incorrect credentials | Access is rejected | | |
| UAT-03 | Create one Public order | One new Open order appears | | |
| UAT-04 | Create a multi-recipient order | Each recipient appears as an independent order line | | |
| UAT-05 | Search for an existing order | Correct matching orders appear | | |
| UAT-06 | Filter by status and order type | Results match selected filters | | |
| UAT-07 | Contact an Open order | Status changes to Contacted | | |
| UAT-08 | Complete a Contacted order | Status changes to Completed | | |
| UAT-09 | Cancel an Open or Contacted order | Status changes to Cancelled | | |
| UAT-10 | Restore a Cancelled order | Status returns to Open | | |

---

## B. Order, intake, and notification testing

> **Pickup deadline reference:** Public orders use **7 days**; Pedal Partner orders use **28 days**; Specialty orders have **no fixed deadline**.

| ID | Test | Expected result | Pass / Fail | Notes |
|---|---|---|---|---|
| UAT-11 | Complete with a valid pickup date and bike tag | Completion is saved | | |
| UAT-12 | Submit an invalid bike tag | Validation prevents completion | | |
| UAT-13 | Complete one line of a bulk order | Other lines remain unchanged | | |
| UAT-14 | Issue a requester link | A working link is generated and shows a Generated date in Link history | | |
| UAT-15 | Submit a requester link twice | Second submission is rejected | | |
| UAT-16 | Verify confirmation email | Correct test email is received | | |
| UAT-17 | Verify pickup reminder | Eligible reminder is processed once | | |

---

## C. Workshop and volunteer testing

| ID | Test | Expected result | Pass / Fail | Notes |
|---|---|---|---|---|
| UAT-18 | Create a volunteer profile | Profile appears in directory | | |
| UAT-19 | Submit volunteer hours | Correct duration and date are saved | | |
| UAT-20 | Submit multiple hours entries | Totals calculate correctly | | |
| UAT-21 | Submit more than 24 hours for one day | Validation prevents exceeding the daily limit | | |
| UAT-22 | Correct an hours entry | Updated total is reflected | | |
| UAT-23 | Void an hours entry | Entry is excluded from totals | | |
| UAT-24 | Scan volunteer hours QR | Correct public form opens | | |
| UAT-25 | Submit a finished bike | Bike is recorded | | |
| UAT-26 | Add another contribution to an existing bike | Contribution is linked to the existing bike | | |
| UAT-27 | Check volunteer impact | Correct totals and weekly activity squares appear | | |

---

## D. Device and usability testing

| ID | Test | Expected result | Pass / Fail | Notes |
|---|---|---|---|---|
| UAT-28 | Open portal on desktop | Layout is usable | | |
| UAT-29 | Open portal on mobile | Forms and navigation fit the screen | | |
| UAT-30 | Scan QR using different phones | Correct form opens | | |
| UAT-31 | Refresh after saving | No duplicate submission | | |
| UAT-32 | Navigate with keyboard | Controls remain accessible | | |

---

## E. Recent additions & reporting checks (recommended enhancements)

| ID | Test | Expected result | Pass / Fail | Notes |
|---|---|---|---|---|
| UAT-33 | Type 2+ letters of a known contact in New Order (`Contact name`) | Database suggestions appear with phone/email; selecting one autofills Phone and Email | | |
| UAT-34 | On Contacted pickup, type a known unpicked bike tag vs. an already-picked-up tag | Unpicked tag is suggested; already-picked-up tag is excluded from suggestions | | |
| UAT-35 | On Contacted pickup, enter a new tag not in inventory and check "Create new bike entry" | Order completes, new bike appears in Finished Bike Inventory, and `#tag` links to `/inventory/<id>` on Order Desk & Explorer | | |
| UAT-36 | Scroll horizontally and vertically on Order Explorer | `Order ID` and `Contact Name` stay frozen on the left, header stays sticky, and top scrollbar stays synced | | |
| UAT-37 | Filter Staff Volunteer Hours by volunteer, shop, or date range | Weekly Activity Heatmap and total hours update to match filters | | |
| UAT-38 | Open Bike Distribution dashboard and filter by year/month/shop | Counts match completed orders by pickup date | | |
