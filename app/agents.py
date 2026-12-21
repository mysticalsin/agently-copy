"""Local roster, resumable conversations and reusable instructions."""

from typing import Literal

from pydantic import Field

from .actions import Input, Edit, Target, action
from .catalog import LEAD, FACES, SPECIALISTS
from . import history, skills
from .settings import EFFORTS, PERMISSIONS
from .store import Context, require, valid, now


class Agent(Input):
    name: str = Field(min_length=1, max_length=64)
    face: str = "star"
    title: str = Field("", max_length=90)
    purpose: str = Field(min_length=1, max_length=1800)
    instructions: str = Field("", max_length=50000)
    rules: str = Field("", max_length=10000)
    reports: str = ""
    model: str = ""
    effort: EFFORTS = "Auto"
    permission: PERMISSIONS = "Ask me first"
    location: Literal["Local"] = "Local"
    tools: list[Literal["Brain", "Attachments", "Artifacts", "Drafts", "Memory", "Delegation", "Browser"]] = [
        "Brain", "Attachments", "Artifacts", "Drafts", "Memory", "Delegation"
    ]
    skills: list[str] = Field(default_factory=list, max_length=25)


class Hire(Agent):
    template: str = ""
    scope: Literal["private", "workspace"] = "private"


class Change(Edit):
    changes: dict


def check(ctx, spec, key=None, lead=False, previous=None):
    if spec.scope == "workspace":
        require(ctx.admin and not lead, "Only an administrator can share a specialist.")
    if spec.scope == "workspace" or previous and previous["scope"] == "workspace":
        valid(spec.permission != "Just do it", "Use a safer permission for a shared agent.")
    valid(spec.face in FACES, "Choose an available face.")
    if spec.model and (not previous or previous["model"] != spec.model):
        valid(spec.model in ctx.config["models"], "Model unavailable. Select another model.")
    valid(len(set(spec.skills)) == len(spec.skills), "Duplicate skill.")
    for skill in spec.skills:
        item = skills.resolve(ctx, skill)
        if not previous or skill not in previous["skills"]:
            skills.check_active(ctx, skill)
        valid(item["scope"] == "workspace" or spec.scope == "private",
              "A shared agent can only use shared skills.")
    if spec.reports:
        valid(ctx.member(spec.reports), "Choose a manager in this workspace.")
    if key and spec.scope == "private" and previous["scope"] == "workspace":
        # Other users' personal room names are private, even to the agent owner.
        active = ctx.one("SELECT 1 FROM entries e, json_each(e.data,'$.agents') a "
                         "WHERE e.workspace=? AND e.kind='room' AND a.value=? "
                         "AND (e.owner<>? OR json_extract(e.data,'$.shared')=1)",
                         ctx.wid, key, ctx.actor)
        valid(not active, "Remove this agent from shared or other people’s rooms first.")


def make_agent(ctx, spec, *, lead=False, template=None):
    check(ctx, spec, lead=lead)
    values = spec.model_dump(exclude={"scope"})
    values["model"] = spec.model or ctx.options.get("model", "Local tools")
    if "effort" not in spec.model_fields_set:
        values["effort"] = ctx.options.get("effort", "Auto")
    if template:
        values["template"] = template["name"]
    agent = ctx.create("agent", dict(**values, lead=lead, archived=False,
                                    task=template["task"] if template else "brief"), spec.scope)
    main(ctx, agent)
    return agent


def from_template(ctx, template, scope="private", *, is_lead=False):
    spec = Hire(**{f: template[f] for f in ("name", "face", "purpose", "title")},
                scope=scope)
    return make_agent(ctx, spec, lead=is_lead, template=template)


def lead(ctx):
    existing = next((a for a in ctx.all("agent") if a["lead"] and a["owner"] == ctx.actor), None)
    return existing or from_template(ctx, LEAD, is_lead=True)


def available(ctx, key):
    agent = ctx.get(key, "agent")
    valid(not agent["archived"], "This agent is archived.")
    return agent


@action("agent.hire", Hire)
def hire(ctx, p):
    template = next((s for s in SPECIALISTS if s["name"] == p.template), None)
    valid(not p.template or template, "Choose an available template.")
    return make_agent(ctx, p, template=template)


