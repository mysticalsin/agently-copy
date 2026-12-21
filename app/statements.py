"""Bookkeeper and Weekly numbers tools over one explicitly attached local ledger."""

import re
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal

from .finance_csv import calendar_day, money, records, today
from .jobs import finish, step
from .store import valid

LEDGER = "id,date,type,status,amount,currency,account,category"
ROLES = {"month-close": "Bookkeeper", "weekly-numbers": "Weekly numbers"}
QUESTIONS = {
    "Bookkeeper": ("month-close", r"close the books(?: for (\d{4}-\d{2}))?[.?]?"),
    "Weekly numbers": ("weekly-numbers", r"(?:show (?:me )?)?(?:the )?weekly numbers(?: for (\d{4}-\d{2}-\d{2}))?[.?]?"),
}


def literal(agent, text):
    role = agent.get("template")
    if role in QUESTIONS:
        tool, pattern = QUESTIONS[role]
        match = re.fullmatch(pattern, text, re.I)
        if match:
            return tool, match[1] or ""


def ledger(files):
    rows, currencies = [], set()
    for row in records(files, LEDGER, limit=5000):
        number = row["row"]
        entry = row["type"].casefold()
        valid(entry in ("payment", "refund", "payout"),
              f"Use payment, refund or payout on row {number}.")
        valid(row["status"] in ("settled", "pending", "failed"),
              f"Use settled, pending or failed on row {number}.")
        day = calendar_day(row["date"], f"Use YYYY-MM-DD for date on row {number}.")
        row.update(date=day, type=entry)
        currencies.add(row["currency"])
        valid(len(currencies) <= 20, "Use at most 20 currencies in one statement.")
        rows.append(row)
    return sorted(rows, key=lambda r: (r["currency"], r["date"], r["id"]))


def totals(rows):
    amounts = defaultdict(Decimal)
    payers = set()
    customers = defaultdict(Decimal)
    unknown = 0
    for row in rows:
        if row["status"] != "settled":
            continue
        kind, value = row["type"], row["amount"]
        amounts[kind] += value
        if kind == "payout" or not value:
            continue
        account = row["account"]
        if not account:
            unknown += 1
            continue
        if kind == "payment":
            payers.add(account)
        customers[account] += value if kind == "payment" else -value
    return amounts, amounts["payment"] - amounts["refund"], customers, len(payers), unknown


def summary(rows):
    amounts, net, _, count, missing = totals(rows)
    other = Counter(row["status"] for row in rows if row["status"] != "settled")
    lines = [f"Payments {money(amounts['payment'])} · Refunds {money(amounts['refund'])}",
             f"Net collected {money(net)} · Payouts {money(amounts['payout'])}",
             f"Cash movement after payouts {money(net - amounts['payout'])}"]
    if missing:
        lines.append(f"Customer count incomplete · {missing} entries need an account")
    else:
        lines.append(f"Paying customers {count}")
    lines.append(f"Excluded from totals · {other['pending']} pending · {other['failed']} failed")
    return lines


def examples(values, limit):
    return ", ".join(values[:limit]) + (f" and {len(values) - limit} more" if len(values) > limit else "")


def close_details(rows):
    groups = defaultdict(Decimal)
    pending, missing_categories, missing_accounts = [], [], []
    for row in rows:
        if row["status"] != "settled":
            pending.append(row["id"] + " (" + row["status"] + ")")
            continue
        if not row["category"]:
            missing_categories.append(row["id"])
        if not row["account"] and row["type"] != "payout" and row["amount"]:
            missing_accounts.append(row["id"])
        groups[(row["type"], row["category"])] += row["amount"]
    valid(len(groups) <= 80, "Use at most 80 category and transaction type pairs per currency.")
    output = [f"• {label.title()} · {category or 'No category'} · {money(value)}"
              for (label, category), value in sorted(groups.items())]
    if missing_categories:
        output.append("Which categories apply to " + examples(missing_categories, 8) + "?")
    if missing_accounts:
        output.append("Which accounts match " + examples(missing_accounts, 8) + "?")
    if pending:
        output.append("Can these entries be reconciled? " + examples(pending, 8))
    if not (missing_categories or missing_accounts or pending):
        output.append("No missing categories, missing payment accounts or unsettled rows in this period.")
    return output


def comparison(rows, prior):
    if not prior or not rows:
        return ["Comparison unavailable · no entries for one of the weeks in this currency."]
    _, new, current, current_count, missing = totals(rows)
    _, old, previous, previous_count, old_missing = totals(prior)
    delta = new - old
    result = [f"Prior net {money(old)} · Change {'+' if delta > 0 else ''}{money(delta)}"]
    if missing or old_missing:
        return result + ["Customer movements unavailable · an account is missing."]
    result.append(f"Change in paying customers {current_count - previous_count:+d}")
    movements = [(k, current[k] - previous[k]) for k in set(current) | set(previous) if current[k] != previous[k]]
    if not movements:
        return result + ["No change by customer."]
    result.append("Largest changes in net collected")
    for account, change in sorted(movements, key=lambda pair: (-abs(pair[1]), pair[0]))[:5]:
        result.append(f"• {account} · {'+' if change > 0 else ''}{money(change)}")
    return result


def report(files, tool, arg, as_of):
    period = arg.strip().casefold().removeprefix("for ").strip()
    close = tool == "month-close"
    if close:
        if period:
            start = calendar_day(period + "-01", "Use /month-close YYYY-MM.")
        else:
            start = (as_of.replace(day=1) - timedelta(days=1)).replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1)
        lines = [f"Month close · {start:%Y-%m}"]
    else:
        start = (calendar_day(period, "Use /weekly-numbers YYYY-MM-DD with the Monday of the week.")
                 if period else as_of - timedelta(days=as_of.weekday() + 7))
        valid(start.weekday() == 0, "Choose the Monday that starts the week.")
        end = start + timedelta(days=7)
        lines = [f"Weekly numbers · {start} to {end - timedelta(days=1)}",
                 f"Compared with {start - timedelta(days=7)} to {start - timedelta(days=1)}"]
    data = ledger(files)
    values, previous = defaultdict(list), defaultdict(list)
    for row in data:
        if start <= row["date"] < end:
            values[row["currency"]].append(row)
        elif not close and start - timedelta(days=7) <= row["date"] < start:
            previous[row["currency"]].append(row)
    valid(values, "No entries for that period. Check the dates in your CSV.")
    lines.append("Local statement only. Payments less refunds, before payouts. No external accounts checked.")
    for currency in sorted(set(values) | set(previous)):
        rows = values[currency]
        lines += ["", f"{currency} · {len(rows)} {'entry' if len(rows) == 1 else 'entries'}"]
        if rows:
            lines += summary(rows)
        lines += close_details(rows) if close else comparison(rows, previous[currency])
    lines.extend(["", f"Source · {files[0]['name']} · {len(data)} rows checked"])
    result = "\n".join(lines)
    valid(len(result) <= 32000, "Use fewer categories or currencies for a single report.")
    return result


def run(ctx, job, agent, files, tool, arg):
    role = ROLES[tool]
    valid(agent.get("template") == role, "Choose " + role + " from Marketplace for this job.")
    valid(not (job.get("handoff") or job.get("todo")), "Start a separate chat turn with one ledger attached.")
    result = report(files, tool, arg, today(ctx))
    job["model"] = "Local tools"
    step(job, "Validated transaction IDs, dates, types and settlement status", role)
    step(job, "Grouped settled rows by currency without converting amounts", role)
    return finish(ctx, job, "completed", result)
