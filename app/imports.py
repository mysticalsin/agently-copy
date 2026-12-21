"""Resumable, review-gated imports of text supplied by the user."""

import json
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from .actions import Target, action
from .brain import Batch, bulk
from .catalog import AREAS
from .extract import TEXT_LIMIT
from .library import Audience, check_audience
from .store import Context, valid

CHUNK = 100


class Paste(Audience):
    area: str = "Learnings"
    memories: list[str] = Field(min_length=1, max_length=50000)


@action("import.begin", Paste)
def enqueue(ctx, p):
    check_audience(ctx, p)
    valid(p.area in AREAS, "Choose a knowledge area.")
    valid(any(p.memories) and all(len(text) <= TEXT_LIMIT for text in p.memories),
          "Use at least one memory and no more than 250,000 characters per memory.")
    item = ctx.create("import", dict(destination=p.model_dump(exclude={"memories"}),
                                      total=len(p.memories), processed=0, added=0,
                                      skipped=0, status="queued", error=""))
    ctx.db.executemany("INSERT INTO import_chunks VALUES(?,?,?)", (
        (item["id"], i, json.dumps(p.memories[i:i+CHUNK])) for i in range(0, len(p.memories), CHUNK)))
    return item


class Control(Target):
    operation: Literal["pause", "resume", "cancel", "dismiss"]


@action("import.control", Control)
def control(ctx, p):
    item = ctx.get(p.id, "import", own=True)
    if p.operation == "dismiss":
        valid(item["status"] in ("completed", "cancelled"), "Stop the import first.")
        return ctx.remove(item)
    valid(item["status"] in ("queued", "paused", "failed"), "This import has ended.")
    if p.operation == "cancel":
        ctx.db.execute("DELETE FROM import_chunks WHERE entry=?", (p.id,))
        item.update(status="cancelled", error="")
    elif p.operation == "pause":
        item["status"] = "paused"
    else:
        check_audience(ctx, Audience(**{k: item["destination"][k] for k in Audience.model_fields}))
        item.update(status="queued", error="")
    return ctx.save(item)


def step(db):
    row = db.execute("SELECT e.id,e.workspace,e.owner FROM entries e INNER JOIN members m "
                     "ON m.workspace=e.workspace AND m.address=e.owner "
                     "WHERE e.kind='import' AND json_extract(e.data,'$.status')='queued' "
                     "ORDER BY e.updated,e.rowid LIMIT 1").fetchone()
    if not row:
        return False
    ctx = Context(db, row["workspace"], row["owner"])
    key = row["id"]
    item = ctx.get(key, "import", own=True)
    chunk = ctx.one("SELECT seq,lines FROM import_chunks WHERE entry=? ORDER BY seq LIMIT 1", key)
    if not chunk:
        item["status"] = "completed"
    else:
        db.execute("SAVEPOINT import_batch")
        try:
            lines = json.loads(chunk["lines"])
            result = bulk(ctx, Batch(**item["destination"], memories=lines))
            item["added"] += len(result["created"])
            item["skipped"] += result["skipped"]
            item["processed"] += len(lines)
            if item["processed"] == item["total"]:
                item["status"] = "completed"
            db.execute("DELETE FROM import_chunks WHERE entry=? AND seq=?", (key, chunk["seq"]))
        except HTTPException as exc:
            db.execute("ROLLBACK TO import_batch")
            item.update(status="failed", error=exc.detail)
        finally:
            db.execute("RELEASE import_batch")
    ctx.save(item)
    return True