@action("agent.change", Change)
def change(ctx, p):
    agent = ctx.get(p.id, "agent", own=True, version=p.version)
    valid(not agent["archived"], "Restore the agent before editing.")
    fields = set(Hire.model_fields) - {"template"}
    valid(bool(p.changes) and fields.issuperset(p.changes), "Choose a supported property.")
    valid(not agent["lead"] or not {"name", "face", "scope"}.intersection(p.changes),
          "Linus keeps a fixed name, look and scope.")
    spec = Hire(**{**{f: agent[f] for f in fields if f in agent}, **p.changes})
    check(ctx, spec, p.id, agent["lead"], agent)
    if agent["scope"] != spec.scope:
        stop_dependent(ctx, agent["id"], "Agent sharing changed.")
    agent.update(spec.model_dump(exclude={"template"}))
    if not agent["model"]:
        agent["model"] = ctx.options.get("model", "Local tools")
    return ctx.save(agent, history=True)


def stop_dependent(ctx, key, reason, room=False, *, except_job=""):
    from .jobs import interrupt
    query = ("SELECT id,owner FROM entries WHERE workspace=? AND kind IN ('job','schedule','website') AND "
             + ("json_extract(data,'$.room')=?" if room else
                "(json_extract(data,'$.agent')=? OR json_extract(data,'$.delegatedBy')=?)"))
    for row in ctx.many(query, ctx.wid, *([key] if room else [key, key])):
        if row["id"] == except_job or not ctx.member(row["owner"]):
            continue
        origin = Context(ctx.db, ctx.wid, row["owner"], ctx.config)
        obj = origin._load(row["id"])
        if not origin.visible(obj):
            continue
        if obj["kind"] == "job":
            interrupt(origin, obj, reason)
        elif obj["kind"] == "website":
            from .sites import cancel
            cancel(obj, reason)
            origin.save(obj)
        elif obj["enabled"]:
            obj.update(enabled=False, reason=reason)
            origin.save(obj)


class Archive(Edit):
    archived: bool


@action("agent.archive", Archive)
def archive(ctx, p):
    agent = ctx.get(p.id, "agent", own=True, version=p.version)
    valid(not agent["lead"], "Linus can’t be archived.")
    if p.archived:
        stop_dependent(ctx, p.id, "Agent archived.")
    agent["archived"] = p.archived
    return ctx.save(agent, history=True)


def main(ctx, target):
    room = target["kind"] == "room"
    for t in ctx.all("thread"):
        if t["target"] == target["id"] and t["type"] == "main":
            return t
    return ctx.create("thread", dict(target=target["id"], type="main",
                                     room=target["id"] if room else "", name="Main chat",
                                     model="", closed=False), "room" if room else "private")


@action("thread.main", Target)
def main_chat(ctx, p):
    return main(ctx, available(ctx, p.id))


class Branch(Input):
    parent: str
    type: Literal["side", "job"] = "side"
    name: str = Field("", max_length=120)
    job: str = ""


@action("thread.new", Branch)
def branch(ctx, p):
    thread = ctx.get(p.parent, "thread")
    valid(thread["type"] == "main" and not thread["closed"], "Start from the main chat.")
    if p.type == "job":
        job = ctx.get(p.job, "job")
        valid(job["thread"] == thread["id"] and not job.get("parentJob"), "Choose a job in this chat.")
        for item in ctx.all("thread"):
            if item.get("job") == p.job:
                return item
    if not thread["room"]:
        available(ctx, thread["target"])
    fork = [p.job] if p.type == "job" else [item["id"] for item in history.recent(ctx, p.parent)]
    name = p.name or ("Side chat" if p.type == "side" else job["prompt"][:80])
    return ctx.create("thread", dict(target=thread["target"], type=p.type, parent=p.parent,
                                     fork=fork, cutoff=now(), room=thread["room"], name=name, job=p.job,
                                     model=thread["model"], closed=False), thread["scope"])


