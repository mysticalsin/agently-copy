"""Conservative comparison of explicit account fields and complete note lines.

No model and no guessing from similar company names. Missing units, different
currencies, duplicate facts and more than one mismatch all need human editing.
"""
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

FIELDS = ("Discount", "Renewal date", "Budget", "Deal value", "Deal stage")
LABELS = {key.casefold(): key for key in FIELDS}
FACT = re.compile(r"(discount|renewal date|budget|deal value|deal stage)\s*(?:is\s+|:\s*)(.+)", re.I)
MONEY = re.compile(r"([$£€])((?:\d{1,15}|\d{1,3}(?:,\d{3}){1,4})(?:\.\d{1,2})?)")
PERCENT = re.compile(r"(\d{1,3}(?:\.\d{1,3})?)%")
STAGE = re.compile(r"[a-zA-Z]+(?:[ -][a-zA-Z]+){0,3}")
OFF = re.compile(r"gets (\d{1,3}(?:\.\d{1,3})?%) off", re.I)
RENEW = re.compile(r"renews (?:on )?(\d{4}-\d\d-\d\d)", re.I)


@dataclass(frozen=True)
class Fact:
    label: str
    value: str
    unit: str
    normalized: object
    start: int


@dataclass(frozen=True)
class Difference:
    field: str
    old: str
    new: str
    line: str
    corrected: str
    offset: int

    def replace(self, text):
        return text[:self.offset] + self.corrected + text[self.offset+len(self.line):]


def parse(line, *, prose=False):
    found = FACT.fullmatch(line)
    if found:
        label, raw, index = LABELS[found[1].casefold()], found[2], found.start(2)
    elif prose and (found := OFF.fullmatch(line)):
        label, raw, index = "Discount", found[1], found.start(1)
    elif prose and (found := RENEW.fullmatch(line)):
        label, raw, index = "Renewal date", found[1], found.start(1)
    else:
        return None
    if label == "Discount" and (amount := PERCENT.fullmatch(raw)):
        value = Decimal(amount[1])
        if value <= 100:
            return Fact(label, raw, "%", value, index)
    if label in ("Budget", "Deal value") and (amount := MONEY.fullmatch(raw)):
        return Fact(label, raw, amount[1], Decimal(amount[2].replace(",", "")), index)
    if label == "Renewal date" and re.fullmatch(r"\d{4}-\d\d-\d\d", raw):
        try:
            return Fact(label, raw, "date", date.fromisoformat(raw), index)
        except ValueError:
            return None
    if label == "Deal stage" and STAGE.fullmatch(raw):
        if not re.search(r"\b(?:not|or|and|maybe|was|if|now|previously|unknown)\b", raw, re.I):
            return Fact(label, raw, "stage", raw.casefold(), index)
    return None


def account_fields(text):
    found = {}
    for line in text.splitlines():
        raw = line.strip().removesuffix(".")
        if fact := parse(raw):
            found[fact.label] = None if fact.label in found else fact
        elif match := FACT.match(raw):
            # A second line with an unclear value prevents replacement too.
            found[LABELS[match[1].casefold()]] = None
    return {key: value for key, value in found.items() if value}


def compare(text, companies):
    """Return (account ID, replacement) for exactly one unambiguous difference.

    The caller supplies unique company keys and fields, already access filtered.
    """
    matches, seen, offset = [], set(), 0
    for full in text.splitlines(keepends=True):
        line = full.strip()
        if len(line) <= 360:
            for split in re.finditer(r"\s+", line):
                company = line[:split.start()].casefold().removesuffix("'s").removesuffix("’s")
                if company not in companies:
                    continue
                key, fields = companies[company]
                candidate = line[split.end():].removesuffix(".")
                note = parse(candidate, prose=True)
                if not note:
                    continue
                if (key, note.label) in seen:
                    return None
                seen.add((key, note.label))
                fact = fields.get(note.label)
                if fact and fact.unit == note.unit and fact.normalized != note.normalized:
                    start = split.end() + note.start
                    corrected = line[:start] + fact.value + line[start+len(note.value):]
                    matches.append((key, Difference(note.label, note.value, fact.value, line, corrected,
                                                    offset + full.index(line))))
        offset += len(full)
    return matches[0] if len(matches) == 1 else None
