"""Room standing work. Every configuration change is proposed and versioned.

These are bounded, read-only processing steps with an optional new-page review.
Each agent turn runs through the same durable queue and permission boundary as
an individual chat. There is no arbitrary code, external transport or auto-save.
"""

from typing import Literal

from pydantic import Field

from . import jobs
from .actions import Edit, Input, action
from .agents import available
from .store import now, valid


class Spec(Input):
    name: str = Field("Department", min_length=1, max_length=90)
    workers: list[str] = Field(min_length=1, max_length=12)
    reviewer: str
    parallel: int = Field(1, ge=1, le=3)
    task: Literal["Find passages", "Action items", "Summarize"] = "Find passages"
    delivery: Literal["Return to chat", "Review a page"] = "Return to chat"


class Proposal(Input):
    room: str
    revision: int = Field(ge=0)
    spec: Spec | None = None
    restore: str = ""
    resume: bool = False


def current(ctx, room_id):
    return next((x for x in ctx.all("workflow") if x["room"] == room_id), None)


def check(ctx, room, spec):
    members = set(spec["workers"] + [spec["reviewer"], room["lead"]])
    valid(members <= set(room["agents"]), "Choose agents who are still in this room.")
    valid(len(set(spec["workers"])) == len(spec["workers"]), "Select each worker once.")
    valid(spec["reviewer"] not in spec["workers"], "Choose a reviewer who is not doing the work.")
    for key in members:
        person = available(ctx, key)
        valid(not room["shared"] or person["scope"] == "workspace", "Choose shared specialists.")
    lead = available(ctx, room["lead"])
    valid("Delegation" in lead["tools"], "The lead needs Delegation.")
    if spec["delivery"] == "Review a page":
        valid("Artifacts" in lead["tools"] and room.get("permission") != "Read only"
              and lead["permission"] != "Read only", "Choose Return to chat for a read-only room.")


@action("workflow.propose", Proposal)
def propose(ctx, p):
    room = ctx.get(p.room, "room", own=True)
    flow = current(ctx, p.room)
    valid((flow["version"] if flow else 0) == p.revision, "The workflow changed. Reopen it.")
    valid(sum(map(bool, (p.spec, p.restore, p.resume))) == 1, "Choose one workflow change.")
    valid(not any(plan["room"] == p.room and plan["state"] == "pending"
                  for plan in ctx.all("workflowProposal")), "Decide the open change first.")
    if p.resume:
        valid(flow and flow["paused"], "This workflow is not paused.")
        spec = flow["spec"]
        intent = "Resume"
    elif p.restore:
        version = ctx.get(p.restore, "workflowVersion")
        valid(flow and version["room"] == p.room, "Pick a version in this room.")
        intent = f"Bring back v{version['number']}"
        spec = version["spec"]
    else:
        spec = p.spec.model_dump()
        intent = "Change" if flow else "Start"
    check(ctx, room, spec)
    proposal = dict(room=room["id"], state="pending", spec=spec, intent=intent,
                    base=p.revision, roomRevision=room["version"], lead=room["lead"])
    return ctx.create("workflowProposal", proposal, "room")


class Decision(Edit):
    accept: bool


@action("workflow.decide", Decision)
def decide(ctx, p):
    plan = ctx.get(p.id, "workflowProposal", version=p.version, own=True)
    room = ctx.get(plan["room"], "room", own=True)
    valid(plan["state"] == "pending", "This decision is closed.")
    plan.update(state="accepted" if p.accept else "declined", decided=now())
    if not p.accept:
        return ctx.save(plan)
    flow = current(ctx, room["id"])
    valid(plan["roomRevision"] == room["version"] and
          (flow["version"] if flow else 0) == plan["base"],
          "The room or workflow changed. Decline this proposal and reopen the editor.")
    check(ctx, room, plan["spec"])
    number = flow["number"] + 1 if flow else 1
    version = ctx.create("workflowVersion", dict(room=room["id"], number=number,
                         proposal=plan["id"], spec=plan["spec"], lead=room["lead"],
                         intent=plan["intent"]), "room")
    data = dict(spec=plan["spec"], number=number, lead=room["lead"], revision=version["id"])
    if flow:
        flow.update(data)
        if plan["intent"] == "Resume":
            flow.update(paused=0, pausedBy="")
        flow = ctx.save(flow)
    else:
        flow = ctx.create("workflow", dict(**data, room=room["id"], paused=0, pausedBy=""), "room")
    plan.update(revision=version["id"])
    ctx.save(plan)
    return flow


