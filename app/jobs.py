"""Durable job state machine. Only the worker commits approved side effects."""

import re
from typing import Literal

from pydantic import Field

from . import history, schedule_review, skills
from .actions import Edit, Input, Target, action
from .agents import available
from .extract import filename
from .store import require, now, valid

ACTIVE = ("queued", "running", "waiting")
TERMINAL = ("completed", "failed", "cancelled", "denied")


def step(job, text, tool=""):
    job["steps"].append(dict(at=now(), text=text, tool=tool))


def finish(ctx, job, status, text):
    assert status in TERMINAL and job["status"] in ACTIVE
    if status != "completed" and job.get("cards"):
        for card in job["cards"]:
            for key in (card["work"], card["review"]):
                if key:
                    interrupt(ctx, ctx.get(key, "job"), "The parent workflow stopped.")
    if status != "completed" and job.get("todo"):
        from .todos import failed
        failed(ctx, job)
    job.update(status=status, result=text, ended=now(), wait="", phase="done")
    job.pop("claim", None)
    step(job, status.capitalize())
    return ctx.save(job)


def interrupt(ctx, job, why):
    if job["status"] in ACTIVE:
        return finish(ctx, job, "cancelled", why)
    return job


@action("job.stop", Edit)
def stop(ctx, p):
    job = ctx.get(p.id, "job", own=True)
    # A stop seen during a phase change must still apply to the same job.
    # Terminal jobs are immutable. Retry always has another identity.
    require(p.version <= job["version"])
    text = "Stopped by you."
    if job.get("toolCall") and job.get("claim"):
        text += " A request already sent to the local server may still finish."
    if job.get("browser") and job.get("claim"):
        text += " A public read already sent may finish. Its result will be discarded."
    return interrupt(ctx, job, text)


class Send(Input):
    thread: str
    prompt: str = Field(min_length=1, max_length=32000)
    delegate: str = ""
    attachments: list[str] = Field(default_factory=list, max_length=20)
    skill: str = ""
    handoff: str = ""
    pageVersion: int | None = Field(None, ge=1)


def permission(original, agent, shared, room=None):
    levels = ("Read only", "Ask me first", "Just do it")
    return levels[min(levels.index(original["permission"]), levels.index(agent["permission"]),
                      levels.index(room.get("permission", levels[2])) if room else 2, 1 if shared else 2)]


def participants(ctx, thread, p):
    room = ctx.get(thread["room"], "room") if thread["room"] else None
    sender = available(ctx, room["lead"] if room else thread["target"])
    target = p.delegate
    if p.prompt.startswith("@") and not target:
        names = [a for a in ctx.all("agent") if not a["archived"] and
                 (not room or a["id"] in room["agents"]) and
                 re.match("@" + re.escape(a["name"]) + r"(?=[:,\s]|$)", p.prompt, re.I)]
        valid(len(names) == 1, "Choose a unique recipient with Delegate.")
        target = names[0]["id"]
    agent = available(ctx, target) if target else sender
    if sender["id"] != agent["id"]:
        valid("Delegation" in sender["tools"], "Delegation is off for this agent.")
    if room:
        valid(agent["id"] in room["agents"], "Mention an agent in this room.")
        valid(not room["shared"] or agent["scope"] == "workspace", "Private agent.")
    return room, sender, agent


def attachments(ctx, item, agent):
    files = []
    for key in item["attachments"]:
        attachment = ctx.get(key, "artifact")
        valid("Attachments" in agent["tools"], "Attachments are off for this agent.")
        valid(not attachment["room"] or attachment["room"] == item["room"],
              "That file belongs to another room.")
        valid(not item["room"] or attachment["scope"] == "workspace" or
              attachment["room"] == item["room"], "Add a room copy to share this file.")
        valid(not attachment["agent"] or attachment["agent"] == agent["id"],
              "Choose a file available to the recipient.")
        valid(attachment["size"] <= (5 if attachment["type"] == "Images" else 10) * 1_000_000,
              "Chat files are limited to 10 MB or 5 MB for images.")
        if "fileVersions" in item:
            valid(attachment["version"] == item["fileVersions"].get(key),
                  "An attachment changed. Review the latest file and retry.")
        files.append(attachment)
    return files


