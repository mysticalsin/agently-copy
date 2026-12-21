"""Collections reviews. Only the user's latest explicit private snapshot can seed a draft."""

import re
from collections import Counter
from decimal import Decimal

from pydantic import Field

from . import jobs, mail
from .actions import Edit, action
from .finance_csv import calendar_day, money, records, today
from .store import require, valid

COLUMNS = "id,account,email,due,amount,currency,status"
SPECIALISTS = ("Collections", "Ledger")


def threshold(arg):
    if not arg:
        return 0
    match = re.fullmatch(r"over ([0-9]{1,4}) days?", arg, re.I)
    valid(match, "Use /collections or /collections over 30 days.")
    return int(match[1])


def snapshot(files, day, age, held):
    rows = []
    for row in records(files, COLUMNS, limit=500):
        line = row["row"]
        status = row["status"]
        valid(status in ("open", "paid", "void", "disputed"),
              f"Use open, paid, void or disputed on row {line}.")
        due = calendar_day(row["due"], f"Use YYYY-MM-DD for due on row {line}.")
        days = (day - due).days
        if status != "open":
            reason = status.title()
        elif row["id"].casefold() in held:
            reason = "Earlier dispute"
        elif not row["amount"]:
            reason = "No balance"
        elif days <= 0:
            reason = "Not overdue"
        elif days <= age:
            reason = "Below threshold"
        elif not (row["account"] and mail.MAILBOX.fullmatch(row["email"]) and
                  len(row["email"].split("@")[0]) <= 64):
            reason = "Check contact"
        else:
            reason = ""
        tone = "" if reason else "Firm" if days >= 30 else "Follow-up" if days >= 14 else "Gentle"
        # Do not repeat any addresses in a persisted report. Re-read a single
        # contact from the exact file revision when preparing its draft.
        rows.append(dict(id=row["id"], account=row["account"], days=days, due=row["due"],
                         amount=money(row["amount"]), currency=row["currency"], row=line,
                         reason=reason, tone=tone))
    return sorted(rows, key=lambda r: (bool(r["reason"]), -r["days"], r["id"]))


def summary(rows, day, age):
    eligible = [r for r in rows if not r["reason"]]
    period = f"more than {age} day{'s' if age != 1 else ''} past due" if age else "overdue"
    lines = [f"Collections · {day}",
             f"{len(eligible)} of {len(rows)} invoices ready for review · {period} with a contact"]
    totals = Counter()
    for row in eligible:
        totals[row["currency"]] += Decimal(row["amount"])
    lines.extend(f"• {code} {money(total)}" for code, total in sorted(totals.items()))
    if len(eligible) != len(rows):
        reasons = Counter(r["reason"] for r in rows if r["reason"])
        lines.append("Excluded · " + " · ".join(f"{why} {n}" for why, n in sorted(reasons.items())))
    lines.append("Local snapshot only. Review each draft separately. Nothing was sent or changed in billing.")
    return "\n".join(lines)


def reports(ctx):
    # Context.all orders by submission, even if two workers finish out of order.
    return [item for item in ctx.all("job") if item.get("invoiceReport") and item["owner"] == ctx.actor]


def disputed(reviews):
    return {r["id"].casefold() for item in reviews for r in item["invoiceReport"]["rows"]
            if r["reason"] == "Disputed"}


