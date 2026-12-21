"""Strict input checks for local financial snapshots. No spreadsheet execution."""

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from .settings import personal
from .store import valid


def today(ctx):
    zone = personal(ctx)["zone"]
    return datetime.now(ZoneInfo(zone) if zone != "Automatic" else None).date()


def calendar_day(text, message):
    try:
        value = date.fromisoformat(text)
    except ValueError:
        value = None
    valid(value and value.isoformat() == text and 1900 <= value.year <= 9998, message)
    return value


def money(amount):
    """Keep input precision through four places and show at least two."""
    return format(amount, f".{max(2, -amount.as_tuple().exponent)}f")


def records(files, fields, *, limit):
    valid(files, "Stripe is disconnected. Attach a CSV with the columns " + fields + ".")
    valid(len(files) == 1 and files[0]["name"].casefold().endswith(".csv") and not files[0]["notice"],
          "Attach one complete CSV without truncation.")
    reader = csv.reader(io.StringIO(files[0]["text"].lstrip("\ufeff"), newline=""), strict=True)
    seen = set()
    try:
        header = [key.strip().casefold() for key in next(reader, [])]
        valid(sorted(header) == sorted(fields.split(",")), "Use these CSV columns once each: " + fields + ".")
        for values in reader:
            if not values:
                continue
            i = reader.line_num
            valid(len(values) == len(header), f"Check the column count on row {i}.")
            row = {k: v.strip() for k, v in zip(header, values)}
            key = row["id"].casefold()
            valid(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", row["id"]),
                  f"Use a short ID of letters, numbers, dots, dashes or underscores on row {i}.")
            valid(key not in seen, f"Repeated ID on row {i}. Use a single snapshot.")
            seen.add(key)
            valid(len(seen) <= limit, f"Use at most {limit} entries.")
            valid(all(text.isprintable() and len(text) <= 120 and "\x60" not in text
                      for text in row.values()), f"Use short, single-line values on row {i}.")
            valid(re.fullmatch("[A-Za-z]{3}", row["currency"]), f"Use a three-letter currency on row {i}.")
            valid(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,4})?", row["amount"]),
                  f"Use a nonnegative amount with up to four decimal places on row {i}.")
            row.update(status=row["status"].casefold(), amount=Decimal(row["amount"]),
                       currency=row["currency"].upper(), row=i)
            yield row
    except csv.Error:
        valid(False, f"Check the CSV quoting and field lengths around row {reader.line_num}.")
    valid(seen, "The CSV has no entries.")
