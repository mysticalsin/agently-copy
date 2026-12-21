"""Private commitments. A to-do is not a request for permission.

People write their own cards. A promise additionally points at an exact,
reviewed Brain record, without implicitly copying the note into any chat.
"""

from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field

from . import agents, jobs, settings
from .actions import Edit, Input, action
from .store import now, require, stale, valid


class Details(Input):
    title: str = Field(min_length=1, max_length=160)
    text: str = Field("", max_length=4000)
    due: str = Field("", max_length=10)
    zone: str = Field("UTC", min_length=1, max_length=120)


class Add(Details):
    type: Literal["todo", "mine", "theirs"] = "todo"
    note: Edit | None = None


class Change(Details, Edit):
    pass


class Decision(Edit):
    choice: Literal["done", "dismiss", "tomorrow", "week", "restore", "not-promise"]
    zone: str = Field("UTC", min_length=1, max_length=120)


class Clear(Input):
    items: list[Edit] = Field(min_length=1, max_length=1000)


class Assignment(Edit):
    instructions: str = Field(min_length=1, max_length=8000)


def clock(ctx, fallback):
    key = settings.personal(ctx)["zone"]
    if key == "Automatic":
        key = fallback
    valid(key != "Automatic", "Choose a time zone.")
    settings.check_zone(key)
    return ZoneInfo(key)


def stamp(day, hour, zone):
    return int(datetime.combine(day, time(hour), zone).timestamp() * 1000)


def details(ctx, p, promise):
    zone = clock(ctx, p.zone)
    release = 0
    if p.due:
        try:
            due = date.fromisoformat(p.due)
        except ValueError:
            valid(False, "Enter the date as YYYY-MM-DD.")
        valid(due.isoformat() == p.due and 1970 <= due.year <= 9998, "Choose a valid calendar date.")
        # A promise becomes overdue after the whole due date. Ordinary tasks
        # appear two calendar days ahead. Persist instants across restarts.
        first = due + timedelta(days=1 if promise else -2)
        release = stamp(first, 0, zone)
    else:
        valid(not promise, "A promise needs a due date.")
    future = release > now()
    return dict(title=p.title, text=p.text, due=p.due, zone=zone.key,
                state="upcoming" if future else "open", wake=release if future else 0)


def note_allowed(ctx, note, agent):
    if not (note and note["owner"] == ctx.actor and note["kind"] == "knowledge"
            and note["scope"] == "private" and note["state"] == "approved"
            and (not note["agent"] or note["agent"] == agent) and note["text"]):
        return False
    source = ctx._load(note["source"])
    return bool(source and source["scope"] == "private" and source["owner"] == ctx.actor
                and source["kind"] == "source" and source["enabled"] and not source.get("folder"))


def current(ctx, item):
    if not item["note"]:
        return True
    note = ctx._load(item["note"])
    lead = ctx._load(item["agent"])
    return bool(lead and "Brain" in lead["tools"] and note_allowed(ctx, note, item["agent"]) and note["version"] == item["noteVersion"])


def ready(ctx, item):
    return item["owner"] == ctx.actor and item["state"] == "open" and current(ctx, item)


def live(ctx, p):
    item = ctx.get(p.id, "todo", own=True, version=p.version)
    valid(current(ctx, item), "This Brain note changed. Check the source before using this promise.")
    return item


@action("todo.create", Add)
def create(ctx, p):
    lead = agents.lead(ctx)
    thread = agents.main(ctx, lead)
    promise = p.type != "todo"
    valid(promise == bool(p.note), "Link a promise to an approved personal Brain note.")
    if p.note:
        note = ctx.get(p.note.id, "knowledge", own=True, version=p.note.version)
        valid("Brain" in lead["tools"] and note_allowed(ctx, note, lead["id"]), "Choose an enabled personal note available to Linus.")
        valid(not any(t["note"] == p.note.id and t["state"] not in ("done", "not-promise", "dismissed")
                      and current(ctx, t) for t in ctx.all("todo")), "This note already has a tracked promise.")
    return ctx.create("todo", dict(**details(ctx, p, promise), thread=thread["id"], agent=lead["id"],
                                   type=p.type, note=p.note.id if p.note else "",
                                   noteVersion=p.note.version if p.note else 0, work="", decided=0))


def idle(ctx, item):
    if item["work"]:
        work = ctx._load(item["work"])
        valid(not work or work["status"] not in jobs.ACTIVE, "Wait for Linus to finish or stop the run first.")


