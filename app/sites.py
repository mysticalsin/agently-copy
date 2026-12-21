"""Durable, bounded whole-site subscriptions with individual page provenance."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field

from . import brain, site_policy, web
from .actions import Edit, action
from .catalog import AREAS
from .library import Audience, check_audience
from .store import now, require, uid, valid, versioned

LIMIT = 20
ACTIVE = ("queued", "reading")


class Website(Audience):
    url: str = Field(min_length=1, max_length=2048)
    title: str = Field("", max_length=180)
    description: str = Field("", max_length=1200)
    area: str = "Business"
    slot: str = Field("", max_length=100)
    cadence: web.Cadence = "By hand"


def audience(ctx, record):
    spec = Audience(**{k: record[k] for k in ("scope", "agent", "room")})
    check_audience(ctx, spec)
    if spec.scope == "workspace":
        require(ctx.admin, "Only owners and admins can add a website for the workspace.")
    if spec.agent:
        valid(not ctx.get(spec.agent, "agent")["archived"], "Choose an active agent.")
    if spec.room:
        valid(not ctx.get(spec.room, "room").get("archived"), "Choose an active room.")
    return spec


def authorize(ctx, record):
    require(record["owner"] == ctx.actor)
    audience(ctx, record)
    return web.checked_origin(ctx.config, record["url"])


def pages(ctx, record):
    return [i for i in ctx.all("source") if i.get("site") == record["id"]]


def begin(record, stamp):
    # The initial URL and previously discovered pages are retried exactly once.
    record.update(status="queued", todo=list(record["addresses"]), report=[], error="", capped=False,
                  started=stamp, nextRead=stamp, due=0, passId=uid())


@action("website.add", Website)
def add(ctx, p):
    origin = web.checked_origin(ctx.config, p.url)
    valid(site_policy.public_link(origin, p.url), "Choose a public HTML page without account actions.")
    valid(p.area in AREAS, "Choose a Brain area.")
    audience(ctx, p.model_dump())
    address = p.url if urlsplit(p.url).path else origin + "/"
    same = [r for r in ctx.all("website") if r["owner"] == ctx.actor]
    valid(not any(i["url"] == address and i["scope"] == p.scope and i["agent"] == p.agent
                  and i["room"] == p.room for i in same), "You already have this website. Open it in Sources.")
    valid(len(same) < 20, "Disconnect an existing website before adding another.")
    data = dict(p.model_dump(exclude={"scope"}))
    data.update(url=address, title=p.title or urlsplit(address).netloc, addresses=[address], checked=0,
                excluded=[], passes=0)
    begin(data, now())
    return ctx.create("website", data, p.scope)


class Control(Edit):
    operation: Literal["pause", "resume", "cancel", "refresh", "disconnect", "cadence"]
    cadence: web.Cadence | None = None
    passId: str = Field("", max_length=64)


def cancel(record, reason=""):
    record.update(status="cancelled", todo=[], cadence="By hand", due=0, nextRead=0, error=reason)


@action("website.control", Control)
def control(ctx, p):
    record = ctx.get(p.id, "website")
    require(brain.can_manage(ctx, record))
    op = p.operation
    # Discovering a link changes the version every few seconds. A pause or
    # cancellation should still apply to that same, currently running pass.
    if not (op in ("pause", "cancel") and p.passId == record["passId"] and p.version <= record["version"]):
        versioned(record, p.version)
    if op == "disconnect":
        for source in pages(ctx, record):
            source.pop("site")
            source.update(cadence="By hand", webDue=0)
            ctx.save(source)
        ctx.remove(record)
        return {}
    if op == "pause":
        valid(record["status"] in ACTIVE, "This website isn’t being read.")
        record.update(status="paused", nextRead=0)
    elif op == "cancel":
        valid(record["status"] in (*ACTIVE, "paused"), "This reading has finished.")
        cancel(record)
    else:
        if op != "cadence" or p.cadence != "By hand":
            authorize(ctx, record)
        if op == "resume":
            valid(record["status"] == "paused", "This read is no longer paused.")
            record.update(status="queued", nextRead=now(), passId=uid(), error="")
        elif op == "refresh":
            valid(record["status"] not in (*ACTIVE, "paused"), "A read is already in progress.")
            begin(record, now())
        else:
            valid(p.cadence and record["status"] not in (*ACTIVE, "paused"), "Wait until reading finishes.")
            record.update(cadence=p.cadence, due=web.next_check(p.cadence, now()))
    return ctx.save(record)


def forget_page(ctx, source):
    """A human deletion must survive discovery on the next check."""
    if not source.get("site"):
        return
    record = ctx.get(source["site"], "website")
    address = source["url"]
    if address not in record["excluded"]:
        record["excluded"].append(address)
    # Keep the address reserved so excluded pages can never cycle back in
    # by filling the collection with different links on each check.
    ctx.save(record)


def inspect_page(ctx, record, address):
    """Return an immutable pin or a reason to skip, before any request."""
    if address in record["excluded"]:
        return "Removed"
    src = next((s for s in pages(ctx, record) if s["url"] == address), None)
    if not src:
        return ()
    require(src["owner"] == record["owner"] and all(src[k] == record[k] for k in ("scope", "agent", "room")))
    if not src["enabled"]:
        return "Disabled"
    found = [i for i in ctx.all("knowledge") if i["source"] == src["id"]]
    if len(found) != 1:
        return "Unavailable"
    if found[0]["state"] == "pending":
        return "Review first"
    return (src["id"], src["version"], found[0]["id"], found[0]["version"])


def save_page(ctx, record, pin, result, stamp):
    """Called inside the transaction that advances this site's cursor."""
    from . import updates
    address = result["url"]
    if not result.get("indexable", True):
        return "Indexing declined"
    if not result["text"].strip():
        return "No readable text"
    if pin:
        target = updates.Target(ctx.wid, ctx.actor, pin[0], address, pin[1], pin[2], pin[3])
        changed = updates.finish(ctx, target, result, stamp, site=record["id"])["changed"]
        return "Changed" if changed else "Unchanged"
    spec = web.ImportPage(url=address, scope=record["scope"], room=record["room"], agent=record["agent"],
                          area=record["area"], slot=record["slot"], description=record["description"],
                          sourceType="Webpage")
    item = web.webpage(ctx, spec, result)
    src = ctx.get(item["source"], "source", own=True)
    src.update(site=record["id"], checked=stamp)
    ctx.save(src)
    return "Added"


