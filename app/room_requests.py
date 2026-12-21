"""Scoped room requests. Rebuild a proposal before consent and again before applying it."""

import re
from dataclasses import dataclass

from . import rooms
from .agents import main
from .jobs import Send, finish, step, submit
from .store import require, stale, valid

TOOLS = ("create-room", "open-room", "change-room", "delete-room")
NEW_HINT = "Use /room Board prep | Linus, Analyst | Brief for the lead."


@dataclass
class Review:
    # Only the display text and dependency versions are persisted. Rebuild
    # the executable plan under the requester's current access at each step.
    pins: dict
    question: str
    proposal: dict
    data: rooms.Room | None = None
    brief: str = ""


def literal(text):
    """Recognize narrow sentences from the room guide with explicit names."""
    opening = re.fullmatch(r"(?:please )?open (?:the )?room (.{1,100}?)\.?", text, re.I)
    if opening:
        return "open-room", opening[1]
    change = re.fullmatch(r"(?:please )?make ([^|]+?) the lead of (?:the )?([^|]+?) room"
                          r"(?: and add ([^|]+?))?\.?", text, re.I)
    if change:
        return "change-room", change[2] + " | lead " + change[1] + (" | add " + change[3] if change[3] else "")
    create = re.fullmatch(r"(?:please )?get ([^|]+?) and ([^|]+?) on (?:the )?([^|]{1,100}?)\.?", text, re.I)
    if create:
        title = create[3][:1].upper() + create[3][1:]
        return "create-room", f"{title} | Linus, {create[1]}, {create[2]} | {text}"
    return None


def by_name(records, name, hint):
    matches = [item for item in records if item["name"].casefold() == name.strip().casefold()]
    valid(len(matches) == 1, hint)
    return matches[0]


def find_room(ctx, job, name):
    if job["room"]:
        room = ctx.get(job["room"], "room")
        valid(name.casefold() in ("this", room["name"].casefold()), "Only this room is available here.")
        return room
    return by_name(ctx.all("room"), name, "Choose one room you can open by its exact name.")


def context(ctx, job, agent, tool):
    valid(not (job["schedule"] or job["attachments"] or job["handoff"] or job["skill"] or job["delegatedBy"]
               or job.get("todo")), "Use a direct, unscheduled request without attachments or delegation.")
    if job["room"]:
        valid(tool in ("open-room", "change-room"), "Ask Linus in your own chat.")
        room = ctx.get(job["room"], "room")
        valid(agent["id"] == room["lead"], "Only the room lead can propose a change here.")
    else:
        valid(agent["lead"], "Ask Linus in a private conversation.")
    if tool != "open-room":
        valid(job["permission"] != "Read only", "This agent is read only.")


def candidates(ctx, shared=False):
    return [a for a in ctx.all("agent") if not a["archived"] and (not shared or a["scope"] == "workspace")]


def named_agent(agents, label):
    return by_name(agents, label, "Use the exact, unique name of an available agent.")


def unique(ctx, label, except_id=""):
    valid(0 < len(label) <= 100 and label.isprintable(), "Use a room name up to 100 characters on one line.")
    valid(not any(r["id"] != except_id and r["name"].casefold() == label.casefold() for r in ctx.all("room")),
          "Choose a different room name. A room with this name already exists.")


def create(ctx, arg):
    parts = [part.strip() for part in arg.split("|", 2)]
    valid(len(parts) == 3 and all(parts), NEW_HINT)
    title, labels, brief = parts
    unique(ctx, title)
    valid(len(brief) <= 4000 and not brief.startswith("@"), "Give the lead a brief of up to 4,000 characters.")
    agents = candidates(ctx)
    names = labels.split(",")
    valid(1 <= len(names) <= 12, "Select up to 12 agents.")
    chosen = [named_agent(agents, name) for name in names]
    versions = {a["id"]: a["version"] for a in chosen}
    valid(len(versions) == len(chosen), "Name each agent once.")
    lead = chosen[0]
    room = rooms.Room(name=title, agents=list(versions), lead=lead["id"], goal=brief)
    description = [
        "Private · Only you and these agents",
        "Agents · " + ", ".join(a["name"] for a in chosen),
        f"Lead · {lead['name']} · {lead['model']}",
        "Location · Agent default", "Access · Ask me first",
        "", "Post this brief as you and queue a turn for the lead", brief,
    ]
    return Review(dict(operation="create", agents=versions), f"Create “{title}” and post the brief?",
                  dict(tool="create-room", name=title, text="\n".join(description)), room, brief)


def build(ctx, job, tool, arg):
    agent = ctx.get(job["agent"], "agent")
    context(ctx, job, agent, tool)
    if tool == "create-room":
        return create(ctx, arg)
    from .room_changes import change, removal
    if tool == "delete-room":
        return removal(ctx, job, arg)
    valid(tool == "change-room", "Use a supported room operation.")
    return change(ctx, job, arg)


def prepare(ctx, job, tool, arg):
    from .runner import waiting
    if tool == "open-room":
        context(ctx, job, ctx.get(job["agent"], "agent"), tool)
        room = find_room(ctx, job, arg)
        job["roomLink"] = room["id"]
        step(job, "Checked current room membership", "Rooms")
        return finish(ctx, job, "completed", room["name"])
    plan = build(ctx, job, tool, arg)
    job.update(roomRequest=plan.pins, roomArgument=arg, proposal=plan.proposal)
    step(job, "Prepared the room request for review", "Rooms")
    return waiting(ctx, job, "approval", plan.question)


def check(ctx, job):
    request = build(ctx, job, job["proposal"]["tool"], job["roomArgument"])
    if request.pins != job["roomRequest"] or request.proposal != job["proposal"]:
        stale()
    return request


def approve(ctx, job, response):
    deleting = job["roomRequest"]["operation"] == "delete"
    if deleting:
        valid(response.choice == "delete-room" and response.name == job["proposal"]["name"] and not response.text,
              "Type the exact room name to confirm deletion.")
    else:
        valid(response.choice == "approve" and not response.text and not response.name,
              "Decline and start again to change the request.")
    check(ctx, job)
    if deleting:
        job["confirmedDeletion"] = True


def apply(ctx, job):
    require(job["decision"] == "approved")
    plan = check(ctx, job)
    operation = plan.pins["operation"]
    if operation == "delete":
        require(job.get("confirmedDeletion"))
        rooms.delete(ctx, rooms.Delete(id=plan.pins["id"], version=plan.pins["version"], name=plan.proposal["name"]))
        step(job, "Removed the room and its contents", "Rooms")
        return finish(ctx, job, "completed", f"Deleted {plan.proposal['name']}.")
    room = rooms.save_room(ctx, plan.data, approved_job=job["id"])
    job.update(roomLink=room["id"], roomVersion=room["version"])
    if operation == "create":
        step(job, "Created the private room", "Rooms")
        first = submit(ctx, Send(thread=main(ctx, room)["id"], prompt=plan.brief))
        job["briefJob"] = first["id"]
        step(job, "Posted the reviewed brief as the requester", "Rooms")
        result = f"Created {room['name']} and queued its first request."
    else:
        step(job, "Applied the listed changes together", "Rooms")
        result = f"Updated {room['name']}."
    return finish(ctx, job, "completed", result)
