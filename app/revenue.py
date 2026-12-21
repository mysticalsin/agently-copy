"""Read-only Revenue report calculations on explicit CSV attachments."""

import csv
import io
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .store import valid

MONTHS = "January February March April May June July August September October November December".lower().split()
QUESTION = re.compile(r"how did revenue do(?: in (.+?))?[?.!]?", re.I)
PERIOD_HINT = "Use /revenue-report, /revenue-report for October or /revenue-report for YYYY-MM."


def requested_period(arg):
    arg = arg.strip().casefold()
    question = QUESTION.fullmatch(arg)
    if question:
        arg = question[1] or ""
    if not arg or arg in ("revenue report", "all", "all payments"):
        return ""
    arg = arg.removeprefix("for ").strip().rstrip(".?!")
    if re.fullmatch(r"[0-9]{4}-(0[1-9]|1[012])", arg) and arg[:4] != "0000":
        return arg
    parts = arg.split()
    valid(len(parts) in (1, 2) and parts[0] in MONTHS, PERIOD_HINT)
    month = f"{MONTHS.index(parts[0])+1:02}"
    if len(parts) == 1:
        return month
    valid(re.fullmatch("[0-9]{4}", parts[1]) and parts[1] != "0000", PERIOD_HINT)
    return parts[1] + "-" + month


def read_file(file, filtered):
    valid(file["name"].lower().endswith(".csv") and not file["notice"],
          "Attach a complete CSV without truncation.")
    reader = csv.reader(io.StringIO(file["text"].lstrip("\ufeff"), newline=""), strict=True)
    headers = [key.strip().lower() for key in next(reader, [])]
    valid(len(set(headers)) == len(headers) and all(headers), "Check the CSV for blank or repeated columns.")
    payments = {"amount", "currency", "status"} <= set(headers)
    recurring = {"month", "account", "currency", "mrr"} <= set(headers)
    valid(payments != recurring, "Use separate payment (amount, currency, status) "
          "and subscription (month, account, currency, mrr) files.")
    valid(recurring or not filtered or "date" in headers,
          "For a monthly report include a date column (YYYY-MM-DD) on each payment.")
    for fields in reader:
        if not fields:
            continue
        i = reader.line_num
        valid(len(fields) == len(headers), f"Check the number of columns on row {i}.")
        row = {key: value.strip() for key, value in zip(headers, fields)}
        currency, account = row["currency"].upper(), row.get("account", "")
        valid(re.fullmatch("[A-Z]{3}", currency), f"Check currency on row {i}.")
        raw = row["mrr" if recurring else "amount"]
        valid(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,4})?", raw), f"Check the amount on row {i}.")
        valid((account or not recurring) and len(account) <= 120 and
              (not account or account.isprintable()) and "\x60" not in account, f"Check account on row {i}.")
        status, period = "", ""
        if recurring:
            period = row["month"]
            valid(re.fullmatch("[0-9]{4}-(0[1-9]|1[012])", period) and period[:4] != "0000",
                  f"Use YYYY-MM for month on row {i}.")
        else:
            status = row["status"].lower()
            valid(status in ("paid", "open", "failed", "refunded"), f"Check status on row {i}.")
            if "date" in row:
                try:
                    parsed = date.fromisoformat(row["date"])
                except ValueError:
                    parsed = None
                valid(parsed and parsed.isoformat() == row["date"], f"Use YYYY-MM-DD for date on row {i}.")
                period = row["date"][:7]
        yield period, currency, account, status, Decimal(raw)


def cashflow(rows):
    totals = defaultdict(Decimal)
    accounts = defaultdict(Decimal)
    failed, missing = 0, 0
    for account, status, amount in rows:
        totals[status] += amount
        failed += status == "failed"
        if status in ("paid", "refunded"):
            if account:
                accounts[account] += amount if status == "paid" else -amount
            else:
                missing += 1
    result = [f"- Paid {totals['paid']}", f"- Refunds {totals['refunded']}",
              f"- Net collected {totals['paid']-totals['refunded']}",
              f"- Open {totals['open']}", f"- Failed {totals['failed']} ({failed} payment{'s' if failed != 1 else ''})"]
    if missing:
        result.append("- Top accounts unavailable. Include an account for every payment and refund.")
    elif accounts:
        top = sorted(accounts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
        result.append("Top accounts by net collections")
        result.extend(f"- \x60{name}\x60 · {amount}" for name, amount in top)
    return result


def movements(period, current, prior):
    mrr = sum(current.values())
    result = [f"- MRR {mrr} · ARR {mrr*12}"]
    if current.keys() != prior.keys():
        result.append("- Movement unavailable. Include each account in both months, with zero when inactive.")
        return result
    opening = sum(prior.values())
    new = churn = expansion = contraction = Decimal()
    for account, value in current.items():
        before = prior[account]
        if not before:
            new += value
        elif not value:
            churn += before
        elif before < value:
            expansion += value - before
        else:
            contraction += before - value
    growth = f"{(mrr-opening)*100/opening:.2f}%" if opening else "unavailable from a zero base"
    return result + [f"- New or reactivated {new} · Churned {churn}",
                     f"- Expansion {expansion} · Contraction {contraction}",
                     f"- MRR growth from {period} · {growth}"]


def report(files, arg):
    requested = requested_period(arg)
    valid(files, "Stripe is disconnected. Attach payment or subscription CSVs for a local report.")
    payments = defaultdict(list)
    plans = defaultdict(dict)
    periods = set()
    try:
        for file in files:
            for period, currency, account, status, value in read_file(file, bool(requested)):
                periods.add(period)
                if status:
                    payments[period, currency].append((account, status, value))
                else:
                    snapshot = plans[period, currency]
                    valid(account not in snapshot, "Include a single MRR value per month, currency and account.")
                    snapshot[account] = value
    except csv.Error:
        valid(False, "Check the CSV quoting and field lengths.")
    valid(not plans or requested, "Choose a month for your subscription report. " + PERIOD_HINT)
    if len(requested) == 2:
        choices = {p for p in periods if p.endswith("-" + requested)}
        valid(len(choices) <= 1, "This month occurs in multiple years. Use YYYY-MM.")
        valid(choices, "No rows match the requested month.")
        requested = choices.pop()
    currencies = {c for p, c in set(payments) | set(plans) if not requested or p == requested}
    valid(currencies, "No rows match the requested month." if requested else "There are no payment rows.")
    valid(len(currencies) <= 40, "Choose at most 40 currencies per report.")
    result = [f"# Revenue report · {requested or 'All payment rows'}",
              "From supplied CSVs only. Stripe is disconnected."]
    prior = ""
    if requested and requested != "0001-01":
        prior = (date.fromisoformat(requested + "-01") - timedelta(days=1)).isoformat()[:7]
    selected = defaultdict(list)
    for (period, currency), rows in payments.items():
        if not requested or period == requested:
            selected[currency].extend(rows)
    for currency in sorted(currencies):
        rows = selected[currency]
        result.append(f"## {currency} · {len(rows)} payment row{'s' if len(rows) != 1 else ''}")
        if rows:
            result.extend(cashflow(rows))
        if (requested, currency) in plans:
            result.extend(movements(prior, plans[requested, currency], plans.get((prior, currency), {})))
        else:
            result.append("Recurring measures unavailable without a monthly MRR snapshot.")
    return "\n".join(result)