def run(ctx, job, agent, files, arg):
    require(agent.get("template") in SPECIALISTS and agent["owner"] == ctx.actor and
            not (job["room"] or job["delegatedBy"] or job["schedule"] or job["handoff"] or job.get("todo")),
            "Use your own Collections or Ledger chat for an invoice review.")
    require(all(item["owner"] == ctx.actor and item["scope"] == "private" for item in files),
            "Use a private invoice CSV that you own.")
    age, day = threshold(arg), today(ctx)
    rows = snapshot(files, day, age, disputed(reports(ctx)))
    job["model"] = "Local tools"
    job["invoiceReport"] = dict(rows=rows, date=day.isoformat(), threshold=age)
    jobs.step(job, "Checked IDs, contacts, due dates, balances and dispute status", "Collections")
    jobs.step(job, "Grouped eligible invoices by currency and age", "Collections")
    result = jobs.finish(ctx, job, "completed", summary(rows, day, age))
    reviews = reports(ctx)
    latest, held = reviews[-1], disputed(reviews)
    # A newer statement can invalidate the basis of an in-flight draft.
    # Historical receipts and previously saved files remain available.
    for item in ctx.all("job"):
        ref = item.get("invoiceRequest")
        if not ref or item["owner"] != ctx.actor:
            continue
        if ref["report"] == latest["id"] and ref["invoice"].casefold() not in held:
            continue
        if item["status"] in jobs.ACTIVE or item["decision"] == "deferred":
            item.update(decision="withdrawn", replacedBy=latest["id"])
            reason = "Invoice review changed. This reminder was withdrawn. Not sent."
            if item["status"] in jobs.ACTIVE:
                jobs.interrupt(ctx, item, reason)
            else:
                item["result"] = reason
                ctx.save(item)
    return result


class Reminder(Edit):
    invoice: str = Field(min_length=1, max_length=64)


def current(ctx, source, key):
    reviews = reports(ctx)
    valid(reviews and reviews[-1]["id"] == source["id"], "Use the latest Collections report.")
    valid(key.casefold() not in disputed(reviews), "This invoice has a dispute. No reminder is available.")
    row = next((r for r in source["invoiceReport"]["rows"] if r["id"] == key), None)
    valid(row and not row["reason"], "Choose an eligible overdue invoice.")
    _, _, _, files = jobs.validate_job(ctx, source)
    return row, files


def check(ctx, job):
    ref = job["invoiceRequest"]
    original = ctx.get(ref["report"], "job", own=True, version=ref["version"])
    require(job["agent"] == original["agent"] and job["thread"] == original["thread"])
    current(ctx, original, ref["invoice"])


def link(ctx, job, ref, source_files):
    job.update(invoiceRequest=ref, evidence=source_files)
    jobs.step(job, "Based on the private snapshot for invoice " + ref["invoice"], "Collections")
    return ctx.save(job)


def carry(ctx, old, job):
    # Dismissal and replacement never sever the link to the billing snapshot.
    check(ctx, old)
    latest = next((i for i in reversed(ctx.all("job")) if i.get("invoiceRequest") == old["invoiceRequest"]
                   and i["owner"] == ctx.actor), None)
    valid(latest and latest["id"] == old["id"], "A newer draft exists for this invoice.")
    return link(ctx, job, old["invoiceRequest"], old["evidence"])


def message(row):
    tone = row["tone"]
    intro = {"Gentle": "A friendly reminder about", "Follow-up": "I’m following up on",
             "Firm": "Please review the outstanding balance on"}[tone]
    ask = {"Gentle": "Could you confirm you received the invoice?",
           "Follow-up": "Could you let us know when to expect payment?",
           "Firm": "Please confirm the expected payment date or tell us about any issue holding it up."}[tone]
    return (f"Hello,\n\n{intro} invoice {row['id']}. The balance of {row['currency']} {row['amount']} "
            f"was due on {row['due']}.\n\n{ask} If you’ve already paid, please disregard this note.\n\nThank you.")


@action("invoice.reminder", Reminder)
def prepare(ctx, p):
    source = ctx.get(p.id, "job", own=True, version=p.version)
    valid(source.get("invoiceReport") and source["status"] == "completed", "Open a completed invoice review.")
    row, files = current(ctx, source, p.invoice)
    ref = dict(report=p.id, version=p.version, invoice=p.invoice)
    valid(not any(i.get("invoiceRequest") == ref for i in ctx.all("job")), "Open the existing reminder.")
    contact = next(r["email"] for r in records(files, COLUMNS, limit=500) if r["id"] == p.invoice)
    request = mail.Prepare(thread=source["thread"], to=[contact], subject=f"Invoice {p.invoice} · payment reminder",
                           text=message(row))
    return link(ctx, mail.begin(ctx, request), ref, source["fileVersions"])
