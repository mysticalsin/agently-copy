"""Prepare a bounded list of proposed changes to one visible room."""

from . import rooms
from .room_requests import Review, candidates, find_room, named_agent, unique
from .store import require, valid


def contents(ctx, room, except_job):
    return {row["id"]: row["version"] for row in ctx.many(
        "SELECT id,version FROM entries WHERE scope='room' AND workspace=? AND id!=? "
        "AND json_extract(data,'$.room')=?", ctx.wid, except_job, room["id"])}


def removal(ctx, job, name):
    room = find_room(ctx, job, name)
    require(room["owner"] == ctx.actor, "Only the owner can delete this room.")
    items = contents(ctx, room, job["id"])
    pins = dict(operation="delete", id=room["id"], version=room["version"], contents=items)
    text = (f"{len(items)} room records will be removed, including conversations, tasks, room memory, "
            "files and schedules. Active work will stop. All participants lose access. "
            "Workspace agents stay available. You cannot undo this.")
    return Review(pins, f"Delete “{room['name']}”?", dict(tool="delete-room", name=room["name"], text=text))


def commands(parts):
    aliases = {"name": "name", "goal": "goal", "access": "permission", "location": "location",
               "lead": "lead", "share": "shared", "private": "shared"}
    changes, group = {}, {"add": [], "remove": [], "invite": [], "exclude": []}
    valid(1 <= len(parts) <= 60, "List the room changes after |.")
    for part in parts:
        key, _, value = part.partition(" ")
        key, value = key.lower(), value.strip()
        if key in ("share", "private"):
            valid(not value, "Use share or private on its own.")
            value = key == "share"
        else:
            valid(value, "Include a value for each change.")
        if key in group:
            group[key].append(value)
        else:
            valid(key in aliases, "Use name, goal, lead, location, access, add, remove, invite, exclude, share or private.")
            valid(aliases[key] not in changes, "List each new setting only once.")
            changes[aliases[key]] = value
    return changes, group


def choose(value, options):
    match = next((o for o in options if o.casefold() == value.casefold()), "")
    valid(match, "Choose " + " or ".join(options) + ".")
    return match


def change(ctx, job, arg):
    name, *parts = [part.strip() for part in arg.split("|")]
    room = find_room(ctx, job, name)
    edits, roster = commands(parts)
    owner = room["owner"] == ctx.actor
    if not owner:
        require(room["shared"] and set(edits) <= {"name"} and not roster["exclude"] and not roster["remove"],
                "Only the room owner can approve these changes.")
    shared = edits.get("shared", room["shared"])
    if "name" in edits:
        unique(ctx, edits["name"], room["id"])
    if "goal" in edits:
        valid(len(edits["goal"]) <= 4000, "Keep the goal under 4,001 characters.")
    if "permission" in edits:
        edits["permission"] = choose(edits["permission"], ["Read only", "Ask me first"])
    if "location" in edits:
        edits["location"] = choose(edits["location"], ["Agent default", "Local"])

    members = list(room["members"])
    if not shared:
        valid(not roster["invite"] and not roster["exclude"], "Share a room before selecting people.")
        members.clear()
    for address in roster["invite"]:
        address = address.lower()
        valid(ctx.member(address) and address not in [room["owner"], *members],
              "Choose a workspace member who is not in this room.")
        members.append(address)
    for address in roster["exclude"]:
        address = address.lower()
        valid(address in room["members"] and address in members, "Choose a current member other than the owner.")
        members.remove(address)

    # A shared chat must never offer a private agent by name, even if the
    # requester also wants to make this room private.
    pool = candidates(ctx, shared or bool(job["room"] and room["shared"]))
    current = [ctx.get(key, "agent") for key in room["agents"]]
    selected = list(current)
    for label in roster["remove"]:
        agent = named_agent(current, label)
        valid(agent in selected, "Remove each agent only once.")
        selected.remove(agent)
    for label in roster["add"]:
        valid(room["permission"] != "Just do it", "Lower room access before adding an agent.")
        agent = named_agent(pool, label)
        valid(agent not in selected and agent not in current, "Choose a new agent to add.")
        selected.append(agent)
    valid(1 <= len(selected) <= 12 and len(selected)+len(members)+1 <= 50,
          "Choose 1 to 12 agents and at most 50 participants including the owner.")
    valid(all(not a["archived"] and (not shared or a["scope"] == "workspace") for a in selected),
          "Check for archived or private agents before sharing.")
    if "lead" in edits:
        edits["lead"] = named_agent(selected, edits["lead"])["id"]
    ids = [a["id"] for a in selected]
    valid(edits.get("lead", room["lead"]) in ids, "Select a new lead on the same card before removing this one.")
    valid(not shared or edits.get("permission", room["permission"]) != "Just do it",
          "Shared rooms require review before saving.")

    named = {a["id"]: a for a in [*current, *selected]}
    lines = []
    for field, value in edits.items():
        before = room[field]
        if before == value:
            continue
        if field == "lead":
            before, value = named[before]["name"], named[value]["name"]
        if field == "shared":
            lines.append("Share with selected teammates" if value else "Make private · Remove all teammates")
        else:
            label = "Access" if field == "permission" else field.capitalize()
            lines.append(f"{label} · {before or 'None'} → {value}")
    lines += ["Remove agent · " + a["name"] for a in current if a not in selected]
    lines += ["Add agent · " + a["name"] for a in selected if a not in current]
    lines += ["Remove person · " + a for a in room["members"] if a not in members]
    lines += ["Add person · " + a for a in members if a not in room["members"]]
    valid(lines, "The room already has these settings.")
    pins = dict(operation="change", id=room["id"], version=room["version"],
                agents={key: a["version"] for key, a in named.items()})
    if roster["invite"]:
        lines.append("New members will see this room’s whole history.")
        pins["contents"] = contents(ctx, room, job["id"])
    edits.update(members=members, agents=ids)
    if any(key not in ("name", "goal") and room[key] != value for key, value in edits.items()):
        lines.append("Active work will stop and room schedules will pause.")
    original = {key: room[key] for key in rooms.Room.model_fields if key in room}
    updated = rooms.Room(**{**original, **edits})
    proposal = dict(tool="change-room", name=room["name"], text="\n".join(lines))
    return Review(pins, f"Change “{room['name']}”?", proposal, updated)
