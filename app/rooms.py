"""Private and shared rooms. Roster changes and dependent jobs commit together."""

from pydantic import Field

from .actions import Edit, Input, action
from .agents import available, from_template, main, stop_dependent
from .catalog import TEAMS
from .store import valid, require


class Room(Input):
    id: str = ""
    version: int = 0
    name: str = Field(min_length=1, max_length=100)
    agents: list[str] = Field(min_length=1, max_length=50)
    members: list[str] = Field(default_factory=list, max_length=500)
    lead: str = ""
    goal: str = Field("", max_length=4000)
    rules: str = Field("", max_length=10000)
    shared: bool = False
    reports: str = ""
    location: str = "Local"


@action("room.save", Room)
def save_room(ctx, p):
    room = ctx.get(p.id, "room", own=True, version=p.version) if p.id else None
    valid(p.location == "Local", "Only a local runner is configured.")
    valid(not p.reports or ctx.member(p.reports), "Choose someone in the workspace.")
    valid(len(set(p.agents)) == len(p.agents), "Remove duplicate agents.")
    valid(not p.lead or p.lead in p.agents, "Choose a room participant as lead.")
    valid(ctx.actor not in p.members and all(ctx.member(x) for x in p.members),
          "Choose teammates from this workspace.")
    shared = p.shared or bool(p.members)
    for key in p.agents:
        agent = available(ctx, key)
        valid(not shared or agent["scope"] == "workspace",
              f"Share {agent['name']} with the workspace or remove it first.")
    data = p.model_dump(exclude={"id", "version"})
    data.update(members=list(dict.fromkeys(p.members)), shared=shared, lead=p.lead or p.agents[0])
    if room:
        if any(room[k] != data[k] for k in ("agents", "members", "lead", "shared", "rules")):
            stop_dependent(ctx, room["id"], "Room participants or policy changed.", True)
        room.update(data)
        return ctx.save(room, history=True)
    room = ctx.create("room", data)
    main(ctx, room)
    return room


@action("room.leave", Edit)
def leave(ctx, p):
    room = ctx.get(p.id, "room", version=p.version)
    require(room["owner"] != ctx.actor, "The room’s owner can delete it instead.")
    stop_dependent(ctx, room["id"], "Room participants changed.", True)
    room["members"].remove(ctx.actor)
    ctx.save(room)


class Delete(Edit):
    name: str


@action("room.delete", Delete)
def delete(ctx, p):
    room = ctx.get(p.id, "room", own=True, version=p.version)
    valid(p.name == room["name"], "Type the exact room name to confirm.")
    stop_dependent(ctx, p.id, "Room deleted.", True)
    ctx.db.execute("DELETE FROM entries WHERE workspace=? AND scope='room' "
                   "AND json_extract(data,'$.room')=?", (ctx.wid, p.id))
    ctx.remove(room)


class Team(Input):
    template: str
    name: str = Field(min_length=1, max_length=100)
    shared: bool = False
    choices: dict[str, str] = Field(default_factory=dict)
    lead: str = ""


@action("team.hire", Team)
def hire_team(ctx, p):
    team = next((t for t in TEAMS if t["name"] == p.template), None)
    valid(team, "Choose a team from the catalog.")
    roster = {}
    for spec in team["agents"]:
        label = spec["name"]
        choice = p.choices.get(label, "new")
        if choice == "skip":
            continue
        if choice == "new":
            agent = from_template(ctx, spec, "workspace" if p.shared else "private")
        else:
            agent = available(ctx, choice)
        roster[label] = agent["id"]
    valid(roster and (not p.lead or p.lead in roster), "Keep at least one agent to lead the room.")
    valid(len(roster) == len(set(roster.values())), "Choose a different agent for each role.")
    room = save_room(ctx, Room(name=p.name, agents=list(roster.values()), shared=p.shared,
                               lead=roster.get(p.lead, ""), goal=team["purpose"]))
    return dict(room=room, roster=roster)
