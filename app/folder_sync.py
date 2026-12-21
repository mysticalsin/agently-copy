"""Compare a private folder snapshot off the write lock. Recheck it on commit."""

import logging
import threading
from pathlib import PurePosixPath

from fastapi import HTTPException

from . import brain, folder_io as disk, folders, library
from .store import ClosedAccount, Context, now, require, unpack, valid

LOG = logging.getLogger("agently.folders")


def create(ctx, plan, path, change):
    info, raw = change
    name = PurePosixPath(path).name
    file = library.store_upload(ctx, library.Audience(), name, raw, info)
    note = brain.add(ctx, brain.Add(sourceType="File", artifact=file["id"], folder=plan["name"]))
    src = ctx.get(note["source"], "source", own=True)
    src.update(folderId=plan["id"], relative=path)
    ctx.save(src)
    file = ctx.get(file["id"], "artifact", own=True)
    file.update(folderId=plan["id"])
    ctx.save(file)
    return dict(source=src["id"], artifact=file["id"], knowledge=note["id"])


def records(ctx, plan, ref):
    file, src, note = [ctx.get(ref[k], k, own=True) for k in ("artifact", "source", "knowledge")]
    valid(src.get("folderId") == plan["id"] == file.get("folderId") and src["artifact"] == file["id"]
          and note["source"] == src["id"] and file["scope"] == src["scope"] == note["scope"] == "private",
          "A linked copy changed. Check the folder and its sources.")
    return file, src, note


def replace(ctx, plan, path, ref, change):
    info, raw = change
    file, src, note = records(ctx, plan, ref)
    name = PurePosixPath(path).name
    previous = ctx.one("SELECT content FROM binaries WHERE entry=?", file["id"])
    changed = previous[0] != raw or file.get("fileFormat") != info["fileFormat"]
    if not changed and path == src["relative"]:
        return False
    if note["title"] == src["title"]:
        note["title"] = name
    if changed:
        ctx.db.execute("UPDATE binaries SET content=? WHERE entry=?", (raw, file["id"]))
        file.update(info, maker="", thread="", job="")
        src.update(original=info["text"], notice=info["notice"], checked=now())
        for key in ("transcribed", "transcriber", "attempts"):
            src.pop(key, None)
        note.update(text=info["text"], state="pending", reviewed=0, reviewer="", inferred=True)
    file.update(name=name)
    src.update(title=name, relative=path)
    for record in (file, src, note):
        ctx.save(record, history=True)
    return True


def link_receipt(ctx, plan, path, ref):
    for output in reversed(plan.get("saved", [])):
        if output["path"] != path or output["signature"] != ref["signature"]:
            continue
        job = ctx.get(output["job"], "job", own=True)
        if job.get("fileResult") and job["folderTarget"]["id"] == plan["id"] and not job["output"]:
            file = ctx.get(ref["artifact"], "artifact", own=True)
            file.update(maker=job["agent"], thread=job["thread"], job=job["id"])
            ctx.save(file)
            job.update(output=file["id"], outputVersion=file["version"])
            ctx.save(job)
        break


def update(ctx, plan, listing):
    before = plan["manifest"]
    kept = {}
    changed = 0
    # If an entire old directory is skipped, preserve the items under it as well.
    def skipped(path):
        return any(path == x or path.startswith(x + "/") for x in listing.skipped)

    moved = {v["identity"]: k for k, v in before.items() if k not in listing.files and not skipped(k)}
    consumed = set()
    for path, file in listing.files.items():
        if not disk.selected(plan["rules"], path) or path in listing.skipped:
            continue
        prior = path if path in before else moved.get(file["identity"])
        ref = before.get(prior)
        if ref:
            consumed.add(prior)
            if path in listing.changes and replace(ctx, plan, path, ref, listing.changes[path]):
                changed += 1
        else:
            ref = create(ctx, plan, path, listing.changes[path])
            changed += 1
        kept[path] = {**ref, **file}
        if path in listing.changes:
            link_receipt(ctx, plan, path, kept[path])
    for path, ref in before.items():
        if path in consumed:
            continue
        if skipped(path) and disk.selected(plan["rules"], path):
            kept[path] = ref
            continue
        for record in reversed(records(ctx, plan, ref)):
            ctx.remove(record)
        changed += 1
    plan.update(manifest=kept, changes=changed, skipped=listing.skipped, omitted=listing.omitted,
                issue="", status="Synced with skips" if listing.skipped or listing.omitted else "Sync complete")