@action("workflow.pause", Edit)
def pause(ctx, p):
    workflow = ctx.get(p.id, "workflow", own=True, version=p.version)
    ctx.get(workflow["room"], "room", own=True)
    valid(not workflow["paused"], "Already paused.")
    workflow.update(paused=now(), pausedBy=ctx.actor)
    return ctx.save(workflow)


def paused(ctx, room_id):
    flow = room_id and current(ctx, room_id)
    return bool(flow and flow["paused"])


def start(ctx, job, room, agent, prompt, files):
    from .runner import waiting
    valid(room and room["lead"] == agent["id"], "Run /work with the room lead.")
    flow = current(ctx, room["id"])
    valid(flow, "Have the room owner start a workflow first.")
    valid(not flow["paused"], "The room’s workflow is paused.")
    valid(flow["lead"] == room["lead"], "Review the workflow after a lead change.")
    valid(not job["handoff"] and all(not f["agent"] for f in files),
          "Use supporting files available to all roles in the room.")
    spec = flow["spec"]
    check(ctx, room, spec)
    valid(job["permission"] != "Read only" or spec["delivery"] == "Return to chat",
          "Select Return to chat before running with Read only.")
    lines = [line.strip() for line in (prompt or job["answer"]).splitlines() if line.strip()]
    if not lines:
        return waiting(ctx, job, "question", "What should the team work on? Use one line per card.")
    valid(len(lines) <= 8 and all(len(line) <= 2000 for line in lines),
          "Use up to 8 cards of 2,000 characters each.")
    roles = spec["workers"]
    cards = [dict(topic=topic, worker=roles[i % len(roles)], reviewer=spec["reviewer"],
                  work="", review="") for i, topic in enumerate(lines)]
    config = {key: available(ctx, key)["version"] for key in roles + [spec["reviewer"]]}
    job.update(phase="coordinate", workflow=flow["revision"], cards=cards, roleVersions=config)
    jobs.step(job, f"Split the request into {len(cards)} cards · v{flow['number']}", "Workflows")
    return ctx.save(job)


def dispatch(ctx, parent, card, index, role):
    is_check = role == "review"
    key = card["reviewer" if is_check else "worker"]
    task = "Review" if is_check else "Work"
    child = jobs.submit(ctx, jobs.Send(thread=parent["thread"], delegate=key,
                        prompt=f"{task} · {card['topic']}", attachments=parent["attachments"]),
                        child_of=parent["id"])
    child.update(card=index, cardRole=role, permission="Read only")
    ctx.save(child)
    card[role] = child["id"]
    jobs.step(parent, f"Card {index + 1} · {child['agentName']} · {task}", "Delegate")


def validate_team(ctx, parent):
    for key, revision in parent["roleVersions"].items():
        valid(available(ctx, key)["version"] == revision, "A role changed. Review the team and retry.")
    for card in parent["cards"]:
        for role in ("work", "review"):
            if card[role]:
                child = ctx.get(card[role], "job")
                if child["status"] == "completed":
                    jobs.validate_job(ctx, child)
                valid(child["status"] not in ("failed", "denied", "cancelled"),
                      "A card stopped. Inspect the card receipt and retry the whole request.")