@action("todo.edit", Change)
def change(ctx, p):
    item = live(ctx, p)
    idle(ctx, item)
    valid(item["state"] in ("open", "upcoming", "snoozed"), "Restore this item before editing it.")
    item.update(details(ctx, p, item["type"] != "todo"))
    return ctx.save(item, history=True)


@action("todo.decide", Decision)
def decide(ctx, p):
    # Even a card for a withdrawn note can be dismissed.
    item = ctx.get(p.id, "todo", own=True, version=p.version) if p.choice == "dismiss" else live(ctx, p)
    idle(ctx, item)
    item["wake"] = 0
    if p.choice == "restore":
        valid(item["state"] not in ("open", "upcoming"), "This item is already active.")
        if item["note"]:
            valid(not any(t["id"] != item["id"] and t["note"] == item["note"]
                          and t["state"] not in ("done", "not-promise", "dismissed") and current(ctx, t)
                          for t in ctx.all("todo")), "This note already has a tracked promise.")
        item.update(state="open", decided=0)
    else:
        valid(item["state"] in ("open", "upcoming", "snoozed", "delegated"), "This item is already handled.")
        if p.choice in ("tomorrow", "week"):
            zone = clock(ctx, p.zone)
            day = datetime.fromtimestamp(now() / 1000, zone).date()
            target = day + timedelta(days=1 if p.choice == "tomorrow" else 7)
            item.update(state="snoozed", wake=stamp(target, 9, zone), zone=zone.key)
        elif p.choice == "dismiss":
            item["state"] = "dismissed"
        else:
            valid(p.choice != "not-promise" or item["type"] != "todo", "Choose a promise.")
            valid(p.choice != "done" or item["type"] != "theirs", "Use Follow up for a promise made to you.")
            item["state"] = p.choice
        item["decided"] = now()
    return ctx.save(item, history=True)


@action("todo.clear", Clear)
def clear(ctx, p):
    # Bind confirmation to the exact reviewed set, including its revisions.
    tasks = [item for item in ctx.all("todo") if item["type"] == "todo" and ready(ctx, item)]
    if len(tasks) != len(p.items) or {t["id"]: t["version"] for t in tasks} != {x.id: x.version for x in p.items}:
        stale()
    for item in tasks:
        idle(ctx, item)
        item.update(state="dismissed", decided=now())
        ctx.save(item, history=True)
    return {"count": len(tasks)}


@action("todo.delegate", Assignment)
def delegate(ctx, p, retry=""):
    item = live(ctx, p)
    valid(ready(ctx, item) and item["type"] == "todo", "Delegate an active to-do.")
    idle(ctx, item)
    valid("Delegation" in agents.available(ctx, item["agent"])["tools"], "Delegation is off for Linus.")
    job = jobs.submit(ctx, jobs.Send(thread=item["thread"], prompt=p.instructions), retry=retry)
    item.update(state="delegated", work=job["id"], decided=now())
    ctx.save(item)
    job.update(todo=item["id"], todoVersion=item["version"])
    jobs.step(job, "Delegated with the to-do and your instructions", "Needs you")
    return ctx.save(job)


def assigned(ctx, job):
    item = ctx.get(job["todo"], "todo", own=True, version=job["todoVersion"])
    valid(item["state"] == "delegated" and item["work"] == job["id"] and item["thread"] == job["thread"]
          and item["agent"] == job["agent"], "This to-do has changed.")
    return item


def failed(ctx, job):
    item = ctx._load(job["todo"])
    if item and item["owner"] == ctx.actor and item["state"] == "delegated" and item["work"] == job["id"]:
        item.update(state="open", decided=0)
        ctx.save(item)


def retry(ctx, job):
    item = ctx.get(job["todo"], "todo", own=True)
    valid(item["version"] == job["todoVersion"] + 1 and item["work"] == job["id"],
          "This to-do changed. Delegate the latest version from its card.")
    return delegate(ctx, Assignment(id=item["id"], version=item["version"], instructions=job["prompt"]),
                    retry=job["id"])


def wake(db, tick):
    due = db.execute("""UPDATE entries SET version=version+1, updated=?,
        data=json_set(data,'$.state','open','$.wake',0,'$.decided',0)
        WHERE kind='todo' AND json_extract(data,'$.state') IN ('upcoming','snoozed')
        AND json_extract(data,'$.wake') <= ? RETURNING workspace""", (tick, tick)).fetchall()
    for wid in {row[0] for row in due}:
        db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (wid,))
