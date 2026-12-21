# Review overdue invoices

[Agently’s guide](https://agently.dev/guides/first-jobs-for-your-agents) describes a Collections agent that checks Stripe, increases the firmness of reminders, skips disputes and waits for approval before Gmail delivery. Tuesday at 9 AM is a documented example. There is no verified native invoice interaction. This independent implementation uses a private local CSV and produces an **unsent** email file for each accepted reminder. No connector, account, payment, external message or automatic job is created.

## Try a review

1. Save [invoices.csv](samples/invoices.csv). It contains synthetic balances and reserved example addresses.
2. Hire **Collections** from Marketplace. Skip the disconnected apps and schedule. Keep Attachments and Drafts enabled. The same operation is available in the private Ledger chat of a Finance team.
3. In the private conversation, use **Add to message → Attach files**. Choose the CSV and enter `/collections`. An optional filter, e.g. `/collections over 30 days`, selects invoices strictly older than that threshold. The tool counts calendar days in your profile time zone. As of 21 December 2026 the [sample](examples/U-invoices.png) has three eligible balances. [Next](examples/U-invoice-skips.png) shows the remaining exclusions. The gallery shifts the three eligible dates relative to the capture day to keep their ages reproducible.
4. Choose **Prepare reminder** next to one invoice. Review the recipient, amount, due date and text in chat or the [Drafts rail](examples/U-reminder-review.png). Edit, replace, decline or set it aside. Closing a review leaves it waiting. Escape in a focused decision declines it.
5. **Save locally** creates a private email draft with the unsent marker. The invoice CSV stays out of the email. This decision is required even when the agent uses Just do it.
6. To test a dispute, leave a reminder waiting for I-100. In another copy of the CSV, change its status to `disputed` and run another review. The original draft is [withdrawn](examples/U-dispute.png). Any open version of the decision in another app window closes on refresh.

## Data boundaries and choices

The tool expects exactly seven columns, in any order, on a complete UTF-8 file with at most 500 data rows.

| Column | Meaning |
| --- | --- |
| id | Unique invoice ID, case insensitive. Keep this identifier stable across uploads. |
| account | Customer name or identifier |
| email | One simple address. Missing or invalid contact data prevents a reminder. |
| due | YYYY-MM-DD, interpreted as a calendar day |
| amount | Outstanding balance, positive for an eligible invoice. At most four decimal places. |
| currency | Three letters. Currencies are totaled separately. |
| status | open, paid, void or disputed |

A review requires the user’s own specialist, a private one-on-one conversation and a private attachment owned by that user. Delegation, rooms and scheduled scans are unavailable for this local operation. Read-only access allows a report. Creating a reminder also requires Drafts and write access. The tool does not apply discounts or update the source invoice.

The local tone bands are 1–13 days, 14–29 days and 30 days or more. Exact native thresholds are unknown. A successful new snapshot supersedes the previous review for this member in this workspace, even if a different Collections or Ledger agent was used. Pending and deferred reminders tied to the old snapshot are retired. Existing saved drafts and receipts are retained. A previous dispute in the same workspace and account blocks future automated reminder preparation for that ID, including after re-upload. There is no automatic dispute resolution. Use a fresh review to check changes in the source. The app cannot detect external payments, disputes or changes to a file on disk.

The stored source revision, user, role and thread are checked before preparing a reminder and again before saving it. Replacing or retrying a draft carries the same source link forward. The report excludes email addresses, which are read from the original private snapshot when the user requests a reminder. Removing the source prevents a subsequent save. Historical chats can still contain the original information.

Verify with `python3 -m unittest tests.test_invoices tests.test_mail tests.test_mail_ui -v`.
