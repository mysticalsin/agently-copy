"""Person-to-person room tasks. Updates and reminders stay inside the room."""

from typing import Literal

from pydantic import Field

from .actions import Edit, action
from .store import Context, now, require, valid

ACTIVE = ("open", "blocked")
DELAYS = {"Never": 0, "Hourly": 3_600_000, "Daily": 86_400_000, "Every three days": 259_200_000}


def pending(item, actor):
    if item["state"] not in ACTIVE:
        return False
    return item["assignee"] == actor or (item["state"] == "blocked" and item["owner"] == actor)


def record(item, event, actor, note="", stamp=None):
    stamp = now() if stamp is None else stamp
    item["events"].append(dict(event=event, by=actor, at=stamp, note=note,
                               assignee=item["assignee"], count=item["nudges"]))
    if len(item["events"]) > 100:
        item["events"] = item["events"][-100:]
        item["trimmed"] = True
    delay = DELAYS[item["cadence"]]
    item["next"] = stamp + delay if item["state"] == "open" and delay else 0


def participant(ctx, room, actor):
    valid((actor == room["owner"] or actor in room["members"]) and ctx.member(actor),
          "Choose a person who is still in this room.")


class Add(Edit):
    assignee: str = Field(min_length=1, max_length=254)
    title: str = Field(min_length=1, max_length=180)
    text: str = Field("", max_length=4000)
    cadence: Literal["Never", "Hourly", "Daily", "Every three days"] = "Never"


@action("room.assign", Add)
def assign(ctx, p):
    from .agents import main
    room = ctx.get(p.id, "room", version=p.version)
    participant(ctx, room, p.assignee)
    thread = main(ctx, room)
    valid(not thread["closed"], "Reopen this room first.")
    item = dict(room=room["id"], thread=thread["id"], lead=room["lead"], state="open", nudges=0,
                events=[], **p.model_dump(exclude={"id", "version"}))
    record(item, "Assigned", ctx.actor)
    return ctx.create("roomTask", item, "room")


class Update(Edit):
    operation: Literal["progress", "block", "complete", "cancel", "reassign", "resume"]
    assignee: str = ""
    note: str = Field("", max_length=2000)


@action("room.task", Update)
def update(ctx, p):
    item = ctx.get(p.id, "roomTask", version=p.version)
    room = ctx.get(item["room"], "room")
    valid(item["state"] in ACTIVE, "This task is closed.")
    manages = ctx.actor in (room["owner"], item["owner"])
    assigned = item["assignee"] == ctx.actor
    valid(p.operation == "reassign" or not p.assignee, "Choose Reassign to change the assignee.")
    if p.operation == "cancel":
        require(manages)
        item.update(state="cancelled")
        event = "Cancelled"
    elif p.operation == "reassign":
        require(manages)
        participant(ctx, room, p.assignee)
        valid(p.assignee != item["assignee"], "Choose another person.")
        item.update(assignee=p.assignee, state="open", nudges=0)
        event = "Reassigned"
    else:
        require(assigned)
        if p.operation == "complete":
            valid(p.note, "Record an outcome to complete the task.")
            item.update(state="completed")
            event = "Completed"
        elif p.operation == "block":
            valid(item["state"] == "open" and p.note, "Explain what is blocking this open task.")
            item.update(state="blocked")
            event = "Blocked"
        elif p.operation == "resume":
            valid(item["state"] == "blocked", "Only a blocked task can resume.")
            item.update(state="open", nudges=0)
            event = "Resumed"
        else:
            valid(item["state"] == "open" and p.note, "Add a progress note to an open task.")
            item.update(nudges=0)
            event = "Progress"
    record(item, event, ctx.actor, p.note)
    return ctx.save(item)


def retire(ctx, room, leaving):
    """Call while the departing member can still read this room."""
    if not leaving:
        return
    for item in ctx.all("roomTask"):
        if item["room"] != room["id"] or item["state"] not in ACTIVE:
            continue
        if item["assignee"] in leaving or item["owner"] in leaving:
            item.update(state="cancelled")
            record(item, "Cancelled", "", "A participant left this room.")
            ctx.save(item)


def due(db, stamp):
    # Catch up once per task, even when a laptop wakes after a long absence.
    rows = db.execute("SELECT workspace,id,owner FROM entries WHERE kind='roomTask' "
                      "AND json_extract(data,'$.next') BETWEEN 1 AND ? ORDER BY rowid LIMIT 100",
                      (stamp,)).fetchall()
    for wid, key, author in rows:
        if not db.execute("SELECT 1 FROM members WHERE workspace=? AND address=?", (wid, author)).fetchone():
            continue
        ctx = Context(db, wid, author)
        item = ctx._load(key)
        if not ctx.visible(item) or item["state"] != "open":
            continue
        room = ctx.get(item["room"], "room")
        if item["assignee"] not in [room["owner"], *room["members"]] or not ctx.member(item["assignee"]):
            retire(ctx, room, {item["assignee"]})
            continue
        item["nudges"] += 1
        record(item, "Follow-up", "", stamp=stamp)
        if item["nudges"] >= 3:
            item.update(state="blocked")
            record(item, "Blocked", "", "No update after three follow-ups.", stamp)
        ctx.save(item)
