"""Optional check cadence for selected website health and individual public sources.

The database holds the next due time. Fetches run outside write transactions.
Work is restricted to the configured origins, with no browser cookies or logins.
"""

from dataclasses import dataclass

from fastapi import HTTPException

from . import web
from .actions import Edit, Input, action
from .store import Context, now, require, stale, valid


class Daily(Input):
    url: str
    previous: str = ""
    enabled: bool


class Frequency(Edit):
    cadence: web.Cadence


def cancel_audits(ctx, owner=None):
    for plan in ctx.all("auditPlan"):
        if owner is None or plan["owner"] == owner:
            ctx.remove(plan)


def enabled(ctx, url):
    require(web.validate_address(url) in ctx.config.get("sites", []),
            "This website isn’t enabled on the local server.")


@action("site.daily", Daily)
def daily(ctx, p):
    require(ctx.admin)
    plan = next(iter(ctx.all("auditPlan")), None)
    if p.url != ctx.options.get("website") or (plan["id"] if plan else "") != p.previous:
        stale()
    if p.enabled:
        enabled(ctx, p.url)
        if not plan:
            return ctx.create("auditPlan", dict(url=p.url, cadence="Daily", enabled=True,
                              webDue=now(), checked=0, webError=""), "workspace")
        return plan
    if plan:
        ctx.remove(plan)


@action("source.cadence", Frequency)
def change(ctx, p):
    src = ctx.get(p.id, "source", own=True, version=p.version)
    valid(src["type"] == "Webpage", "Select a webpage.")
    valid(not src.get("site"), "Change the frequency on the whole website.")
    if p.cadence != "By hand":
        valid(src["enabled"], "Enable this source first.")
        enabled(ctx, src["url"])
    src.update(cadence=p.cadence, webDue=web.next_check(p.cadence, now()), webError="")
    return ctx.save(src, history=True)


@dataclass(frozen=True)
class Target:
    workspace: str
    owner: str
    key: str
    url: str
    version: int
    knowledge: str = ""
    knowledge_version: int = 0


def prepare(ctx, entry, *, site=None):
    require(entry["owner"] == ctx.actor)
    valid(entry.get("site") == site, "Use the website to check for changes.")
    valid(entry["enabled"], "Enable this source first.")
    common = (ctx.wid, ctx.actor, entry["id"], entry["url"], entry["version"])
    if entry["kind"] == "auditPlan":
        require(ctx.admin and entry["url"] == ctx.options.get("website"))
        return Target(*common)
    valid(entry["kind"] == "source" and entry["type"] == "Webpage", "Choose a webpage source.")
    items = [item for item in ctx.all("knowledge") if item["source"] == entry["id"]]
    valid(len(items) == 1, "Reopen this webpage source.")
    item = items[0]
    valid(item["state"] != "pending", "Review the current text before refreshing.")
    return Target(*common, item["id"], item["version"])


def finish(ctx, target, result, stamp, error="", *, site=None):
    entry = ctx.get(target.key, own=True, version=target.version)
    if prepare(ctx, entry, site=site) != target:
        stale()
    changed = False
    if not error:
        valid(target.url == result["url"], "The website changed.")
        if entry["kind"] == "auditPlan":
            web.save_audit(ctx, result, automatic=True, stamp=stamp)
        else:
            valid(result.get("indexable", True), "This page does not allow indexing.")
            valid(bool(result["text"].strip()), "No readable text was returned.")
            changed = entry["original"] != result["text"]
            if changed:
                item = ctx.get(target.knowledge, "knowledge", own=True, version=target.knowledge_version)
                item.update(text=result["text"], inferred=True, state="pending", reviewed=0, reviewer="")
                ctx.save(item, history=True)
                entry.update(original=result["text"], notice=web.truncation_notice(result))
        entry["checked"] = stamp
    entry.update(webError=error, attempted=stamp, webDue=web.next_check(entry.get("cadence", "By hand"), stamp))
    ctx.save(entry, history=changed)
    return dict(changed=changed, checked=entry.get("checked", 0), error=error)


def due(db, config, stamp):
    rows = db.execute("SELECT e.id,e.workspace,e.owner FROM entries e JOIN members m "
                      "ON m.workspace=e.workspace AND m.address=e.owner "
                      "WHERE kind IN ('source','auditPlan') AND json_extract(data,'$.enabled')=1 "
                      "AND json_extract(data,'$.webDue') BETWEEN 1 AND ? "
                      "ORDER BY json_extract(data,'$.webDue'),e.rowid", (stamp,))
    for row in rows:
        ctx = Context(db, row["workspace"], row["owner"], config)
        try:
            entry = ctx.get(row["id"], own=True)
            # An administrator changing the allowlist can suspend all requests.
            enabled(ctx, entry["url"])
            return prepare(ctx, entry)
        except HTTPException:
            # Review, membership and permission changes pause unattended reads.
            continue
    return None


class Dispatcher:
    """One outstanding public GET per database. A missed check catches up once."""

    def __init__(self, store, config, executor):
        self.store = store
        self.config = config
        self.executor = executor
        self.pending = None
        self.check_after = 0

    def tick(self, stamp):
        if not self.config.get("sites"):
            return
        if self.pending:
            target, task = self.pending
            if not task.done():
                return
            self.pending = None
            error, result = "", None
            try:
                result = task.result()
                if target.knowledge and not result.get("indexable", True):
                    error = "This page does not allow indexing."
                elif target.knowledge and not result["text"].strip():
                    error = "No readable text was returned."
            except HTTPException as exc:
                error = str(exc.detail)
            except Exception:
                error = "Unable to check the page."
            try:
                with self.store.connect(True) as db:
                    ctx = Context(db, target.workspace, target.owner, self.config)
                    finish(ctx, target, result, stamp, error)
            except HTTPException:
                # The source, owner or version changed while waiting on the site.
                pass
        if stamp < self.check_after:
            return
        with self.store.connect(False) as db:
            target = due(db, self.config, stamp)
        self.check_after = stamp + (500 if target else 3000)
        if target:
            self.pending = target, self.executor.submit(web.fetch, self.config, target.url)
