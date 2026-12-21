# Local revenue reports

The [skill guide](https://agently.dev/guides/give-agents-skills) describes live Stripe reporting. The local skill uses only CSVs explicitly attached to the current turn. No billing connection or credentials are required. It does not infer subscription values from payments or search past uploads.

Use the downloadable synthetic [payments](samples/payments.csv) and [monthly subscription](samples/subscriptions.csv) files or the samples below. [Bookkeeper and Weekly numbers](STATEMENTS.md) use a separate ledger format with payouts and settlement status.

## Try the example

1. As an owner or admin, switch on Revenue report in Marketplace. In Skills, assign it to an agent you own using Local tools.
2. In a room with that agent, type `@` and select the agent. Type `/rev` and press Arrow Down, then Tab. You can also pick **Use a skill** from the plus menu.
3. Attach one or both of the example files below, then enter `/revenue-report for October`. The literal question `How did revenue do in October?` also selects the enabled, assigned skill with Local tools. Other free-form questions may need a model.
4. Check the [October report](examples/U-monthly.png). Omitting the files gives a [disconnected error](examples/U-stripe-off.png). Retry uses the same inputs. Send a fresh request to change the files.

Save this synthetic example as `payments.csv` in UTF-8.

```csv
date,amount,currency,status,account
2026-09-30,99,usd,paid,Before
2026-10-01,123.50,usd,paid,Branch
2026-10-12,50.50,USD,refunded,Branch
2026-10-20,42.10,EUR,paid,Beam
2026-10-20,94.30,USD,paid,Finch
2026-10-23,10,USD,failed,Zephyr
2026-11-01,80,EUR,open,Later
```

The second file is `subscriptions.csv`.

```csv
month,currency,account,mrr
2026-09,USD,Branch,70
2026-10,USD,Branch,80
2026-09,USD,Finch,0
2026-10,USD,Finch,30
2026-09,USD,Globe,20
2026-10,USD,Globe,15
2026-09,USD,Air,10
2026-10,USD,Air,0
```

## Reading the result

Amounts are nonnegative major currency units with up to four decimal places. Refunds are separate rows deducted once. The example totals USD 167.30 and EUR 42.10 net collected in October. Up to five accounts per currency are ranked by net collections if all paid and refunded rows have names. Each payment row is counted, so use non-overlapping input files. Currency labels are three letters. There is no exchange rate conversion.

A payment-only report without a month sums the entire file and allows undated rows. Use ISO dates for filtering. A month name must identify one year in the inputs. Specify `for 2026-10` to disambiguate. A snapshot requires a month, one row per account and currency, and monthly recurring revenue (MRR) in major units. Annual recurring revenue (ARR) is twelve times reported MRR.

Two complete consecutive snapshots produce opening-to-closing movement. New or reactivated means a previous zero with a positive closing balance. Churn is the reverse. Changes between positive balances yield expansion or contraction. Growth divides the MRR change by opening MRR. This example moves from 100 to 125, giving 25% growth. A zero opening balance leaves the percentage undefined. Missing comparison rows prevent movement calculations. The tool cannot detect an account absent from both snapshots.

The formulas, CSV formats, literal routing and errors are local choices. The live Stripe integration, metric definitions, timing and response styling remain unverified.
