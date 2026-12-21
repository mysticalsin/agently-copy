"""Source-backed knowledge. Retrieval is a separate authorization decision."""

import re
from collections import Counter
from typing import Literal

from pydantic import Field

from .actions import Input, Edit, action
from .catalog import AREAS
from .extract import TEXT_LIMIT, inspect
from .library import Audience, check_audience
from .store import now, valid, require


class Item(Input):
    area: str = "Business"
    slot: str = Field("", max_length=100)
    title: str = Field("", max_length=180)
    text: str = Field("", max_length=TEXT_LIMIT)
    description: str = Field("", max_length=1200)


class Add(Audience, Item):
    artifact: str = ""
    folder: str = Field("", max_length=160)
    sourceType: Literal["Memory", "File", "Imported", "Webpage"] = "Memory"
    url: str = ""


def add(ctx, p, *, job=None, address=""):
    check_audience(ctx, p)
    valid(p.area in AREAS, "Choose a Brain area.")
    valid(not p.folder or p.scope == "private" and p.sourceType == "File"
          and not re.search(r"[/\\\x00-\x1f]", p.folder), "Folders must be private and have a simple name.")
    text, title = p.text, p.title
    notice = ""
    inferred = bool(job) or p.sourceType in ("Imported", "Webpage", "File")
    if p.sourceType == "File":
        item = ctx.get(p.artifact, "artifact", own=True)
        valid(item["uploaded"] and item["scope"] == p.scope and item["room"] == p.room
              and item["agent"] == p.agent, "The document and memory must have the same audience.")
        valid(not item.get("folderId"), "Use the existing folder source.")
        if p.folder and not item.get("folderCopy"):
            item["folderCopy"] = True
            ctx.save(item)
        valid(not item.get("folderCopy") or p.folder, "This file stays in its private folder collection.")
        text = text or item["text"]
        title = title or item["name"]
        notice = item["notice"]
    else:
        valid(not p.artifact and bool(text.strip()), "Write something for the Brain.")
    valid((not address and p.sourceType != "Webpage") or
          (address and p.sourceType == "Webpage"), "Use the webpage importer for URLs.")
    title = title or text.splitlines()[0][:90]
    source = ctx.create("source", dict(title=title, type=p.sourceType, url=address,
                                       original=text, artifact=p.artifact, room=p.room, agent=p.agent, folder=p.folder,
                                       job=job["id"] if job else "", notice=notice, enabled=True), p.scope)
    suggestion = p.scope == "workspace" and not ctx.admin
    return ctx.create("knowledge", dict(source=source["id"], area=p.area, slot=p.slot, title=title,
                                        text=text, description=p.description, room=p.room, agent=p.agent,
                                        inferred=inferred, state="pending" if inferred or suggestion else "approved",
                                        reviewed=0, reviewer=""), p.scope)


@action("brain.add", Add)
def create(ctx, p):
    valid(not p.url and p.sourceType != "Webpage", "Use the webpage importer.")
    return add(ctx, p)


class Batch(Audience):
    memories: list[str] = Field(min_length=1, max_length=100)
    area: str = "Learnings"


@action("brain.import", Batch)
def bulk(ctx, p):
    check_audience(ctx, p)
    known = {i["text"].strip().casefold() for i in ctx.all("knowledge") if i["scope"] == p.scope
             and i["room"] == p.room and i["agent"] == p.agent}
    ids = []
    for content in p.memories:
        text = content.strip()
        if not text or text.casefold() in known:
            continue
        item = add(ctx, Add(area=p.area, text=text, scope=p.scope, room=p.room, agent=p.agent,
                            sourceType="Imported"))
        known.add(text.casefold())
        ids.append(item["id"])
    return dict(created=ids, skipped=len(p.memories) - len(ids))


class Review(Edit):
    decision: Literal["approved", "rejected"]


def can_manage(ctx, record):
    if record["scope"] == "workspace":
        return ctx.admin
    return record["owner"] == ctx.actor


def managed(ctx, key, kind, version=None):
    record = ctx.get(key, kind, version=version)
    require(can_manage(ctx, record), "Only a manager of this knowledge can change it.")
    return record


def reviewer(ctx, p):
    record = ctx.get(p.id, "knowledge", version=p.version)
    require(can_manage(ctx, record) or
            (record["room"] and ctx.get(record["room"], "room")["owner"] == ctx.actor))
    return record


@action("brain.review", Review)
def review(ctx, p):
    item = reviewer(ctx, p)
    valid(item["state"] != p.decision, "This knowledge was already reviewed.")
    valid(p.decision == "rejected" or ctx.get(item["source"], "source")["enabled"],
          "Enable this source before accepting its knowledge.")
    valid(p.decision == "rejected" or item["text"].strip(), "Add a description of the file first.")
    item.update(state=p.decision, reviewed=now(), reviewer=ctx.actor)
    return ctx.save(item, history=True)


class Update(Edit, Item):
    pass


@action("brain.edit", Update)
def edit(ctx, p):
    item = reviewer(ctx, p)
    valid(p.area in AREAS and p.text.strip(), "Choose an area and enter the knowledge.")
    item.update(p.model_dump(exclude={"id", "version"}))
    if item["inferred"]:
        item.update(state="pending", reviewed=0, reviewer="")
    if not item["title"]:
        item["title"] = p.text.splitlines()[0][:90]
    return ctx.save(item, history=True)


class Switch(Edit):
    enabled: bool


@action("source.toggle", Switch)
def enable(ctx, p):
    src = managed(ctx, p.id, "source", p.version)
    src["enabled"] = p.enabled
    if not p.enabled and src["type"] == "Webpage":
        src.update(cadence="By hand", webDue=0)
    return ctx.save(src, history=True)


