"""Read-only planning conversations. Chat text can never approve a change."""

import re

from . import history
from .actions import Target, action
from .extract import filename
from .jobs import Send, finish, step, submit, validate_job
from .store import valid


# Small, literal grammar for local file planning. In particular, quoted
# content is never treated as an instruction, path, or approval.
_TEXT_REQUEST = re.compile(
    r"(?:please\s+)?(?:create|prepare|plan|write)\s+(?:a\s+)?(?:new\s+)?"
    r"(?:(?:text\s+)?file\s+(?:called|named)\s+[\"“]?"
    r"(?P<name>[\w][\w .()-]{0,170}\.txt)[\"”]?|(?P<draft>(?:local\s+)?draft))"
    r"(?:\s+in\s+(?:my\s+)?(?:private\s+)?artifacts)?"
    r"\s+(?:containing|with(?:\s+the\s+text)?)\s+(?:only\s+)?"
    r"(?:\"(?P<straight>[^\"\r\n]+)\"|“(?P<curly>[^”\r\n]+)”)[:.!?]?"
    r"(?:\s+(?:please\s+)?ask (?:me|for (?:my )?(?:approval|review)) "
    r"before (?:saving|creating|writing)(?: it)?[.!]?)?"
    r"(?:\s+do not (?:change|overwrite|modify) any (?:other )?files?[.!]?)?",
    re.I,
)


def literal_request(text):
    """Return a plan, never a write, for an explicit quoted request."""
    match = _TEXT_REQUEST.fullmatch(text)
    if not match:
        return None
    content = match["straight"] or match["curly"]
    if not content.strip():
        return None
    if match["draft"]:
        return "draft", "Untitled draft | " + content
    return "check-file", match["name"] + " | " + content


def room(ctx, job, agent, name):
    valid(not job["room"] and not job["schedule"] and agent["lead"], "Plan a room in a private conversation with Linus.")
    valid(len(name) <= 100, "Use up to 100 characters in a room name.")
    job["roomPlan"] = name
    step(job, "Prepared a participant checklist", "Rooms")
    return finish(ctx, job, "completed", (
        "I can help set up a room. Let’s decide a few details together.\n\n"
        "1. Which agents should join? You can include Linus or choose specialists.\n"
        "2. Who should lead the conversation?\n"
        "3. Will you use this computer? Cloud execution is disconnected here.\n"
        "4. Which goals and rules should the room follow?\n\n"
        "Choose the members and review the room before you create it."
    ))


def may_review(job, agent):
    return "Artifacts" in agent["tools"] and job["permission"] != "Read only"


def file(ctx, job, agent, arg):
    title, sep, text = arg.partition("|")
    valid(sep and text.strip() and title.strip() and len(arg) <= 31990, "Use /check-file name.txt | contents")
    title = filename(title.strip())
    valid(title.casefold().endswith(".txt"), "Choose a .txt name without folders.")
    valid(not job["room"] and not job["schedule"], "Prepare files in your own chat.")
    job["filePlan"] = dict(name=title, text=text.strip())
    step(job, "Prepared text in chat. No files were changed.", "Plan")
    if not may_review(job, agent):
        return finish(ctx, job, "completed", (
            f"Proposed text for **{title}**\n“{text.strip()}”\n"
            "This agent cannot create files with its current permissions. Nothing was saved."
        ))
    return finish(ctx, job, "completed", (
        f"Would you like to create **{title}** in your private Artifacts with this text?\n"
        f"“{text.strip()}”\n"
        "I can save a new item after your review. An existing file with that name will stay intact."
    ))


def followup(ctx, job, arg):
    """An ordinary response to the immediately preceding plan stays ordinary."""
    if job["room"] or job["schedule"] or job["attachments"] or job["handoff"] or job["skill"]:
        return False
    if not re.match(r"^(yes|no|ok|okay|confirm|go ahead)\b", arg, re.I):
        return False
    previous = history.previous(ctx, job)
    if not previous or "filePlan" not in previous or previous["agent"] != job["agent"]:
        return False
    job["replyTo"] = previous["id"]
    step(job, "Chat replies carry no write permission", "Plan")
    if re.match(r"^no\b", arg, re.I):
        return finish(ctx, job, "completed", "Nothing was saved.")
    agent = ctx.get(job["agent"], "agent")
    if (not may_review(previous, agent) or agent["version"] != previous["configVersion"]
            or previous["senderVersion"] != job["senderVersion"] or previous["delegatedBy"] != job["delegatedBy"]):
        return finish(ctx, job, "completed", "Nothing was saved. Check the agent’s permissions "
                      "and ask again for a new file plan.")
    return finish(ctx, job, "completed",
                  "Nothing was saved. Use Review file on the earlier message to inspect the "
                  "name and text. Saving will stop if that name is already in use.")


@action("job.review-file", Target)
def review(ctx, p):
    plan = ctx.get(p.id, "job", own=True)
    valid("filePlan" in plan and plan["status"] == "completed", "Choose a file plan.")
    _, _, agent, _ = validate_job(ctx, plan)
    valid(may_review(plan, agent), "This agent cannot save files.")
    for item in ctx.all("job"):
        if item.get("plan") == p.id:
            return item
    idea = plan["filePlan"]
    job = submit(ctx, Send(thread=plan["thread"], prompt=f"/file {idea['name']} | {idea['text']}",
                           delegate=plan["agent"]))
    job.update(plan=p.id, permission="Ask me first")
    step(job, "Requested a separate review of the planned file", "Plan")
    return ctx.save(job)
