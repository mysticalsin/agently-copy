"""Single-flight linked-page reader. A transaction commits both text and cursor."""

from dataclasses import dataclass

from fastapi import HTTPException

from . import sites, site_policy, web
from .store import Context, require, valid


@dataclass(frozen=True)
class Read:
    workspace: str
    actor: str
    site: str
    version: int
    origin: str
    address: str
    # None designates a robots policy read. () designates a new page.
    pin: tuple | None


def current(db, config, target):
    ctx = Context(db, target.workspace, target.actor, config)
    item = ctx.get(target.site, "website", own=True, version=target.version)
    require(sites.authorize(ctx, item) == target.origin and item["status"] in sites.ACTIVE)
    return ctx, item


def fetch(store, config, task):
    # The pool can be busy when a pause is requested. Recheck from a fresh
    # connection here, then release it before doing I/O.
    with store.connect(False) as db:
        ctx, item = current(db, config, task)
        if task.pin is not None:
            require(sites.inspect_page(ctx, item, task.address) == task.pin)
    if task.pin is None:
        return site_policy.read(config, task.address)
    return web.fetch(config, task.address)


class Reader:
    def __init__(self, store, config, executor):
        self.store = store
        self.config = config
        self.executor = executor
        self.rules = {}
        self.next_read = {}
        self.pending = None
        self.probe = 0

    def select(self, db, stamp):
        candidates = db.execute("""
            SELECT e.id, e.owner, e.workspace FROM entries e
            JOIN members m ON e.workspace=m.workspace AND e.owner=m.address
            WHERE e.kind='website' AND (
                (json_extract(e.data,'$.status') IN ('reading','queued')
                 AND json_extract(e.data,'$.nextRead')<=?) OR
                json_extract(e.data,'$.due') BETWEEN 1 AND ?)
            ORDER BY e.updated,e.rowid""", (stamp, stamp))
        for row in candidates:
            ctx = Context(db, row["workspace"], row["owner"], self.config)
            record = ctx._load(row["id"])
            if not ctx.visible(record):
                continue
            try:
                origin = sites.authorize(ctx, record)
            except HTTPException:
                sites.cancel(record, "The site or its audience is no longer available.")
                ctx.save(record)
                continue
            if stamp < self.next_read.get(origin, 0):
                continue
            if record["due"]:
                sites.begin(record, stamp)
                ctx.save(record)
            address = record["todo"][0]
            try:
                pin = sites.inspect_page(ctx, record, address)
            except HTTPException:
                sites.cancel(record, "The saved pages no longer have the same audience.")
                ctx.save(record)
                continue
            if isinstance(pin, str):
                sites.record_result(ctx, record, stamp, pin)
                return
            if not site_policy.public_link(origin, address):
                sites.record_result(ctx, record, stamp, "Excluded")
                return
            key, rules = self.rules.get(record["id"], (None, None))
            if key != record["passId"]:
                pin = None
            elif not rules.accepts(address):
                sites.record_result(ctx, record, stamp, "Restricted by website")
                return
            if record["status"] == "queued":
                record["status"] = "reading"
                ctx.save(record)
            return Read(ctx.wid, ctx.actor, record["id"], record["version"], origin, address, pin)

    def save(self, db, task, result, error, stamp):
        ctx, item = current(db, self.config, task)
        if task.pin is None:
            if error:
                sites.end(item, stamp, error=error)
            else:
                self.rules[item["id"]] = (item["passId"], result)
                item["nextRead"] = stamp + result.delay
            return ctx.save(item)

        if sites.inspect_page(ctx, item, task.address) != task.pin:
            return sites.record_result(ctx, item, stamp, "Changed during read")
        delay = self.rules[task.site][1].delay
        outcome = "Failed"
        if not error:
            valid(task.address == result["url"], "The page address changed.")
            outcome = sites.save_page(ctx, item, task.pin, result, stamp)
            if result.get("indexable", True):
                sites.discover(item, task.origin, result)
        return sites.record_result(ctx, item, stamp, outcome, error=error, delay=delay)

    def complete(self, task, future, stamp):
        error, result = "", None
        try:
            result = future.result()
        except HTTPException as exc:
            error = str(exc.detail)
        except Exception:
            error = "Couldn’t check this page."
        rules = self.rules[task.site][1] if task.pin is not None else result
        delay = rules.delay if rules else 1000
        self.next_read[task.origin] = stamp + delay
        try:
            with self.store.connect(True) as db:
                item = self.save(db, task, result, error, stamp)
            if item["status"] not in sites.ACTIVE:
                self.rules.pop(task.site, None)
        except HTTPException:
            # A changed subscription, role or audience invalidates a late result.
            self.rules.pop(task.site, None)

    def tick(self, stamp):
        if not self.config.get("sites"):
            return
        if self.pending:
            task, future = self.pending
            if not future.done():
                return
            self.pending = None
            self.complete(task, future, stamp)
        if stamp < self.probe:
            return
        self.probe = stamp + 500
        with self.store.connect(True) as db:
            task = self.select(db, stamp)
        if task:
            self.pending = task, self.executor.submit(fetch, self.store, self.config, task)