def submit(ctx, p, *, retry="", schedule="", child_of=""):
    thread = ctx.get(p.thread, "thread")
    valid(not thread["closed"], "Reopen this chat before sending.")
    room, sender, agent = participants(ctx, thread, p)
    shared = bool(room and room["shared"])
    model = thread["model"] or agent["model"]
    skill, pinned = skills.select(ctx, agent, p.prompt, p.skill, model, room=room)
    valid(len(set(p.attachments)) == len(p.attachments), "Remove duplicate files.")
    if p.handoff:
        prior = ctx.get(p.handoff, "job")
        valid(prior["thread"] == p.thread and prior["status"] == "completed",
              "Choose a completed result in this chat.")
        valid("Delegation" in sender["tools"], "Delegation is off for this agent.")
    job = dict(thread=p.thread, room=thread["room"], agent=agent["id"], agentName=agent["name"],
               prompt=p.prompt, skill=skill, skillRevision=pinned, attachments=p.attachments,
               delegatedBy=sender["id"] if agent["id"] != sender["id"] else "",
               model=model, location=agent["location"], effort=agent["effort"],
               permission=permission(sender, agent, shared or agent["owner"] != ctx.actor, room),
               configVersion=agent["version"], senderVersion=sender["version"],
               phase="plan", status="queued", steps=[], citations=[], wait="", question="",
               started=0, ended=0, answer="", result="", output="", proposal=None, decision="",
               retryOf=retry, handoff=p.handoff, schedule=schedule)
    if thread["type"] == "page":
        from .page_chats import attach
        attach(ctx, job, thread, agent, p.pageVersion)
    else:
        valid(p.pageVersion is None, "Use the page chat for this request.")
    if p.handoff:
        history.handoff(ctx, job, prior, agent, room)
    if child_of:
        job["parentJob"] = child_of
    files = attachments(ctx, job, agent)
    job["fileVersions"] = {f["id"]: f["version"] for f in files}
    if room:
        if not room["goal"] and not child_of and thread["type"] == "main":
            room["goal"] = p.prompt[:4000]
            ctx.save(room, history=True)
        if shared and room["owner"] != ctx.actor and room["location"] == "Local" and not child_of:
            job.update(status="waiting", wait="room", roomApprover=room["owner"],
                       question="Allow this request to run on the room owner’s computer?")
            step(job, "Waiting for the room owner to allow this run", "Room")
    if job["status"] == "queued":
        step(job, "Queued")
    if job["delegatedBy"]:
        step(job, f"{sender['name']} → {agent['name']}", "Delegate")
    if thread.get("firstJob") and not (schedule or child_of):
        thread.pop("firstJob")
        ctx.save(thread)
    return ctx.create("job", job, thread["scope"])


@action("job.send", Send)
def send(ctx, p):
    return submit(ctx, p)


@action("job.retry", Target)
def retry(ctx, p):
    job = ctx.get(p.id, "job", own=True)
    valid(not job.get("parentJob"), "Retry the whole workflow from the lead’s receipt.")
    valid(not job.get("unconfirmed"), "Check the destination. This attempt cannot be retried.")
    valid(job["status"] in ("denied", "cancelled", "failed"), "Only unsuccessful runs can be retried.")
    if (job.get("proposal") or {}).get("tool") == "email":
        valid(not job.get("replacedBy"), "Open the replacement draft.")
        valid(job["decision"] != "deferred", "Restore this draft before reviewing it.")
        from .mail import retry as retry_draft
        return retry_draft(ctx, job)
    if job.get("toolCall"):
        from .local_tools import propose, ToolCall
        return propose(ctx, ToolCall.model_validate(job["toolCall"]), retry=p.id)
    if job.get("todo"):
        from .todos import retry as retry_todo
        return retry_todo(ctx, job)
    schedule = None
    if job["schedule"]:
        from . import schedules
        schedule = ctx.get(job["schedule"], "schedule", own=True)
        schedules.check_manual(ctx, schedule)
    attempt = submit(ctx, Send(thread=job["thread"], delegate=job["agent"], prompt=job["prompt"],
                               skill=job["skill"], attachments=job["attachments"], handoff=job["handoff"]),
                     retry=p.id, schedule=job["schedule"])
    if schedule:
        if job.get("folderEvent"):
            attempt["folderEvent"] = True
        schedules.mark_job(ctx, schedule, attempt, now(), "Retry")
        ctx.save(schedule)
    if job.get("pageTarget"):
        from .page_chats import check
        check(ctx, job)
        attempt["pageTarget"] = job["pageTarget"]
        return ctx.save(attempt)
    if job.get("noteTarget"):
        # Even after a denial, never reinterpret "that" as a different note.
        attempt["noteTarget"] = job["noteTarget"]
        return ctx.save(attempt)
    if job.get("plan"):
        attempt["plan"] = job["plan"]
        if attempt["permission"] == "Just do it":
            attempt["permission"] = "Ask me first"
        return ctx.save(attempt)
    return attempt