@action("thread.change", Change)
def change_thread(ctx, p):
    item = ctx.get(p.id, "thread", version=p.version)
    if item["type"] == "page":
        require(item["owner"] == ctx.actor)
        valid(set(p.changes) == {"model"}, "A page keeps its conversation.")
    if item["room"]:
        require(ctx.get(item["room"], "room")["owner"] == ctx.actor or
                (item["type"] != "main" and item["owner"] == ctx.actor))
    for k, v in p.changes.items():
        if k == "model":
            valid(isinstance(v, str) and (not v or v in ctx.config["models"]), "Unavailable model.")
        elif k == "name" and item["type"] != "main":
            valid(isinstance(v, str) and 0 < len(v.strip()) <= 120, "Enter a short chat name.")
        elif k == "closed" and item["type"] != "main":
            valid(isinstance(v, bool), "Choose open or closed.")
        else:
            valid(False, "This chat property can’t change.")
        item[k] = v
    return ctx.save(item)


class Skill(Input):
    id: str = ""
    version: int = 0
    name: str = Field(min_length=1, max_length=80)
    instructions: str = Field(min_length=1, max_length=50000)
    scope: Literal["private", "workspace"] = "private"


@action("skill.save", Skill)
def save_skill(ctx, p):
    require(ctx.admin or p.scope == "private")
    fields = dict(name=p.name, instructions=p.instructions)
    if not p.id:
        skill = ctx.create("skill", fields, p.scope)
        skills.toggle(ctx, skills.Toggle(key=skill["id"], enabled=True, previous=False))
        return skill
    skill = ctx.get(p.id, "skill", own=True, version=p.version)
    valid(skill["scope"] == p.scope, "Create a new skill to change its audience.")
    skill.update(fields)
    return ctx.save(skill, history=True)


@action("skill.remove", Edit)
def remove_skill(ctx, p):
    skill = ctx.get(p.id, "skill", own=True, version=p.version)
    used = ctx.one("SELECT 1 FROM entries e, json_each(e.data,'$.skills') s "
                   "WHERE workspace=? AND kind='agent' AND s.value=?", ctx.wid, p.id)
    valid(not used, "Turn this skill off for all agents first.")
    switch = skills.activation(ctx, p.id)
    if switch:
        ctx.remove(switch)
    ctx.remove(skill)


class CatalogHire(Input):
    template: str


@action("catalog.hire", CatalogHire)
def hire_catalog(ctx, p):
    template = next((a for a in SPECIALISTS if a["name"] == p.template), None)
    valid(template, "Choose a Marketplace agent.")
    installed = next((a for a in ctx.all("agent") if a.get("template") == p.template
                      and not a["archived"]), None)
    if installed:
        return installed
    agent = from_template(ctx, template)
    agent["setup"] = "apps" if template["apps"] else "schedule"
    return ctx.save(agent)


class Setup(Edit):
    stage: Literal["apps", "schedule", "checks"]
    tools: list[str] | None = None


@action("agent.setup", Setup)
def configure(ctx, p):
    agent = ctx.get(p.id, "agent", own=True, version=p.version)
    valid(not agent["archived"] and agent.get("setup") == p.stage, "This setup step has changed.")
    if p.stage == "checks":
        valid(p.tools is not None and set(p.tools) <= set(agent["tools"]), "Choose from available tools.")
        agent["tools"] = list(dict.fromkeys(p.tools))
        thread = main(ctx, agent)
        if not any(j["thread"] == thread["id"] and not j.get("schedule") for j in ctx.all("job")):
            # A starting request is just an offer. No jobs, approvals or
            # messages are created until the user submits the composer.
            thread["firstJob"] = agent["template"]
            ctx.save(thread)
    agent["setup"] = {"apps": "schedule", "schedule": "checks", "checks": ""}[p.stage]
    return ctx.save(agent)


@action("thread.dismiss-first-job", Edit)
def dismiss_first_job(ctx, p):
    thread = ctx.get(p.id, "thread", own=True, version=p.version)
    valid(thread["type"] == "main" and not thread["room"] and thread.get("firstJob"),
          "This offer is no longer available.")
    thread.pop("firstJob")
    return ctx.save(thread)
