"""Owner-only page chats and reviewed revisions.

The page and its discussion have independent audiences. Jobs pin a specific
version, even for read-only questions. Promotion to the workspace never shares
the conversation that led to an edit.
"""

from . import agents, history, page_edits
from .actions import Edit, action
from .jobs import finish, step
from .store import require, valid

LIMIT = 50000


def owned(ctx, key, version=None):
    page = ctx.get(key, "artifact", own=True, version=version)
    valid(page["type"] == "Pages" and not page["uploaded"] and not page["room"],
          "Choose an editable personal or workspace page you made.")
    return page


def assistant(ctx, page):
    # A manual agent limit always wins. For an unavailable creator, only
    # the owner opening their own page may start over with their own lead.
    preferred = page["agent"] or page["maker"]
    if preferred:
        obj = ctx._load(preferred)
        if ctx.visible(obj) and obj["kind"] == "agent" and not obj["archived"]:
            return obj
        valid(preferred == page["maker"], "This page is limited to an unavailable agent.")
    return agents.lead(ctx)


def origin(ctx, page, agent):
    if not page["job"] or page.get("sharingChanged") or page["scope"] != "private":
        return None
    job = ctx._load(page["job"])
    if (ctx.visible(job) and job["scope"] == "private" and job["agent"] == agent["id"]
            and job["owner"] == ctx.actor and job["status"] == "completed" and job["output"] == page["id"]):
        return job
    return None


@action("page.chat", Edit)
def start(ctx, p):
    page = owned(ctx, p.id, p.version)
    for thread in ctx.all("thread"):
        if thread.get("page") == p.id and thread["owner"] == ctx.actor:
            return thread
    agent = assistant(ctx, page)
    first = origin(ctx, page, agent)
    return ctx.create("thread", dict(page=p.id, target=agent["id"], type="page", room="",
                                     name=page["name"][:120], model="", closed=False,
                                     parent=first["thread"] if first else "", cutoff=page["created"],
                                     fork=[first["id"]] if first else []))


def bind(ctx, job, page, agent, scope):
    valid(scope == "private" and agent["id"] == job["agent"] and
          not any(job[key] for key in ("schedule", "room", "delegatedBy", "handoff", "skill", "attachments")),
          "Ask the page’s agent directly, without attachments, schedules or delegation.")
    valid("Artifacts" in agent["tools"] and "Attachments" in agent["tools"],
          "Enable Artifacts and Attachments for this agent to work with a page.")
    if page["agent"] and page["agent"] != agent["id"]:
        valid(page["maker"] == page["agent"] and agent["lead"] and agent["owner"] == ctx.actor,
              "This page is limited to another agent.")
    job["pageTarget"] = {k: page[k] for k in ("id", "version", "scope")}


def check(ctx, job):
    pin = job["pageTarget"]
    page = owned(ctx, pin["id"], pin["version"])
    require(page["scope"] == pin["scope"])
    return page


def attach(ctx, job, thread, agent, version=None):
    require(thread["owner"] == ctx.actor)
    bind(ctx, job, owned(ctx, thread["page"], version), agent, thread["scope"])


def last_page(ctx, job, agent):
    """A follow-up in ordinary chat must name the immediate unchanged result."""
    previous = history.previous(ctx, job)
    hint = "Open the page in Artifacts and use Page chat to choose what to change."
    valid(ctx.visible(previous) and previous["owner"] == ctx.actor and previous["agent"] == job["agent"]
          and previous["status"] == "completed" and previous["ended"] <= job["created"]
          and not previous["schedule"] and previous["output"]
          and (previous.get("proposal") or {}).get("tool") in ("page", "brief", "revise"), hint)
    page = owned(ctx, previous["output"], previous.get("outputVersion", 1))
    valid(page["scope"] == "private" and not page.get("sharingChanged"), hint)
    bind(ctx, job, page, agent, job["scope"])
    return page


def plan(ctx, job, thread, agent, tool, arg):
    from . import runner
    page = check(ctx, job) if "pageTarget" in job else last_page(ctx, job, agent)
    step(job, f"Read {page['name']} · version {page['version']}", "Pages")
    if tool == "help":
        return finish(ctx, job, "completed", page_edits.HELP)
    valid(page["text"].strip() or tool in ("append", "revise"), "Write something on this page first.")
    if tool in ("summary", "actions", "chat"):
        if tool == "chat" and job["model"] != "Local tools":
            return runner.model_request(ctx, job, thread, agent, None, page["text"], "")
        reply = runner.extract(page["text"], arg, 8, tool == "actions")
        step(job, "Extracted passages from this page", "Pages")
        return finish(ctx, job, "completed", reply or "No explicit next steps found.")
    valid(tool in page_edits.TOOLS, "Use /help to see the available page actions.")
    valid(job["permission"] != "Read only", "Read only prevents editing this page.")
    valid(len(page["text"]) <= LIMIT, "Use the page editor for documents over 50,000 characters.")
    if tool == "rewrite":
        valid(arg and job["model"] != "Local tools", "Choose a connected local model and give rewrite instructions.")
        valid(len(page["text"]) <= 25000, "Use /replace or the editor for longer documents.")
        job["modelRevision"] = True
        return runner.model_request(ctx, job, thread, agent, None, page["text"],
                                    "Return the entire revised document. Preserve unmentioned content. "
                                    "Return only the proposed page in plain text or Markdown. "
                                    "The user must review it before it is saved.")
    revised = page_edits.revise(page["text"], tool, arg)
    step(job, "Prepared the change with /" + tool, "Pages")
    return propose(ctx, job, revised)


def propose(ctx, job, text):
    from .runner import waiting
    page = check(ctx, job)
    valid(text and text.strip() and text != page["text"], "There is no change to save.")
    valid(len(text) <= LIMIT, "The replacement exceeds 50,000 characters.")
    job.pop("claim", None)
    job["proposal"] = dict(tool="revise", name=page["name"], text=text)
    return waiting(ctx, job, "approval", "Update this page for everyone?" if page["scope"] == "workspace"
                   else "Update this page?")


def apply(ctx, job):
    valid(job["decision"] == "approved", "Page edits require approval.")
    page = check(ctx, job)
    text = job["proposal"]["text"]
    valid(text.strip() and text != page["text"] and len(text) <= LIMIT, "Review the page again before saving.")
    page.update(text=text, size=len(text.encode()), lastEdit=dict(agent=job["agent"], job=job["id"],
                                                                 revision=page["version"]))
    ctx.save(page, history=True)
    job.update(output=page["id"], outputVersion=page["version"])
    step(job, f"Saved version {page['version']} and preserved the previous page", "Pages")
    return finish(ctx, job, "completed", f"Updated {page['name']} in place.")
