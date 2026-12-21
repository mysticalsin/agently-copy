"""Private, unsent email drafts. No provider connection, service calls or delivery."""

import re
from email.message import EmailMessage
from email.policy import SMTP

from typing import Annotated

from pydantic import Field, StringConstraints

from . import jobs
from .actions import Edit, Input, action
from .library import Page, author
from .store import require, valid


class Message(Input):
    to: list[str] = Field(min_length=1, max_length=25)
    cc: list[str] = Field(default_factory=list, max_length=25)
    subject: str = Field(min_length=1, max_length=180)
    text: Annotated[str, StringConstraints(min_length=1, max_length=50000, strip_whitespace=False)]


class Prepare(Message):
    thread: str


class Change(Message, Edit):
    pass


# Restrict local drafts to simple mailbox addresses without names, lists or headers.
MAILBOX = re.compile(r"[A-Za-z0-9_+%'-]+(?:\.[A-Za-z0-9_+%'-]+)*@"
                     r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
                     r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+")


def proposal(p):
    recipients = p.to + p.cc
    valid(all(len(a) <= 254 and len(a.split("@")[0]) <= 64 and MAILBOX.fullmatch(a)
              for a in recipients), "Enter simple email addresses without display names.")
    valid(len({a.casefold() for a in recipients}) == len(recipients),
          "List each recipient only once across To and Cc.")
    valid(not re.search(r"[\x00-\x1f\x7f\u2028\u2029]", p.subject), "Use a single line for the subject.")
    valid(p.text.strip() and "\x00" not in p.text, "Write the message body.")
    return dict(tool="email", name=p.subject, text=p.text, to=p.to, cc=p.cc)


def begin(ctx, p, *, retry=""):
    spec = proposal(p)
    thread = ctx.get(p.thread, "thread", own=True)
    valid(thread["scope"] == "private" and thread["type"] != "page" and not thread["room"], "Use a personal chat for email drafts.")
    agent = ctx.get(thread["target"], "agent", own=True)
    valid("Drafts" in agent["tools"], "Drafts are off for this agent.")
    valid(agent["permission"] != "Read only", "Read only prevents draft creation.")
    job = jobs.submit(ctx, jobs.Send(thread=p.thread, prompt=f"Prepare email draft · {p.subject}"), retry=retry)
    job.update(status="waiting", wait="draft", model="Local tools", proposal=spec, question=p.subject)
    jobs.step(job, "Checked recipients and prepared a local draft. Waiting for review.", "Drafts")
    return ctx.save(job)


@action("mail.prepare", Prepare)
def prepare(ctx, p):
    return begin(ctx, p)


def retry(ctx, job):
    c = job["proposal"]
    item = check_followup(ctx, job) if job.get("followupFor") else None
    next_job = begin(ctx, Prepare(thread=job["thread"], to=c["to"], cc=c["cc"],
                                  subject=c["name"], text=c["text"]), retry=job["id"])
    if job.get("invoiceRequest"):
        from .invoices import carry
        return carry(ctx, job, next_job)
    return link(ctx, next_job, item) if item else next_job


def pending(ctx, p):
    job = ctx.get(p.id, "job", own=True, version=p.version)
    valid(job["status"] == "waiting" and job["wait"] == "draft", "This draft has already been closed.")
    jobs.validate_job(ctx, job)
    return job


@action("mail.edit", Change)
def edit(ctx, p):
    job = pending(ctx, p)
    job.update(proposal=proposal(p), question=p.subject, edited=True)
    jobs.step(job, "You updated the draft", "Drafts")
    return ctx.save(job)


@action("mail.replace", Change)
def replace(ctx, p):
    old = pending(ctx, p)
    args = p.model_dump(exclude={"id", "version"})
    new = begin(ctx, Prepare(thread=old["thread"], **args))
    new["revises"] = old["id"]
    if old.get("invoiceRequest"):
        from .invoices import carry
        carry(ctx, old, new)
    elif old.get("followupFor"):
        link(ctx, new, check_followup(ctx, old))
    else:
        ctx.save(new)
    old.update(decision="replaced", replacedBy=new["id"])
    jobs.finish(ctx, old, "cancelled", "Replaced by a newer draft. Not sent.")
    return new


@action("mail.defer", Edit)
def defer(ctx, p):
    job = ctx.get(p.id, "job", own=True, version=p.version)
    valid(job["status"] == "waiting" and job["wait"] == "draft"
          and job["proposal"]["tool"] == "email", "This email is no longer waiting.")
    job["decision"] = "deferred"
    jobs.step(job, "You set this draft aside", "Drafts")
    return jobs.finish(ctx, job, "cancelled", "Not sent. Set aside for later.")


@action("mail.restore", Edit)
def restore(ctx, p):
    job = ctx.get(p.id, "job", own=True, version=p.version)
    valid(job["status"] == "cancelled" and job["decision"] == "deferred"
          and job["proposal"]["tool"] == "email", "Only a draft set aside can be restored.")
    # Explicitly bring this draft back for a new review. Never reuse an
    # earlier approval or let a change to the agent bypass its current policy.
    thread = ctx.get(job["thread"], "thread", own=True)
    agent = ctx.get(thread["target"], "agent", own=True)
    valid(agent["id"] == job["agent"] and agent["permission"] != "Read only"
          and "Drafts" in agent["tools"], "Allow local drafts on this agent first.")
    job.update(configVersion=agent["version"], senderVersion=agent["version"],
               permission=agent["permission"])
    jobs.validate_job(ctx, job)
    job.update(status="waiting", wait="draft", ended=0, decision="", result="", phase="plan")
    jobs.step(job, "Restored for another review. Not sent.", "Drafts")
    return ctx.save(job)


def keep(ctx, job):
    require(job["owner"] == ctx.actor and job["scope"] == "private" and job["decision"] == "approved")
    c = job["proposal"]
    # Two email drafts may have the same subject. Keep both without replacing
    # a file. Preserve the real subject separately from the local filename.
    base = re.sub(r"[/\\]", "-", c["name"])[:166].strip(". ") or "Email draft"
    existing = {i["name"].casefold() for i in ctx.all("artifact")}
    label, seq = base, 2
    while label.casefold() in existing:
        label = f"{base} ({seq})"
        seq += 1
    item = author(ctx, Page(name=label, text=c["text"], agent=job["agent"], type="Drafts"), job)
    item["mail"] = dict(to=c["to"], cc=c["cc"], subject=c["name"])
    item["mime"] = "message/rfc822"
    item["size"] = len(encode(item))
    ctx.save(item)
    job["output"] = item["id"]
    jobs.step(job, "Saved a private email draft. No provider was contacted.", "Drafts")
    return jobs.finish(ctx, job, "completed", "Saved locally in Drafts. Not sent.")


def encode(item):
    msg = EmailMessage(policy=SMTP)
    msg["X-Unsent"] = "1"
    msg["To"] = ", ".join(item["mail"]["to"])
    if item["mail"]["cc"]:
        msg["Cc"] = ", ".join(item["mail"]["cc"])
    msg["Subject"] = item["mail"]["subject"]
    msg.set_content(item["text"], subtype="plain", charset="utf-8")
    return msg.as_bytes()


class FollowUp(Message, Edit):
    pass


@action("todo.followup", FollowUp)
def follow_up(ctx, p):
    """An editable review in the owner's chat, without any delivery capability."""
    from .todos import live
    item = live(ctx, p)
    valid(item["type"] == "theirs" and item["state"] == "open", "Choose an overdue promise to you.")
    prior = ctx._load(item.get("followup", ""))
    valid(not prior or prior["status"] not in jobs.ACTIVE, "Review the existing draft first.")
    job = begin(ctx, Prepare(thread=item["thread"], to=p.to, cc=p.cc, subject=p.subject, text=p.text))
    return link(ctx, job, item)


def link(ctx, job, item):
    item["followup"] = job["id"]
    ctx.save(item)
    job.update(followupFor=item["id"], followupVersion=item["version"])
    return ctx.save(job)


def check_followup(ctx, job):
    from .todos import current
    item = ctx.get(job["followupFor"], "todo", own=True)
    valid(item["version"] == job["followupVersion"] and item["state"] == "open"
          and item["followup"] == job["id"] and current(ctx, item),
          "This promise changed. Dismiss the old draft and start again from the current card.")
    return item
