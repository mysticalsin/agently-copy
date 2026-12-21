# Bookkeeper and Weekly numbers

The [first jobs guide](https://agently.dev/guides/first-jobs-for-your-agents) describes a monthly close and a weekly report delivered with live Stripe and Gmail connections. The local implementation runs on demand with an attached ledger. It does no remote reads, postings or delivery. Its commands, file format and calculations are original. The reference recordings show the Marketplace cards only.

## Try both from one room

1. Save [ledger.csv](samples/ledger.csv). It contains eleven synthetic transactions. In Marketplace, choose Finance team, Build with Linus and Hire team. Keep Bookkeeper and Weekly numbers. Use local execution and leave schedules off. Both tasks also work when the agents are hired individually.
2. In the room, choose **Add to message → Attach files**, select the CSV and enter `@Bookkeeper /month-close 2026-10`. In an agent’s chat omit the mention. Files attached to rooms are shared with that room. Use private chats for personal data.
3. In the [close](examples/U-book-close.png), October USD payments are 267.72. Subtracting refunds of 10.20 gives 257.52 collected. The 100.00 payout brings cash movement to 157.52. The pending and failed items are listed for review. GBP needs a category and the EUR figures are separate.
4. Attach the sample to a new turn. Use `@Weekly numbers /weekly-numbers 2026-10-12`. The [report](examples/U-weekly.png) compares 12–18 October with 5–11 October. Net USD collections rose 12.50. Juniper added 35.00 and Cedar fell 22.50. The EUR data covers only the earlier week, so the comparison is unavailable. The [receipt](examples/U-weekly-receipt.png) links the run and its input.

With Local tools, “Close the books for 2026-10” and “Show me weekly numbers for 2026-10-12” also work for these roles. The slash commands explicitly select local calculation. No date means the previous calendar month or the last finished Monday–Sunday week in the profile time zone. An explicit date selects that period even when it is incomplete.

## Inputs and limits

Use one complete UTF-8 CSV with at most 5,000 rows and 20 currencies. The first row contains each of the following eight columns once, in any order.

| Column | Meaning |
| --- | --- |
| id | A unique ID per transaction, at most 64 characters. Repetitions, even with different capitalization, fail the report. |
| date | YYYY-MM-DD effective date in the timezone of the ledger |
| type | payment, refund or payout |
| status | settled, pending or failed |
| amount | Nonnegative decimal, up to 12 whole digits and four fractional digits. Type determines the direction. |
| currency | Three letters, grouped in upper case without currency conversion |
| account | Stable, case-sensitive payer ID. Missing entries on positive payments or refunds suppress customer comparisons. Payouts need no customer. |
| category | Optional value. The close asks which categories to use for missing values. |

The report uses the dates, labels and coverage in the file. It cannot certify completeness or reconcile an external account. A paying customer has at least one positive settled payment within the period and currency. Customer changes compare net payments less refunds within that currency, ranked by absolute change. Missing rows for a whole week in a currency prevent that comparison. Unsettled activity is excluded even when a settled row is missing. Payouts reduce the ledger’s cash balance only. No reporting service, automatic email or additional artifact is created.

Verify with `python3 -m unittest tests.test_statements -v`. The browser test attaches the example through Chromium, reviews the saved result after restarting the server and opens its receipt.