def coordinate(ctx, job):
    """Only save the parent when dispatching or returning a result, avoiding idle churn."""
    from .runner import waiting
    _, _, lead, _ = jobs.validate_job(ctx, job)
    version = ctx.get(job["workflow"], "workflowVersion")
    spec = version["spec"]
    children = {key: ctx.get(key, "job") for card in job["cards"]
                for key in (card["work"], card["review"]) if key}
    free = spec["parallel"] - sum(task["status"] in jobs.ACTIVE for task in children.values())
    pending = [(index, card, "review" if card["work"] else "work")
               for index, card in enumerate(job["cards"]) if not card["review"] and
               (not card["work"] or children[card["work"]]["status"] == "completed")]
    if pending and free > 0:
        for index, card, role in pending[:free]:
            dispatch(ctx, job, card, index, role)
        return ctx.save(job)
    if pending or any(task["status"] in jobs.ACTIVE for task in children.values()):
        return job
    lines = []
    source_numbers = {}
    for i, card in enumerate(job["cards"], 1):
        result = children[card["work"]]
        check = children[card["review"]]
        refs = []
        for citation in result["citations"]:
            key = citation["id"]
            if key not in source_numbers:
                job["citations"].append(citation)
                source_numbers[key] = len(job["citations"])
            refs.append(f"[{source_numbers[key]}] {citation['title']}")
        lines += [f"## {i}. {card['topic']}", result["result"], "",
                  f"**{check['agentName']} · Review**", check["result"], *refs, ""]
    text = "\n".join(lines).strip()
    valid(len(text) <= 50000, "The report is too long. Request fewer cards.")
    jobs.step(job, f"{lead['name']} collected the checked results", "Workflows")
    if spec["delivery"] == "Review a page":
        name = f"{spec['name']} · {job['id'][:8]}"
        job["proposal"] = dict(name=name, tool="page", text=text)
        return waiting(ctx, job, "approval", f"Save {name}?")
    return jobs.finish(ctx, job, "completed", text)


def run_card(ctx, job):
    """Workers and reviewers read only evidence shared across all assigned roles."""
    from . import brain, runner
    thread, room, agent, files = jobs.validate_job(ctx, job)
    parent = ctx.get(job["parentJob"], "job", own=True)
    valid(parent["status"] == "running" and parent["phase"] == "coordinate", "Work is closed.")
    jobs.validate_job(ctx, parent)
    card = parent["cards"][job["card"]]
    valid(card[job["cardRole"]] == job["id"], "Card assignment changed.")
    spec = ctx.get(parent["workflow"], "workflowVersion")["spec"]
    task = spec["task"]
    topic = card["topic"]
    material = [f["text"] for f in files if f["text"]]
    valid(len(material) == len(files), "One of the attachments has no readable text.")
    if job["cardRole"] == "work":
        if "Brain" in agent["tools"]:
            hits = brain.search(ctx, topic, "", room, 5)
            job["citations"] = [{k: v for k, v in hit.items() if k != "excerpt"} for hit in hits]
            material.extend(hit["excerpt"] for hit in hits)
            jobs.step(job, f"Read {len(hits)} shared sources", "Brain")
        valid(material or job["model"] != "Local tools",
              "No shared evidence. Attach text or add approved knowledge for the team.")
        text = "\n".join(material)
        if job["model"] != "Local tools":
            return runner.model_request(ctx, job, thread, agent, room, text,
                                        f"{task}. Work on this card only. Use plain text. No actions.")
        response = runner.extract(text, topic, 4, actions=task == "Action items")
        jobs.step(job, task, "Card")
        valid(response, "No matching passages for this card. Review the inputs.")
        return jobs.finish(ctx, job, "completed", response)

    original = ctx.get(card["work"], "job", own=True)
    valid(original["status"] == "completed", "Wait for the first agent to finish.")
    valid(not original["citations"] or "Brain" in agent["tools"],
          "The reviewer needs Brain to check the work.")
    job["citations"] = original["citations"]
    jobs.validate_job(ctx, job)
    material.extend(ctx.get(ref["id"], "knowledge")["text"] for ref in job["citations"])
    jobs.step(job, "Checked evidence access before handoff", "Review")
    if job["model"] != "Local tools":
        source = "Response to review:\n" + original["result"] + "\n\nEvidence:\n" + "\n".join(material)
        return runner.model_request(ctx, job, thread, agent, room, source,
                                    "Review only this card. Identify unsupported conclusions. No actions.")
    lines = [line.removeprefix("• ").strip() for line in original["result"].splitlines() if line.strip()]
    matches = sum(any(line in source for source in material) for line in lines)
    jobs.step(job, "Compared returned lines with source text", "Review")
    detail = "Verbatim check only. Meaning and accuracy still need human review."
    return jobs.finish(ctx, job, "completed", f"{matches} of {len(lines)} lines found in the evidence. {detail}")
