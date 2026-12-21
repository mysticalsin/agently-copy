"""Corrections addressed to Linus. Match one reviewed personal note or stop.

Store only a reference to the current note in a pending job. The comparison UI
reads the original through the normal workspace view. A later, unrelated chat,
a retry or a natural-language "yes" cannot retarget or approve a correction.
"""

import re

from . import brain
from .actions import Edit
from .jobs import finish, step
from .store import unpack, valid

TOOLS = ("correct", "forget")
HINT = ("Choose one approved personal note with its exact title. "
        "Open Brain to edit shared, disabled, pending or ambiguous entries.")


def literal(text):
    hit = re.fullmatch(r"(?:please )?forget\s+([^\n]+)", text, re.I)
    if hit:
        return "forget", hit[1].strip()
    hit = re.fullmatch(r"that['’]s wrong[,.!]?\s+it['’]s\s+(.+)", text, re.I | re.S)
    if hit:
        return "correct", "| " + hit[1].strip()
    return None


def previous(ctx, job):
    """Only the immediately preceding reply from Linus with one direct citation."""
    prior = unpack(ctx.one(
        "SELECT * FROM entries WHERE workspace=? AND kind='job' AND json_extract(data,'$.thread')=? "
        "AND rowid<(SELECT rowid FROM entries WHERE id=? AND workspace=?) ORDER BY rowid DESC LIMIT 1",
        ctx.wid, job["thread"], job["id"], ctx.wid))
    valid(ctx.visible(prior) and prior["status"] == "completed" and prior["owner"] == ctx.actor
          and prior["agent"] == job["agent"] and prior["ended"] <= job["created"]
          and not prior["delegatedBy"] and not prior["handoff"] and not prior["attachments"]
          and not prior["schedule"] and not prior["proposal"] and len(prior["citations"]) == 1, HINT)
    link = prior["citations"][0]
    return ctx.get(link["id"], "knowledge", version=link["version"])


def personal(ctx, job, item):
    if item["owner"] != ctx.actor or item["scope"] != "private" or item["room"] or item["area"] == "People":
        return False
    if not brain.permitted(ctx, item, job["agent"], None):
        return False
    source = ctx.get(item["source"], "source")
    return (source["owner"] == ctx.actor and source["scope"] == "private"
            and source["agent"] == item["agent"] and source["type"] == "Memory")


def resolve(ctx, job, title):
    if not title:
        item = previous(ctx, job)
        valid(personal(ctx, job, item), HINT)
    else:
        matches = [k for k in ctx.all("knowledge") if k["title"].casefold() == title.casefold()
                   and personal(ctx, job, k)]
        valid(len(matches) == 1, HINT)
        item = matches[0]
    source = ctx.get(item["source"], "source")
    return dict(id=item["id"], version=item["version"], source=source["id"], sourceVersion=source["version"])


def check(ctx, job):
    target = job["noteTarget"]
    item = ctx.get(target["id"], "knowledge", own=True, version=target["version"])
    valid(personal(ctx, job, item) and item["source"] == target["source"], HINT)
    ctx.get(target["source"], "source", own=True, version=target["sourceVersion"])
    return item


def plan(ctx, job, agent, tool, arg):
    from .runner import waiting
    valid(agent["lead"] and agent["owner"] == ctx.actor and job["scope"] == "private" and
          not any(job[key] for key in ("schedule", "room", "delegatedBy", "handoff", "skill", "attachments")),
          "Ask Linus directly in your personal chat, without attachments or other tools.")
    valid("Memory" in agent["tools"] and "Brain" in agent["tools"], "Enable Memory and Brain for Linus.")
    valid(job["permission"] != "Read only", "Read only prevents changing a note.")
    title, _, text = arg.partition("|") if tool == "correct" else (arg, "", "")
    valid(title.strip() or tool == "correct" and text.strip(), HINT)
    if "noteTarget" not in job:
        job["noteTarget"] = resolve(ctx, job, title.strip())
    item = check(ctx, job)
    step(job, "Checked access to one personal note", "Brain")
    if tool == "correct":
        text = text.strip() or job["answer"]
        if not text:
            return waiting(ctx, job, "question", "What should the whole note say?")
        valid(text != item["text"], "The note already has this text.")
        title = "Replace this personal note?"
    else:
        title = "Forget this personal note?"
        text = "This deletes the note, its source and its version history. Earlier messages stay in chat."
    job["proposal"] = dict(tool=tool, name="Personal note", text=text)
    return waiting(ctx, job, "approval", title)


def apply(ctx, job):
    valid(job["decision"] == "approved", "Decide on this change first.")
    item = check(ctx, job)
    change = job["proposal"]
    if change["tool"] == "forget":
        valid(job.get("confirmedForget"), "Confirm deletion separately.")
        brain.delete(ctx, Edit(id=item["id"], version=item["version"]))
        step(job, "Deleted the personal note and its history", "Brain")
        return finish(ctx, job, "completed", "The note is gone from the Brain. Earlier chat messages remain.")
    text = change["text"]
    valid(text.strip() and text != item["text"], "Enter the complete new note.")
    title = "" if item["title"] == item["text"].splitlines()[0][:90] else item["title"]
    changed = brain.edit(ctx, brain.Update(id=item["id"], version=item["version"], area=item["area"],
                                           title=title, text=text, slot=item["slot"], description=item["description"]))
    job["output"] = changed["id"]
    step(job, "Saved a new note revision", "Brain")
    result = "I updated the note."
    if changed["state"] == "pending":
        result += " Review the correction in the Brain before agents can use it."
    return finish(ctx, job, "completed", result)
