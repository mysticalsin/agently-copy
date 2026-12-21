"""Personal catalog suggestions. This boundary accepts no free-text chat data."""

from typing import Literal

from pydantic import Field

from . import agents, rooms, schedules
from .actions import Edit, Input, action
from .catalog import DISCOVERY_RULES, SPECIALISTS, TEAMS
from .store import Context, now, stale, valid

DAY = 86_400_000
WEEK = 7 * DAY
LIFETIME = 30 * DAY
templates = {spec["name"]: spec for spec in [*SPECIALISTS, *TEAMS]}


class Signal(Input):
    template: str
    count: int = Field(ge=3, le=500_000)
    rules: list[str] = Field(default_factory=list, max_length=8)
    cadence: Literal["", "daily", "weekly", "weekdays"] = ""


class Save(Input):
    total: int = Field(ge=1, le=500_000)
    rows: list[Signal] = Field(max_length=21)
    previous: str = ""
    version: int = 0


def targets(ctx):
    return {item["template"]: item for kind in ("room", "agent")
            for item in ctx.all(kind) if item.get("template")}


@action("discovery.save", Save)
def save(ctx, p):
    last = next(iter(ctx.all("discovery")), None)
    if (last and (last["id"] != p.previous or last["version"] != p.version)) or (not last and p.previous):
        stale()
    valid(len(set(s.template for s in p.rows)) == len(p.rows), "Duplicate catalog item.")
    found = targets(ctx)
    rows = []
    for item in sorted(p.rows, key=lambda k: -k.count):
        spec = templates.get(item.template)
        valid(spec and item.count <= p.total, "Check the catalog name and conversation count.")
        valid(set(item.rules) <= DISCOVERY_RULES.keys() and len(set(item.rules)) == len(item.rules),
              "Choose distinct supported rules.")
        valid("agents" not in spec or not (item.rules or item.cadence), "Choose rules for individual jobs only.")
        prior = found.get(item.template)
        rows.append(dict(**item.model_dump(), skipped=False, target=prior["id"] if prior else ""))
    if last:
        ctx.remove(last)
    stamp = now()
    return ctx.create("discovery", dict(total=p.total, rows=rows, readAt=stamp, expires=stamp+LIFETIME,
                                         reminder="", shown=[], nextOffer=stamp+WEEK))


def report(ctx, p):
    record = ctx.get(p.id, "discovery", own=True, version=p.version)
    valid(record["expires"] > now(), "These matches have expired. Choose another export.")
    return record


class Update(Edit):
    template: str
    operation: Literal["skip", "undo", "later"]


@action("discovery.update", Update)
def update(ctx, p):
    record = report(ctx, p)
    row = next((r for r in record["rows"] if r["template"] == p.template), None)
    valid(row and not row["target"], "This suggestion is unavailable.")
    if p.operation == "later":
        valid(record["reminder"] == p.template, "This suggestion changed.")
    else:
        row["skipped"] = p.operation == "skip"
    if record["reminder"] == p.template:
        record["reminder"] = ""
    return ctx.save(record)


@action("discovery.clear", Edit)
def clear(ctx, p):
    ctx.remove(ctx.get(p.id, "discovery", own=True, version=p.version))


class Pick(Input):
    template: str
    rules: list[str] = Field(default_factory=list, max_length=8)
    pausedSchedule: bool = False
    zone: str = Field("UTC", max_length=120)


class Hire(Edit):
    choices: list[Pick] = Field(min_length=1, max_length=21)


def unique(names, wanted):
    label = wanted
    count = 1
    while label.casefold() in names:
        count += 1
        label = f"{wanted} {count}"
    names.add(label.casefold())
    return label


def add_agent(ctx, spec, choice, row, names):
    agent = agents.hire_catalog(ctx, agents.CatalogHire(template=spec["name"]))
    name = unique(names, spec["name"])
    valid(set(choice.rules) <= set(row["rules"]) and len(set(choice.rules)) == len(choice.rules),
          "The selected rules do not match this job.")
    agent.update(name=name, rules="\n".join(DISCOVERY_RULES[k] for k in choice.rules))
    ctx.save(agent)
    if choice.pausedSchedule:
        cadence = row["cadence"]
        valid(cadence, "There is no suggested time for this job.")
        plan = schedules.save(ctx, schedules.Schedule(
            agent=agent["id"], zone=choice.zone, name=name+" review", at="09:00",
            days=[0] if cadence == "weekly" else list(range(5)),
            frequency="Daily" if cadence == "daily" else "Weekdays",
            prompt="/search "+spec["name"], enabled=False))
        row["schedule"] = plan["id"]
    return agent


def add_team(ctx, spec, names):
    choices = {role["name"]: unique(names, role["name"]) for role in spec["agents"]}
    result = rooms.hire_team(ctx, rooms.Team(
        template=spec["name"], name=unique(names, spec["name"]), names=choices))
    return result["room"]


@action("discovery.hire", Hire)
def hire(ctx, p):
    record = report(ctx, p)
    selected = {r["template"]: r for r in record["rows"]}
    names = {obj["name"].casefold() for kind in ("agent", "room") for obj in ctx.all(kind)}
    for choice in p.choices:
        row = selected.get(choice.template)
        spec = templates.get(choice.template)
        valid(row and spec and not row["skipped"], "Review the active suggestions before hiring.")
        valid(not row["target"] and choice.template not in targets(ctx),
              "This job already has an agent or room.")
        valid(len(p.choices) == 1 or not spec["apps"], "Review jobs with disconnected apps one at a time.")
        if "agents" in spec:
            valid(not choice.rules and not choice.pausedSchedule, "Choose a team without personal rules.")
            item = add_team(ctx, spec, names)
        else:
            item = add_agent(ctx, spec, choice, row, names)
        row["rules"] = choice.rules
        row["target"] = item["id"]
        if record["reminder"] == choice.template:
            record["reminder"] = ""
    return ctx.save(record)


def tick(db, stamp):
    # The dispatcher runs once per database. After a long pause only one new
    # card may be shown, regardless of how many weeks the user was away.
    due = db.execute(
        "SELECT e.workspace,e.owner,e.id FROM entries e JOIN members m ON e.workspace=m.workspace "
        "AND e.owner=m.address WHERE e.kind='discovery' AND "
        "min(json_extract(e.data,'$.nextOffer'),json_extract(e.data,'$.expires'))<=? LIMIT 20",
        (stamp,)).fetchall()
    for item in due:
        ctx = Context(db, item["workspace"], item["owner"])
        record = ctx.get(item["id"], "discovery", own=True)
        if stamp >= record["expires"]:
            ctx.remove(record)
            continue
        existing = targets(ctx)
        unseen = (r["template"] for r in record["rows"]
                  if not r["target"] and not r["skipped"] and r["template"] not in existing
                  and r["template"] not in record["shown"])
        suggestion = next(unseen, "")
        if suggestion:
            record["shown"].append(suggestion)
            record.update(reminder=suggestion, nextOffer=stamp+WEEK)
        else:
            record["nextOffer"] = record["expires"]
        ctx.save(record)