class Respond(Edit):
    choice: Literal["answer", "approve", "deny", "edit", "forget", "delete-room"]
    text: str = Field("", max_length=50000)
    name: str = Field("", max_length=180)


@action("job.respond", Respond)
def respond(ctx, p):
    job = ctx.get(p.id, "job", version=p.version)
    if job.get("wait") == "room":
        room = ctx.get(job["room"], "room", own=True)
        require(job["roomApprover"] == ctx.actor and room["location"] == "Local")
        valid(p.choice in ("deny", "approve") and not p.text and not p.name, "Choose Run once or No.")
        job.update(roomDecision=p.choice, roomDecidedAt=now())
        if p.choice == "deny":
            return finish(ctx, job, "denied", "The room owner declined this run.")
        job.update(status="queued", wait="", question="")
        step(job, "Room owner allowed this run once", "Room")
        return ctx.save(job)
    require(job["owner"] == ctx.actor)
    valid(job["status"] == "waiting", "This request is no longer waiting.")
    schedule_review.check_deadline(job)
    valid(job["wait"] != "browser", "Use the browser controls or Stop.")
    if p.choice == "deny":
        job.update(decision="denied", feedback=p.text)
        if job["wait"] == "draft":
            return finish(ctx, job, "denied", "Not sent.")
        return finish(ctx, job, "denied", "Declined. No changes were made.")
    if job["wait"] == "question":
        valid(p.choice == "answer" and p.text, "Answer the question before continuing.")
        job.update(answer=p.text, answerAt=now(), asked=job["question"], phase="plan")
        step(job, "Answer received")
    else:
        forget = (job.get("proposal") or {}).get("tool") == "forget"
        allowed = ("forget",) if forget else ("approve", "edit")
        if job.get("roomRequest"):
            from . import room_requests
            validate_job(ctx, job)
            room_requests.approve(ctx, job, p)
            allowed = ("approve", "delete-room")
        valid(job["wait"] in ("approval", "draft") and p.choice in allowed,
              "Use the approval controls to decide.")
        if job.get("pageTarget"):
            validate_job(ctx, job)
            if p.choice == "edit":
                from .page_chats import check
                page = check(ctx, job)
                valid(p.name == page["name"] and p.text != page["text"], "Only change the page contents.")
        if job.get("noteTarget"):
            from .note_requests import check
            validate_job(ctx, job)
            item = check(ctx, job)
            if forget:
                job["confirmedForget"] = True
            if p.choice == "edit":
                valid(p.name == job["proposal"]["name"] and p.text != item["text"],
                      "Only change the contents of this note.")
        if job.get("folderTarget"):
            from . import folder_output
            _, _, agent, _ = validate_job(ctx, job)
            folder_output.allowed(ctx, job, agent)
            folder_output.destination(ctx, job)
            if p.choice == "edit":
                valid(p.name == job["proposal"]["name"] and "\x00" not in p.text,
                      "Only change the contents. Start again to choose a different file.")
        if job["wait"] == "draft":
            valid(p.choice == "approve", "Use the full draft editor to make changes.")
            validate_job(ctx, job)
        if job.get("toolCall"):
            valid(p.choice == "approve", "Decline first and review a new tool request to change the arguments.")
            from .local_tools import check_call, ToolCall
            validate_job(ctx, job)
            check_call(ctx, ToolCall.model_validate(job["toolCall"]))
        if p.choice == "edit":
            valid(p.text and p.name, "Review the title and contents.")
            if job.get("pageTarget"):
                job["proposal"]["text"] = p.text
            else:
                job["proposal"].update(name=filename(p.name), text=p.text)
            if job["proposal"]["tool"] not in ("remember", "correct", "revise", "save"):
                job["question"] = f"Save {job['proposal']['name']}?"
            job["edited"] = True
            step(job, "Proposal edited. Awaiting a new decision.")
            return ctx.save(job)
        valid(not p.text and (not p.name or job.get("confirmedDeletion")), "Save edits before approving.")
        job.update(decision="approved", phase="apply")
        step(job, "Approved by the requester")
    job.update(wait="", status="queued")
    return ctx.save(job)


