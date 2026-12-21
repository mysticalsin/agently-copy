"""Admission to the local run queue. A transaction reserves slots in submission order."""

from collections import Counter

from . import jobs
from .store import Context, now, uid

LIMIT = 3


def entries(db, status):
    # Avoid loading message bodies and attachments just to compute readiness.
    # A shared room explicitly set to Local counts against its host, including
    # the cards dispatched by a coordinating job. Authority stays with the
    # requester and the room's normal decision checks.
    return db.execute(
        "SELECT j.id, j.owner, j.workspace, json_extract(j.data,'$.thread') AS thread, "
        "json_extract(j.data,'$.room') AS room, json_extract(j.data,'$.phase') AS phase, "
        "json_extract(j.data,'$.parentJob') AS parent, "
        "CASE WHEN json_extract(r.data,'$.location')='Local' AND json_extract(r.data,'$.shared') "
        "THEN r.owner ELSE j.owner END AS host, "
        "COALESCE(json_extract(w.options,'$.parallel'),3) AS ceiling "
        "FROM entries j JOIN members m ON m.workspace=j.workspace AND m.address=j.owner "
        "JOIN workspaces w ON w.id=j.workspace "
        "LEFT JOIN entries r ON r.id=json_extract(j.data,'$.room') AND r.workspace=j.workspace AND r.kind='room' "
        "WHERE j.kind='job' AND json_extract(j.data,'$.status')=? ORDER BY j.created,j.rowid", (status,)
    ).fetchall()


class Slots:
    def __init__(self, db):
        self.conversations = {}
        self.coordinators = set()
        self.people = Counter()
        self.local = Counter()
        for row in entries(db, "running"):
            self.reserve(row)

    def reserve(self, row):
        # A parent keeps its room while waiting for its cards. The child work
        # and review turns consume the slots, not the idle coordinator.
        self.conversations[row["room"] or row["thread"]] = row["parent"] or row["id"]
        if row["phase"] == "coordinate":
            self.coordinators.add(row["id"])
        else:
            self.people[row["host"]] += 1
            self.local[row["host"], row["workspace"]] += 1

    def reason(self, row):
        if row["parent"] and row["parent"] not in self.coordinators:
            return "stopped"
        working = self.conversations.get(row["room"] or row["thread"])
        if working and working != row["parent"]:
            return "room" if row["room"] else "chat"
        if self.people[row["host"]] >= LIMIT:
            return "capacity"
        # Respect a lower resource ceiling saved by older local builds.
        if self.local[row["host"], row["workspace"]] >= row["ceiling"]:
            return "capacity"
        return ""


def start(db, config, candidates):
    """Advance queued jobs once, after processing all current completions."""
    slots, armed = Slots(db), {}
    for row in entries(db, "queued"):
        if row["id"] not in candidates:
            continue
        reason = slots.reason(row)
        if reason and reason != "stopped":
            continue
        ctx = Context(db, row["workspace"], row["owner"], config)
        job = ctx._load(row["id"])
        if not ctx.visible(job):
            continue
        if reason == "stopped":
            jobs.finish(ctx, job, "failed", "The room stopped working on this card.")
            continue
        slots.reserve(row)
        job.update(status="running", started=job["started"] or now())
        jobs.step(job, "Resuming public reading" if job["phase"] == "browser" else
                  "Preparing local read" if job.get("toolCall") else
                  "Thinking" if job["phase"] == "plan" else "Checking before saving")
        if job.get("folderTarget") and job["phase"] == "apply":
            # Only this live worker can finish the one approved local publish.
            # On restart the target may already exist without a saved receipt.
            armed[job["id"]] = job["writeAttempt"] = uid()
        ctx.save(job)
    return armed


def describe(ctx, items):
    """Expose only a cause for the caller's delay, never another chat's metadata."""
    pending = {j["id"]: j for j in items if j["kind"] == "job" and j["status"] == "queued"
               and j["owner"] == ctx.actor and not j.get("parentJob")}
    if not pending:
        return
    slots = Slots(ctx.db)
    for row in entries(ctx.db, "queued"):
        if row["id"] not in pending:
            continue
        reason = slots.reason(row)
        if reason == "capacity" and row["host"] != ctx.actor:
            reason = "room"
        if reason:
            pending[row["id"]]["queuedFor"] = reason
