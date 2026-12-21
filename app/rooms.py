"""Private and shared rooms. Roster changes and dependent jobs commit together."""

from typing import Literal

from pydantic import Field

from . import room_tasks
from .actions import Edit, Input, action
from .agents import Hire, available, from_template, main, make_agent, stop_dependent
from .catalog import TEAMS
from .store import valid, require


class Room(Input):
    id: str = ""
    version: int = 0
    name: str = Field(min_length=1, max_length=100)
    agents: list[str] = Field(min_length=1, max_length=12)
    members: list[str] = Field(default_factory=list, max_length=49)
    shareAgents: list[Edit] = Field(default_factory=list, max_length=12)
    lead: str = ""
    goal: str = Field("", max_length=4000)
    rules: str = Field("", max_length=10000)
    shared: bool = False
    reports: str = ""
    location: Literal["Agent default", "Local"] = "Agent default"
    permission: Literal["Read only", "Ask me first", "Just do it"] = "Ask me first"
    plan: str = ""


@action("room.save", Room)
def save_room(ctx, p, *, approved_job=""):
    room = ctx.get(p.id, "room", version=p.version) if p.id else None
    owner = room["owner"] if room else ctx.actor
    if owner != ctx.actor:
        # The public editor is owner-only. A reviewed request may add
        # participants to an already shared room or rename it. Nothing else.
        require(approved_job and room["shared"] and p.shared and not p.shareAgents)
        require(set(room["members"]) <= set(p.members) and set(room["agents"]) <= set(p.agents))
        require(all(getattr(p, key) == room.get(key, "") for key in
                    ("goal", "lead", "rules", "reports", "location", "permission")))
    valid(not p.reports or ctx.member(p.reports), "Choose someone in the workspace.")
    valid(len(set(p.agents)) == len(p.agents), "Remove duplicate agents.")
    valid(not p.lead or p.lead in p.agents, "Choose a room participant as lead.")
    valid(owner not in p.members and all(ctx.member(x) for x in p.members),
          "Choose teammates from this workspace.")
    valid(len(set(p.members)) == len(p.members), "Remove duplicate people.")
    valid(1 + len(p.agents) + len(p.members) <= 50, "Choose up to 50 people and agents, including yourself.")
    shared = p.shared or bool(p.members)
    valid(not shared or p.permission != "Just do it", "Shared rooms require review before saving.")
    # Sharing a room never implicitly publishes a specialist. Explicit selections
    # include the version of the instructions reviewed in the room form. These
    # edits commit or roll back together with the room and its membership.
    if p.shareAgents:
        from .agents import Change, change
        require(ctx.admin)
        selected = {item.id for item in p.shareAgents}
        valid(shared and selected <= set(p.agents) and len(selected) == len(p.shareAgents),
              "Review the agents being added to the shared room.")
        for item in p.shareAgents:
            agent = ctx.get(item.id, "agent", own=True, version=item.version)
            valid(not agent["lead"] and agent["scope"] == "private", "Choose a private specialist.")
            change(ctx, Change(id=item.id, version=item.version, changes=dict(scope="workspace")))
    for key in p.agents:
        agent = available(ctx, key)
        valid(not shared or agent["scope"] == "workspace",
              f"Share {agent['name']} with the workspace or remove it first.")
    if p.plan:
        job = ctx.get(p.plan, "job", own=True)
        valid(not room and "roomPlan" in job and job["status"] == "completed", "Choose a room plan.")
        valid(not any(item["job"] == p.plan for item in ctx.all("roomSetup")),
              "This plan was already used.")
    data = p.model_dump(exclude={"id", "version", "plan", "shareAgents"})
    data.update(members=list(dict.fromkeys(p.members)), shared=shared, lead=p.lead or p.agents[0])
    if room:
        if any(room.get(k) != data[k] for k in (
            "agents", "members", "lead", "shared", "rules", "location", "permission"
        )):
            stop_dependent(ctx, room["id"], "Room participants or policy changed.", True, except_job=approved_job)
        room_tasks.retire(ctx, room, set(room["members"]) - set(p.members))
        room.update(data)
        return ctx.save(room, history=True)
    room = ctx.create("room", data)
    main(ctx, room)
    if p.plan:
        ctx.create("roomSetup", dict(job=p.plan, target=room["id"]))
    return room


@action("room.leave", Edit)
def leave(ctx, p):
    room = ctx.get(p.id, "room", version=p.version)
    require(room["owner"] != ctx.actor, "The room’s owner can delete it instead.")
    stop_dependent(ctx, room["id"], "Room participants changed.", True)
    room_tasks.retire(ctx, room, {ctx.actor})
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


class CustomRole(Input):
    name: str = Field(min_length=1, max_length=64)
    purpose: str = Field(min_length=1, max_length=1800)
    face: str = "star"


