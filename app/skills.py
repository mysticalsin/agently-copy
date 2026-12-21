"""Workspace skill switches, assignment, revision checks and simple local reports."""

import csv
import io
import re
from collections import defaultdict
from decimal import Decimal

from .actions import Input, action
from .catalog import SKILLS
from .store import require, stale, valid


def activation(ctx, key):
    return next((item for item in ctx.all("activation") if item["key"] == key), None)


def resolve(ctx, key):
    if key in SKILLS:
        return dict(name=key, instructions=SKILLS[key], scope="workspace", version=1)
    return ctx.get(key, "skill")


def check_active(ctx, key):
    spec = resolve(ctx, key)
    switch = activation(ctx, key)
    valid(switch and switch["enabled"], "Turn on this skill in Marketplace first.")
    return spec, switch


class Toggle(Input):
    key: str
    enabled: bool
    previous: bool


@action("skill.set", Toggle)
def toggle(ctx, p):
    spec = resolve(ctx, p.key)
    require(ctx.admin if spec["scope"] == "workspace" else spec["owner"] == ctx.actor)
    current = activation(ctx, p.key)
    if p.previous != bool(current and current["enabled"]):
        stale()
    if p.enabled == p.previous:
        return current
    if p.enabled:
        count = ctx.one("SELECT count(*) FROM entries WHERE workspace=? AND kind='activation' "
                        "AND json_extract(data,'$.enabled')=1", ctx.wid)[0]
        valid(count < 25, "Up to 25 skills can be on. Turn another skill off first.")
    if current:
        current["enabled"] = p.enabled
        return ctx.save(current)
    return ctx.create("activation", dict(key=p.key, enabled=p.enabled), spec["scope"])


def slug(name):
    return re.sub(r"[^\w]+", "-", name.lower()).strip("-")


def directed(prompt, agent):
    return re.sub("^@" + re.escape(agent["name"]) + r"[:,\s]*", "", prompt, flags=re.I).strip()


def select(ctx, agent, prompt, selected):
    """Only explicit selection or an assigned slash command activates a skill."""
    prompt = directed(prompt, agent)
    if not selected and prompt.startswith("/"):
        command = prompt.split()[0][1:].lower()
        matches = [key for key in agent["skills"] if slug(resolve(ctx, key)["name"]) == command]
        valid(len(matches) <= 1, "Choose one of the matching skills from the + menu.")
        selected = next(iter(matches), "")
    if not selected:
        return "", {}
    valid(selected in agent["skills"], "Turn on this skill for the agent before using it.")
    spec, switch = check_active(ctx, selected)
    return selected, dict(name=spec["name"], version=spec["version"], activation=switch["id"],
                          activationVersion=switch["version"])


def validate(ctx, job):
    key = job["skill"]
    if not key:
        return
    spec, switch = check_active(ctx, key)
    pinned = job.get("skillRevision", {})
    valid(pinned.get("activation") == switch["id"] and pinned.get("activationVersion") == switch["version"]
          and pinned.get("version") == spec["version"],
          "This skill changed. Review the instructions before trying again.")


def revenue(files):
    """Sum an explicitly supplied billing CSV, keeping unlike currencies separate."""
    grouped = defaultdict(lambda: defaultdict(Decimal))
    counts = defaultdict(int)
    valid(files, "Attach a CSV with amount, currency, status and optional account columns.")
    for file in files:
        valid(file["name"].lower().endswith(".csv") and not file["notice"],
              "Attach a complete CSV without truncation.")
        reader = csv.DictReader(io.StringIO(file["text"]))
        valid({"amount", "currency", "status"} <= set(reader.fieldnames or []),
              "Include amount, currency and status columns.")
        for i, row in enumerate(reader, 2):
            status = (row.get("status") or "").strip().lower()
            currency = (row.get("currency") or "").strip().upper()
            valid(status in ("paid", "open", "failed", "refunded") and re.fullmatch("[A-Z]{3}", currency),
                  f"Check status and currency on row {i}.")
            raw = (row.get("amount") or "").strip()
            valid(re.fullmatch(r"\d{1,12}(?:\.\d{1,4})?", raw), f"Check the amount on row {i}.")
            grouped[currency][status] += Decimal(raw)
            counts[currency] += 1
    valid(grouped, "There are no payment rows in these files.")
    result = ["# Revenue report", "From the attached payment rows. No provider data was requested."]
    for currency, stat in sorted(grouped.items()):
        result.extend([f"## {currency} · {counts[currency]} rows",
                       f"- Paid {stat['paid']}", f"- Refunds {stat['refunded']}",
                       f"- Net collected {stat['paid']-stat['refunded']}",
                       f"- Open {stat['open']}", f"- Failed {stat['failed']}"])
    return "\n".join(result)
