"""Unanswered scheduled approvals expire or give way to the same fresh request.

Question answers, edited proposals and running work never get displaced. The
replacement is linked only once the newer run also reaches review. A failed or
different proposal leaves the older decision intact.
"""

from .store import Context, now, valid

WEEK = 7 * 24 * 60 * 60 * 1000


def check_deadline(job):
    valid(not job.get("askUntil") or now() < job["askUntil"],
          "This request expired. Open a recent run instead.")


def eligible(previous, item):
    return bool(previous and previous.get("wait") == "approval"
                and previous["status"] == "waiting" and previous["schedule"] == item["id"]
                and previous["owner"] == item["owner"] and not previous.get("edited")
                and previous.get("trigger", "Scheduled") == "Scheduled"
                and not previous["answer"] and not previous["retryOf"]
                and previous["prompt"] == item["prompt"] and previous["agent"] == item["agent"])


def requested(ctx, job):
    from .jobs import finish
    job["askUntil"] = now() + WEEK
    # Close only identical, untouched requests for this schedule. Another
    # operator can edit or approve while a fresh occurrence is being prepared.
    if not job.get("previousAsk"):
        return
    older = ctx.get(job["previousAsk"], "job", own=True)
    if (older["status"] != "waiting" or older["wait"] != "approval" or older.get("edited")
            or any(older.get(k) != job.get(k) for k in (
                "schedule", "room", "agent", "thread", "prompt", "proposal",
                "configVersion", "senderVersion", "citations", "skillRevision", "answer"))):
        return
    older.update(decision="superseded", replacedBy=job["id"])
    job["supersedes"] = older["id"]
    finish(ctx, older, "cancelled", "A more recent run asks for the same thing. Review that run instead.")


def expire(db, config, when):
    from .jobs import finish
    rows = db.execute(
        "SELECT e.id,e.workspace,e.owner FROM entries e JOIN members m "
        "ON m.workspace=e.workspace AND m.address=e.owner "
        "WHERE kind='job' AND json_extract(data,'$.status')='waiting' "
        "AND json_extract(data,'$.askUntil')<=? LIMIT 100", (when,)).fetchall()
    for row in rows:
        ctx = Context(db, row["workspace"], row["owner"], config)
        job = ctx._load(row["id"])
        if ctx.visible(job):
            job["decision"] = "expired"
            finish(ctx, job, "cancelled", "The scheduled request expired after 7 days. Nothing was saved.")