class Team(Input):
    template: str
    custom: list[CustomRole] = Field(default_factory=list, max_length=12)
    goal: str = Field("", max_length=1800)
    name: str = Field(min_length=1, max_length=100)
    shared: bool = False
    choices: dict[str, str] = Field(default_factory=dict)
    names: dict[str, str] = Field(default_factory=dict)
    tools: dict[str, list[str]] = Field(default_factory=dict)
    lead: str = ""
    proposal: str = ""
    location: str = "Local"
    zone: str = "UTC"
    schedules: list[str] = Field(default_factory=list, max_length=8)


@action("team.hire", Team)
def hire_team(ctx, p):
    team = next((t for t in TEAMS if t["name"] == p.template), None)
    if p.custom:
        valid(not p.proposal and not p.template and p.goal, "Describe the team’s goal.")
        valid(len(set(r.name.casefold() for r in p.custom)) == len(p.custom),
              "Choose different names for each role.")
        team = dict(agents=[r.model_dump() for r in p.custom], schedules=[], purpose=p.goal)
    valid(team, "Choose a team from the catalog.")
    from .agents import Change, change
    from .schedules import Schedule, save
    valid(p.location == "Local", "Only local execution is connected.")
    valid(not p.shared or ctx.admin, "Only an admin can add shared agents.")
    roles = [spec["name"] for spec in team["agents"]]
    valid(not p.lead or p.lead == roles[0], "The team includes its lead.")
    valid(p.choices.get(roles[0], "new") == "new", "Hire a new team lead.")
    valid(set(p.choices) | set(p.names) | set(p.tools) <= set(roles), "Unknown team role.")
    if p.proposal:
        job = ctx.get(p.proposal, "job", own=True)
        valid(job.get("teamProposal") == p.template and job["status"] == "completed",
              "Open this team's proposal in chat.")
        valid(not any(link["job"] == p.proposal for link in ctx.all("hire")),
              "This team was already hired.")
    roster = {}
    for spec in team["agents"]:
        label = spec["name"]
        choice = p.choices.get(label, "new")
        if choice == "skip":
            continue
        if choice == "new":
            scope = "workspace" if p.shared else "private"
            agent = (make_agent(ctx, Hire(**spec, title=label, scope=scope)) if p.custom
                     else from_template(ctx, spec, scope))
            if label in p.names or label in p.tools:
                changes = {"name": p.names.get(label, label), "tools": p.tools.get(label, agent["tools"])}
                agent = change(ctx, Change(id=agent["id"], version=agent["version"], changes=changes))
        else:
            agent = available(ctx, choice)
        roster[label] = agent["id"]
    valid(roster and (not p.lead or p.lead in roster), "Keep at least one agent to lead the room.")
    valid(len(roster) == len(set(roster.values())), "Choose a different agent for each role.")
    room = save_room(ctx, Room(name=p.name, agents=list(roster.values()), shared=p.shared,
                               lead=roster.get(p.lead, ""), goal=team["purpose"]))
    room.update(template=p.template, roster=roster)
    room = ctx.save(room)
    plans = {a["name"]: a for a in team["schedules"]}
    valid(len(set(p.schedules)) == len(p.schedules) and set(p.schedules) <= plans.keys(),
          "Choose schedules offered by this team.")
    for name in p.schedules:
        task = plans[name]
        valid(task["role"] in roster, "Include the specialist before adding this schedule.")
        # Optional local alternatives are always paused until individually reviewed.
        save(ctx, Schedule(agent=roster[task["role"]], zone=p.zone, name=name, at=task["at"],
                           days=task["days"], frequency="Weekdays", prompt=task["prompt"], enabled=False))
    if p.proposal:
        ctx.create("hire", dict(job=p.proposal, team=p.template, target=room["id"]))
    return dict(room=room, roster=roster)


class Lesson(Edit):
    text: str = Field(min_length=1, max_length=4000)


@action("room.feedback", Lesson)
def feedback(ctx, p):
    """An explicit, visible note from the requester. Never modifies a rule or policy."""
    from .brain import Add, add
    job = ctx.get(p.id, "job", own=True, version=p.version)
    valid(job["room"] and job["status"] == "denied" and job["decision"] == "denied",
          "Choose a declined room proposal.")
    valid(not job.get("lesson"), "You already shared feedback on this decision.")
    room = ctx.get(job["room"], "room")
    note = add(ctx, Add(scope="room", room=room["id"], area="Learnings", slot="Room feedback",
                        title=p.text.splitlines()[0][:90], text=p.text,
                        description="Feedback on a decision in " + room["name"]))
    source = ctx.get(note["source"], "source")
    source["job"] = job["id"]
    ctx.save(source)
    job.update(lesson=note["id"])
    ctx.save(job)
    return note