@action("source.delete", Edit)
def remove(ctx, p):
    src = managed(ctx, p.id, "source", p.version)
    from .sites import forget_page
    from .folders import forget
    forget(ctx, src)
    forget_page(ctx, src)
    for item in ctx.all("knowledge"):
        if item["source"] == p.id:
            ctx.remove(item)
    ctx.remove(src)


@action("brain.delete", Edit)
def delete(ctx, p):
    item = managed(ctx, p.id, "knowledge", p.version)
    src = managed(ctx, item["source"], "source")
    ctx.remove(item)
    if not any(i["source"] == src["id"] for i in ctx.all("knowledge")):
        from .sites import forget_page
        from .folders import forget
        forget(ctx, src)
        forget_page(ctx, src)
        ctx.remove(src)


def permitted(ctx, item, agent, room):
    """Never leak personal facts into a shared room or one agent's notes to a sibling."""
    if item["state"] != "approved" or (item["agent"] and item["agent"] != agent):
        return False
    if item["room"] and (not room or item["room"] != room["id"]):
        return False
    if room and room["shared"] and item["scope"] == "private":
        return False
    source = ctx.get(item["source"], "source")
    if room and source.get("folder"):
        return False
    return source["enabled"] and bool(item["text"])


STOP = set("to do a an for on that of the is are or this please find it in my i and how who we our "
           "me about what know can from tell where with at be why when would you which any show "
           "research write draft create prepare information list search brief".split())


def words(text):
    return {token for token in re.findall(r"\w+", text.casefold()) if token not in STOP and len(token) > 1}


def search(ctx, query, agent="", room=None, limit=6, *, include_folders=True):
    allowed = (item for item in ctx.all("knowledge") if permitted(ctx, item, agent, room)
               and (include_folders or not ctx.get(item["source"], "source").get("folder")))
    return [result for _, result in passages(allowed, query, limit)]


def passages(allowed, query, limit):
    """Rank an already-authorized collection. No access is inferred from the query."""
    terms = words(query)
    found = []
    for item in allowed:
        heading = " ".join(item[k] for k in ("title", "description", "area", "slot"))
        # Prefer matches in headings, then the best matching extract.
        boost = len(terms & words(heading)) * 2
        pieces = re.split(r"(?<=[.!?])\s+|\n+", item["text"])
        scored = [(len(terms & words(line)), -i, line) for i, line in enumerate(pieces) if line.strip()]
        best = max(scored, default=(0, 0, ""))
        score = best[0] + boost
        if not terms or score:
            snippet = "\n".join(pieces[-best[1]:-best[1]+3])[:1200]
            found.append((score, item["updated"], dict(id=item["id"], version=item["version"],
                         source=item["source"], title=item["title"], excerpt=snippet)))
    return [(r[0], r[2]) for r in sorted(found, key=lambda r: r[:2], reverse=True)[:limit]]


class Access(Audience, Edit):
    pass


@action("source.access", Access)
def change_access(ctx, p):
    """A file and its knowledge must always agree on their audience."""
    source = managed(ctx, p.id, "source", p.version)
    require(source["owner"] == ctx.actor, "Only the creator can change this audience.")
    check_audience(ctx, p)
    valid(not source.get("site"), "Disconnect the website before changing this audience.")
    valid(not source.get("folderId"), "Disconnect this folder before changing access.")
    valid(not source.get("folder") or p.scope == "private", "Folder imports stay private.")
    valid(source["room"] == p.room, "Room knowledge must stay in its room.")
    items = [i for i in ctx.all("knowledge") if i["source"] == p.id]
    if source["artifact"]:
        others = ctx.one("SELECT 1 FROM entries WHERE workspace=? AND kind='source' AND id!=? "
                         "AND json_extract(data,'$.artifact')=?", ctx.wid, p.id, source["artifact"])
        valid(not others, "Multiple sources use this file. Make an independent copy first.")
        file = ctx.get(source["artifact"], "artifact", own=True)
        valid(not file.get("folderCopy") or p.scope == "private", "Folder copies stay private.")
        file.update(scope=p.scope, agent=p.agent)
        ctx.save(file)
    for item in items:
        if item["inferred"] or (p.scope == "workspace" and not ctx.admin):
            item.update(state="pending", reviewed=0, reviewer="")
        item.update(scope=p.scope, agent=p.agent)
        ctx.save(item, history=True)
    source.update(scope=p.scope, agent=p.agent)
    return ctx.save(source, history=True)


@action("brain.retry-file", Edit)
def retry_file(ctx, p):
    """Re-read the same scoped bytes. A parser may have become available since import."""
    item = managed(ctx, p.id, "knowledge", p.version)
    source = managed(ctx, item["source"], "source")
    valid(item["state"] == "pending" and not item["text"].strip() and source["type"] == "File",
          "Only unreadable files still awaiting review can be retried.")
    file = ctx.get(source["artifact"], "artifact")
    valid(file["type"] == "Documents" and file["uploaded"]
          and all(file[field] == source[field] == item[field] for field in ("room", "agent", "scope")),
          "Use the original document with the same audience.")
    binary = ctx.one("SELECT content FROM binaries WHERE entry=?", file["id"])
    valid(binary, "No original file was found.")
    details = inspect(file["name"], binary["content"], "brain")
    file.update(text=details["text"], notice=details["notice"])
    ctx.save(file, history=True)
    source.update(notice=details["notice"], original=details["text"], checked=now(),
                  attempts=source.get("attempts", 0) + 1)
    ctx.save(source, history=True)
    item.update(text=details["text"], reviewed=0, reviewer="")
    return ctx.save(item, history=True)
