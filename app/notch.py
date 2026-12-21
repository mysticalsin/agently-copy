"""Local activity cards. A dismissal is separate from a decision on the run."""

from . import attention, settings
from .actions import Edit, action
from .store import now, require, valid

REMINDER_DELAY = 120_000


def visible(ctx, entries):
    states = {"dismissed": [], "reminded": []}
    jobs = {item["id"]: item["version"] for item in entries
            if item["kind"] == "job" and item["status"] == "waiting"}
    if jobs:
        rows = ctx.many("SELECT job,version,state FROM notch_cards WHERE workspace=? AND actor=?",
                        ctx.wid, ctx.actor)
        for row in rows:
            if jobs.get(row["job"]) == row["version"]:
                states[row["state"]].append(row["job"])
    return states


def pending(ctx, p, kinds):
    job = ctx.get(p.id, "job", version=p.version)
    require(any(attention.decisions(ctx, [job])))
    valid(job["wait"] in kinds, "That card has changed. Open Needs you to check.")
    return job


def mark(ctx, p, state):
    changed = ctx.db.execute(
        "INSERT OR IGNORE INTO notch_cards(workspace,actor,job,version,state) VALUES(?,?,?,?,?)",
        (ctx.wid, ctx.actor, p.id, p.version, state)).rowcount
    if changed:
        ctx.touch()
    return bool(changed)


@action("notch.dismiss", Edit)
def dismiss(ctx, p):
    pending(ctx, p, {"approval", "room", "draft"})
    mark(ctx, p, "dismissed")


@action("notch.restore", Edit)
def restore(ctx, p):
    pending(ctx, p, {"approval", "room", "draft"})
    if ctx.db.execute("DELETE FROM notch_cards WHERE workspace=? AND actor=? AND job=? "
                      "AND version=? AND state='dismissed'", (ctx.wid, ctx.actor, p.id, p.version)).rowcount:
        ctx.touch()


@action("notch.remind", Edit)
def remind(ctx, p):
    """Only one tab can claim a banner. The browser still checks permission before delivery."""
    job = pending(ctx, p, {"question"})
    prefs = settings.personal(ctx)
    level = ctx.prefs.get("notifyAgents", {}).get(job["agent"], prefs["notify"])
    stamp = now()
    allowed = (prefs["notch"] and prefs["banners"] and not prefs["discreet"]
               and level != "Nothing" and prefs["pause"] <= stamp)
    due = job["updated"] + REMINDER_DELAY
    return dict(claimed=bool(allowed and stamp >= due and mark(ctx, p, "reminded")),
                remaining=max(0, due - stamp))