def discover(record, origin, results):
    for link in results["links"]:
        if not site_policy.public_link(origin, link):
            continue
        if not urlsplit(link).path:
            link = origin + "/"
        if link in record["addresses"]:
            continue
        if len(record["addresses"]) >= LIMIT:
            record["capped"] = True
            break
        record["addresses"].append(link)
        record["todo"].append(link)


def end(record, stamp, *, error=""):
    results = [row["outcome"] for row in record["report"]]
    failures = [r for r in results if r in ("Failed", "No readable text", "Unavailable", "Changed during read")]
    limitations = {"Restricted by website", "Indexing declined", "Excluded"}.intersection(results)
    success = any(r in ("Added", "Changed", "Unchanged", "Review first") for r in results)
    status = ("failed" if error or failures and not success else
              "partial" if failures or limitations or record["capped"] else "completed")
    record.update(status=status, checked=stamp, error=error, todo=[], nextRead=0,
                  passes=record["passes"] + 1, due=web.next_check(record["cadence"], stamp))


def record_result(ctx, record, stamp, outcome, *, error="", delay=0):
    address = record["todo"].pop(0)
    record["report"].append(dict(url=address, outcome=outcome, detail=error, checked=stamp))
    if record["todo"]:
        record.update(status="reading", nextRead=stamp+delay)
    else:
        end(record, stamp)
    return ctx.save(record)