class Redirect(Edit):
    text: str = Field(min_length=1, max_length=32000)


@action("job.redirect", Redirect)
def redirect(ctx, p):
    """Replace a proposal with an explicit one-off instruction, never consent."""
    job = ctx.get(p.id, "job", own=True, version=p.version)
    valid(job["status"] == "waiting" and job["wait"] == "approval",
          "Choose a pending proposal.")
    valid(not job.get("toolCall"), "Decline this request before starting over.")
    schedule_review.check_deadline(job)
    validate_job(ctx, job)
    # Sending can fail, for instance when the room changed. The entire
    # transaction rolls back, leaving the original card available.
    follow = submit(ctx, Send(thread=job["thread"], prompt=p.text, delegate=job["agent"]))
    follow["revises"] = job["id"]
    if job.get("pageTarget"):
        follow["pageTarget"] = job["pageTarget"]
    if follow["permission"] == "Just do it":
        follow["permission"] = "Ask me first"
    ctx.save(follow)
    job.update(decision="redirected", feedback=p.text, replacedBy=follow["id"])
    step(job, "Requester asked for a different action")
    return finish(ctx, job, "cancelled", "Replaced by your new request. This proposal was not saved.")


def validate_job(ctx, job):
    """Recheck both visibility and configuration immediately before a side effect."""
    agent = available(ctx, job["agent"])
    valid(agent["version"] == job["configVersion"], "Agent settings changed. Please retry.")
    sender = available(ctx, job["delegatedBy"]) if job["delegatedBy"] else agent
    valid(sender["version"] == job["senderVersion"], "Sender settings changed. Please retry.")
    thread = ctx.get(job["thread"], "thread")
    room = ctx.get(job["room"], "room") if job["room"] else None
    valid(not thread["closed"], "Chat closed.")
    if room:
        if job.get("roomApprover"):
            valid(job.get("roomDecision") == "approve" and room["owner"] == job["roomApprover"],
                  "The room owner must approve this run.")
        valid(agent["id"] in room["agents"] and sender["id"] in room["agents"],
              "Room participants changed.")
    if job.get("invoiceRequest"):
        from .invoices import check as check_invoice
        check_invoice(ctx, job)
    if job.get("followupFor"):
        from .mail import check_followup
        check_followup(ctx, job)
    if job.get("todo"):
        from .todos import assigned
        assigned(ctx, job)
    skills.validate(ctx, job)
    valid(history.allowed(ctx, job.get("evidence", {}), agent, room),
          "An input from an earlier message changed or became unavailable. Start again with current inputs.")
    for citation in job["citations"]:
        from .brain import permitted
        item = ctx.get(citation["id"], "knowledge")
        valid(item["version"] == citation["version"] and permitted(ctx, item, agent["id"], room),
              "A source changed or was withdrawn. Review the latest source before retrying.")
    if job.get("pageTarget"):
        from .page_chats import check
        check(ctx, job)
    if job.get("workflow"):
        from .workflows import validate_team
        validate_team(ctx, job)
    return thread, room, agent, attachments(ctx, job, agent)