def prepare(db, config, stamp):
    owner = config["folder_user"]
    rows = db.execute(
        "SELECT e.* FROM entries e JOIN members m ON m.workspace=e.workspace AND m.address=e.owner "
        "WHERE e.kind='folder' AND e.owner=? AND NOT json_extract(e.data,'$.paused') "
        "AND json_extract(e.data,'$.next')<=? ORDER BY json_extract(e.data,'$.next'),e.rowid",
        (owner, stamp))
    for row in rows:
        plan = unpack(row)
        if plan["name"] not in config["folders"]:
            continue
        ctx = Context(db, plan["workspace"], owner, config)
        # Capture entry versions alone. Never hold the SQLite lock while reading disk.
        pinned = {}
        for ref in plan["manifest"].values():
            for kind in ("artifact", "source", "knowledge"):
                record = ctx.one("SELECT version FROM entries WHERE workspace=? AND owner=? AND id=?",
                                 ctx.wid, ctx.actor, ref[kind])
                if record:
                    pinned[ref[kind]] = record["version"]
        return plan, pinned
    return None


def scan_once(store, config, stamp=None):
    with store.connect(False) as db:
        task = prepare(db, config, now() if stamp is None else stamp)
    if not task:
        return False
    plan, pinned = task
    root = config["folders"][plan["name"]]
    error = ""
    try:
        listing = disk.scan(root, plan)
    except HTTPException as exc:
        error = exc.detail
    except Exception as exc:
        LOG.warning("Folder reader stopped (%s)", type(exc).__name__)
        error = "Could not finish this scan. Try again."
    stamp = now() if stamp is None else stamp
    with store.connect(True) as db:
        try:
            ctx = Context(db, plan["workspace"], plan["owner"], config)
            current = ctx.get(plan["id"], "folder", own=True, version=plan["version"])
        except HTTPException:
            return True  # Paused, removed, reconfigured, disconnected or already handled.
        db.execute("SAVEPOINT folder_update")
        try:
            if not error:
                require(disk.binding(root) == current["binding"], disk.UNAVAILABLE, 409)
                for key, version in pinned.items():
                    row = ctx.one("SELECT version FROM entries WHERE workspace=? AND id=?", ctx.wid, key)
                    require(row and row["version"] == version,
                            "A Brain copy changed during the scan. Sync again.", 409)
                update(ctx, current, listing)
                if current["changes"] and current["schedule"] and not current["initial"]:
                    current["triggerDue"] = max(1, stamp, current["triggerAt"] + folders.MINUTE)
                current.update(initial=False)
                folders.run_if_due(ctx, current, stamp)
        except HTTPException as exc:
            db.execute("ROLLBACK TO folder_update")
            current = plan
            error = exc.detail
        finally:
            db.execute("RELEASE folder_update")
        if error:
            current.update(status="Needs attention", issue=error, changes=0)
        due = stamp + folders.MINUTE
        if not error and current["triggerDue"]:
            due = min(due, current["triggerDue"])
        current.update(checked=stamp, next=due)
        ctx.save(current)
    return True


class Monitor:
    """The actor's process reads only its configured folders, independent of the job dispatcher."""

    def __init__(self, store, config):
        self.store = store
        self.config = config
        self.stop = threading.Event()
        self.loop = None

    def start(self):
        if self.config.get("folders"):
            self.loop = threading.Thread(target=self._run, daemon=True, name="private-folders")
            self.loop.start()

    def close(self):
        self.stop.set()
        if self.loop:
            self.loop.join(timeout=8)

    def _run(self):
        while not self.stop.is_set():
            try:
                active = scan_once(self.store, self.config)
                self.stop.wait(.1 if active else .75)
            except ClosedAccount:
                self.stop.set()
                return
            except Exception as exc:
                LOG.warning("Folder monitor paused (%s)", type(exc).__name__)
                self.stop.wait(5)
