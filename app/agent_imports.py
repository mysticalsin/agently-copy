"""Create only reviewed text records. No source archives or provider settings."""

import re
from typing import Literal

from pydantic import Field

from .actions import Input, action
from .agents import Hire, make_agent
from .library import Page, author
from .rooms import Room, save_room
from .schedules import Schedule, save as save_schedule
from .store import valid

# This is a backstop for explicit labels, not a guarantee of confidentiality.
# The local review remains necessary for unlabelled private information.
SENSITIVE = re.compile(
    r'\b(?:api[-_ ]?key|access[-_ ]?token|auth(?:orization)?|tokens?|'
    r'password|passphrase|client[-_ ]?secret|secret|cookie|credential)s?["\']?\s*[:=]'
    r'|\bbearer\s+[\w.-]+|-----BEGIN [\w ]*PRIVATE KEY-----'
    r'|https?://[^\s/]+@|https?://[^\s?]+\?\S+=',
    re.I,
)


class Note(Input):
    name: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=50000)
    kind: Literal["page", "skill"]
    reviewed: Literal[True]


class Plan(Input):
    """Only wall-clock recurrences. The new owner must resume each one."""
    name: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=12000)
    frequency: Literal["Daily", "Weekdays", "Monthly", "Hourly"]
    at: str
    zone: str = Field(min_length=1, max_length=80)
    days: list[int] = Field(default_factory=list, max_length=7)
    monthDay: int = 1
    interval: int = 1
    endHour: int = 20
    reviewed: Literal[True]


class Role(Input):
    name: str = Field(min_length=1, max_length=64)
    title: str = Field("", max_length=90)
    face: str = "star"
    purpose: str = Field(min_length=1, max_length=1800)
    instructions: str = Field(min_length=1, max_length=50000)
    rules: str = Field("", max_length=10000)
    origin: Literal["Instructions", "Markdown", "Skill", "Agent JSON", "Claude project", "Crew role", "Copilot"]
    notes: list[Note] = Field(default_factory=list, max_length=15)
    schedules: list[Plan] = Field(default_factory=list, max_length=10)


class Import(Input):
    roles: list[Role] = Field(min_length=1, max_length=12)
    roomName: str = Field("", max_length=100)
    lead: int = Field(default=0, ge=0)
    goal: str = Field("", max_length=1800)


def validate_content(value):
    if isinstance(value, dict):
        for child in value.values():
            validate_content(child)
    elif isinstance(value, list):
        for child in value:
            validate_content(child)
    elif isinstance(value, str):
        valid(not SENSITIVE.search(value) and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value),
              "Remove sensitive or binary content and review the import again.")


@action("agent.import", Import)
def import_roles(ctx, p):
    valid(len(p.roles) == 1 or p.roomName, "Name the team’s private room.")
    valid(p.lead < len(p.roles), "Choose a member of the new team to lead the room.")
    valid(len({r.name.casefold() for r in p.roles}) == len(p.roles),
          "Choose a different name for each agent on the team.")
    valid(len(p.model_dump_json().encode()) <= 1_500_000, "Import a smaller set of records.")
    validate_content(p.model_dump())
    records, roster = [], {}
    for role in p.roles:
        spec = role.model_dump(exclude={"origin", "notes", "schedules"})
        agent = make_agent(ctx, Hire(**spec, permission="Ask me first", tools=[]))
        roster[role.name] = agent["id"]
        pages, skills, plans = [], [], []
        for note in role.notes:
            if note.kind == "page":
                page = author(ctx, Page(name=note.name, text=note.text, agent=agent["id"]))
                pages.append(page["id"])
            else:
                skill = ctx.create("skill", dict(name=note.name, instructions=note.text))
                skills.append(skill["id"])
        for plan in role.schedules:
            schedule = Schedule(**plan.model_dump(exclude={"reviewed"}), agent=agent["id"], enabled=False)
            plans.append(save_schedule(ctx, schedule)["id"])
        records.append(dict(agent=agent["id"], origin=role.origin, pages=pages,
                            skills=skills, schedules=plans))
    room = ""
    if p.roomName:
        keys = list(roster.values())
        saved = save_room(ctx, Room(name=p.roomName, agents=keys, lead=keys[p.lead], goal=p.goal))
        saved.update(template="", roster=roster)
        room = ctx.save(saved)["id"]
    return ctx.create("agentImport", dict(roles=records, target=room or records[0]["agent"], team=bool(room)))
