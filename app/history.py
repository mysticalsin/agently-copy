"""Resolve a bounded conversation window and carry its input restrictions forward.

Refer to immutable completed jobs. Never put a second copy of their text into
branch metadata. History is optional, while a requested handoff must be usable.
"""

from fastapi import HTTPException

from . import brain
from .store import unpack, valid

MAX_TURNS = 7
MAX_REFERENCES = 200


def previous(ctx, job):
    """Return the immediate previous turn, even if it failed or is still running."""
    prior = unpack(ctx.one(
        "SELECT * FROM entries WHERE workspace=? AND kind='job' AND json_extract(data,'$.thread')=? "
        "AND rowid<(SELECT rowid FROM entries WHERE id=? AND workspace=?) ORDER BY rowid DESC LIMIT 1",
        ctx.wid, job["thread"], job["id"], ctx.wid))
    return prior if ctx.visible(prior) else None


def recent(ctx, thread_id, before="", cutoff=None):
    # rowid gives an ordering even if two actions share a millisecond. New
    # branches pin exact completed IDs. The time cutoff is for earlier databases.
    sql = ("SELECT * FROM entries WHERE workspace=? AND kind='job' "
           "AND json_extract(data,'$.thread')=? AND json_extract(data,'$.status')='completed' "
           "AND json_extract(data,'$.parentJob') IS NULL")
    params = [ctx.wid, thread_id]
    if before:
        sql += " AND rowid < (SELECT rowid FROM entries WHERE workspace=? AND id=?)"
        params.extend((ctx.wid, before))
    if cutoff is not None:
        sql += " AND json_extract(data,'$.ended')<=?"
        params.append(cutoff)
    sql += " ORDER BY rowid DESC LIMIT ?"
    params.append(MAX_TURNS)
    return [obj for obj in map(unpack, reversed(ctx.many(sql, *params))) if ctx.visible(obj)]


def references(job):
    """Flatten versioned dependencies of prior turns, without exposing excerpts."""
    refs = dict(job.get("evidence", {}))
    refs.update(job.get("fileVersions", {}))
    refs.update({c["id"]: c["version"] for c in job["citations"]})
    if job.get("pageTarget"):
        target = job["pageTarget"]
        refs[target["id"]] = target["version"]
    return refs


def allowed(ctx, refs, agent, room):
    for key, version in refs.items():
        obj = ctx._load(key)
        if not ctx.visible(obj) or obj["version"] != version:
            return False
        if obj["kind"] == "knowledge":
            if "Brain" not in agent["tools"] or not brain.permitted(ctx, obj, agent["id"], room):
                return False
        elif obj["kind"] == "artifact":
            if "Attachments" not in agent["tools"] or (obj["agent"] and obj["agent"] != agent["id"]):
                return False
            if obj["room"] and (not room or room["id"] != obj["room"]):
                return False
            if room and obj["scope"] == "private":
                return False
        else:
            return False
    return True


def inherit(ctx, job, prior, agent, room):
    # Suggestions may contain unreviewed or superseded text even if the
    # ultimate memory was accepted. Retrieve the approved entry via Brain.
    if (prior.get("proposal") or {}).get("tool") in ("remember", "MCP", "email", "correct", "forget", "revise", "save") or prior.get("parentJob"):
        return False
    if prior.get("todo") or prior.get("inboxReport") or prior.get("roomRequest") or prior.get("roomLink"):
        return False
    refs = references(prior)
    combined = {**job.get("evidence", {}), **refs}
    if len(combined) > MAX_REFERENCES or not allowed(ctx, refs, agent, room):
        return False
    if refs:
        job["evidence"] = combined
    return True


def handoff(ctx, job, prior, agent, room):
    valid(prior["thread"] == job["thread"] and prior["status"] == "completed"
          and not prior.get("pageTarget") and inherit(ctx, job, prior, agent, room),
          "The result or its sources are unavailable to this agent. Review their access.")


def turns(ctx, thread, job, agent, room):
    if job.get("parentJob") or job.get("folderEvent") or job["delegatedBy"] or job["handoff"]:
        # A delegate receives just this request and any explicitly chosen result.
        return []
    candidates = []
    if thread.get("parent"):
        if "fork" in thread:
            for key in thread["fork"]:
                item = ctx._load(key)
                if ctx.visible(item) and item["thread"] == thread["parent"] and item["status"] == "completed":
                    candidates.append(item)
        else:
            candidates = recent(ctx, thread["parent"], cutoff=thread["cutoff"])
            if thread.get("job"):
                candidates = [item for item in candidates if item["id"] == thread["job"]]
    candidates.extend(recent(ctx, thread["id"], before=job["id"]))
    messages = []
    job["historyIds"] = []
    for item in candidates[-MAX_TURNS:]:
        if item["agent"] != agent["id"] and item["delegatedBy"] != agent["id"]:
            continue
        try:
            if not inherit(ctx, job, item, agent, room):
                continue
        except HTTPException as exc:
            if exc.status_code not in (403, 404):
                raise
            continue
        job["historyIds"].append(item["id"])
        messages.append({"role": "user", "content": item["prompt"][:3000]})
        if item["answer"]:
            messages.append({"role": "assistant", "content": item.get("asked", item["question"])[:500]})
            messages.append({"role": "user", "content": item["answer"][:3000]})
        messages.append({"role": "assistant", "content": item["result"][:3000]})
    return messages
