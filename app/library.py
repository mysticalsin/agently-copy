"""Scoped uploads, pages, local drafts and immutable revision snapshots."""

import json
from io import BytesIO
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from .actions import Edit, Input, action
from .extract import TEXT_LIMIT, filename
from .store import require, valid

Body = Annotated[str, StringConstraints(strip_whitespace=False, max_length=TEXT_LIMIT)]


class Audience(Input):
    scope: Literal["private", "room", "workspace"] = "private"
    room: str = ""
    agent: str = ""


def check_audience(ctx, p):
    valid(bool(p.room) == (p.scope == "room"), "Select only one audience.")
    if p.room:
        room = ctx.get(p.room, "room")
        valid(not p.agent or p.agent in room["agents"], "Choose a member of this room.")
    if p.agent:
        agent = ctx.get(p.agent, "agent")
        valid(p.scope != "workspace" or agent["scope"] == "workspace",
              "Choose a shared agent for workspace content.")


def store_upload(ctx, p, name, data, details):
    check_audience(ctx, p)
    item = ctx.create("artifact", dict(name=filename(name), room=p.room, agent=p.agent,
                                      maker="", job="", thread="", uploaded=True, working=False,
                                      **details), p.scope)
    ctx.db.execute("INSERT INTO binaries VALUES(?,?)", (item["id"], data))
    return item


class Page(Audience):
    name: str = Field(min_length=1, max_length=180)
    text: Body
    type: Literal["Pages", "Text and code", "Drafts"] = "Pages"
    working: bool = False


def author(ctx, p, job=None):
    check_audience(ctx, p)
    fields = dict(name=filename(p.name), room=p.room, agent=p.agent, type=p.type,
                  text=p.text, mime="text/plain", uploaded=False, size=len(p.text.encode()),
                  maker=job["agent"] if job else "", job=job["id"] if job else "",
                  thread=job["thread"] if job else "", notice="", working=p.working)
    if job:
        for item in ctx.all("artifact"):
            if (item["name"].casefold() == p.name.casefold() and item["scope"] == p.scope
                    and item["room"] == p.room):
                valid(False, "An item with this name already exists. Nothing was overwritten.")
    return ctx.create("artifact", fields, p.scope)


@action("artifact.create", Page)
def create(ctx, p):
    return author(ctx, p)


class Share(Edit):
    scope: Literal["workspace", "private"]


@action("artifact.share", Share)
def share(ctx, p):
    item = ctx.get(p.id, "artifact", own=True, version=p.version)
    valid(item["type"] == "Pages" and not item["room"], "Only personal and workspace pages can be shared here.")
    valid(not ctx.one("SELECT 1 FROM entries WHERE workspace=? AND kind='source' AND "
                      "json_extract(data,'$.artifact')=?", ctx.wid, item["id"]),
          "This page is a Brain source. Make a separate copy to change its audience.")
    if item["scope"] == p.scope:
        return item
    item.update(scope=p.scope, sharingChanged=True)
    item.pop("lastEdit", None)
    for thread in ctx.all("thread"):
        if thread.get("page") == item["id"] and thread["owner"] == ctx.actor:
            thread.update(parent="", fork=[])
            ctx.save(thread)
    # A page can keep provenance without granting access to its private conversation.
    return ctx.save(item)


class Query(Input):
    query: str = Field(min_length=1, max_length=200)


def matches(ctx, query):
    needle = query.casefold()
    return [item["id"] for item in ctx.all("artifact") if
            needle in item["name"].casefold() or needle in item["text"].casefold()]


class Revise(Edit):
    name: str = Field(min_length=1, max_length=180)
    text: Body | None = None
    working: bool = False


@action("artifact.edit", Revise)
def edit(ctx, p):
    item = ctx.get(p.id, "artifact", own=True, version=p.version)
    valid(not item.get("folderId"), "Rename this file in the original folder.")
    item.update(name=filename(p.name), working=p.working)
    item.pop("lastEdit", None)
    if p.text is not None:
        valid(not item["uploaded"], "Create an editable copy first.")
        item.update(text=p.text, size=len(p.text.encode()))
        if item.get("mail"):
            from .mail import encode
            item["size"] = len(encode(item))
    return ctx.save(item, history=True)


@action("draft.promote", Edit)
def promote(ctx, p):
    item = ctx.get(p.id, "artifact", own=True, version=p.version)
    valid(item["type"] == "Drafts", "Choose a draft.")
    if item.get("mail"):
        # Create a text-only copy without carrying recipient metadata.
        return author(ctx, Page(name=item["name"], text=item["text"], agent=item["agent"]))
    item["type"] = "Pages"
    return ctx.save(item, history=True)


class Copy(Audience, Edit):
    name: str = Field(min_length=1, max_length=180)


@action("artifact.copy", Copy)
def copy(ctx, p):
    item = ctx.get(p.id, "artifact", own=True, version=p.version)
    valid(not item.get("folderCopy") or p.scope == "private", "Folder copies stay private.")
    valid(item["scope"] == "private" or (item["room"] == p.room and item["scope"] == p.scope),
          "Copy an item in its original audience.")
    check_audience(ctx, p)
    if item["uploaded"]:
        data = ctx.one("SELECT content FROM binaries WHERE entry=?", item["id"])["content"]
        details = {k: item[k] for k in ("text", "type", "mime", "size", "notice")}
        if item.get("folderCopy"):
            details["folderCopy"] = True
        if item.get("fileFormat"):
            details["fileFormat"] = item["fileFormat"]
        return store_upload(ctx, p, p.name, data, details)
    return author(ctx, Page(name=p.name, text=item["text"], type=item["type"],
                            room=p.room, scope=p.scope, agent=p.agent))


@action("artifact.delete", Edit)
def delete(ctx, p):
    item = ctx.get(p.id, "artifact", own=True, version=p.version)
    refs = ctx.one("SELECT 1 FROM entries WHERE workspace=? AND kind='source' AND "
                   "json_extract(data,'$.artifact')=?", ctx.wid, p.id)
    valid(not refs, "Remove the linked Brain source first.")
    ctx.remove(item)


def present(ctx, item):
    """Strip private edit and conversation pointers from a workspace reader."""
    if item["owner"] == ctx.actor or item["scope"] != "workspace":
        return item
    item = item.copy()
    item.pop("lastEdit", None)
    item.pop("sharingChanged", None)
    for key in ("job", "thread", "maker", "agent"):
        if item.get(key) and not ctx.visible(ctx._load(item[key])):
            item[key] = ""
    return item


def versions(ctx, key):
    item = ctx.get(key, own=True)
    valid(item["kind"] in ("agent", "artifact", "knowledge", "skill", "source"), "No revisions.")
    rows = ctx.many("SELECT version,saved,actor,data FROM revisions WHERE entry=? ORDER BY version DESC",
                    key)
    for row in rows:
        row["values"] = json.loads(row.pop("data"))
    return rows


class Restore(Edit):
    revision: int = Field(ge=1)


@action("restore", Restore)
def restore(ctx, p):
    item = ctx.get(p.id, own=True, version=p.version)
    revision = ctx.one("SELECT data FROM revisions WHERE entry=? AND version=?", p.id, p.revision)
    valid(revision, "That revision has expired.")
    values = json.loads(revision["data"])
    valid(not item.get("folderCopy"), "Earlier folder snapshots are read-only.")
    if item["kind"] == "agent":
        from .agents import Agent, Change, change
        fields = [f for f in Agent.model_fields if f in values and
                  (not item["lead"] or f not in ("name", "face"))]
        return change(ctx, Change(id=p.id, version=p.version, changes={f: values[f] for f in fields}))
    fields = {"artifact": ("name", "text", "type", "working", "size"),
              "knowledge": ("title", "text", "area", "slot", "description"),
              "skill": ("name", "instructions")}
    valid(item["kind"] in fields, "That revision can only be viewed.")
    if item["kind"] == "knowledge":
        from .brain import can_manage
        require(can_manage(ctx, item))
        if item["inferred"]:
            item.update(state="pending", reviewed=0, reviewer="")
    item.update({k: values[k] for k in fields[item["kind"]]})
    if item["kind"] == "artifact":
        item.pop("lastEdit", None)
    return ctx.save(item, history=True)


def export(ctx, item, fmt):
    name, text = item["name"], item["text"]
    if fmt in ("original", "eml") and item.get("mail"):
        from .mail import encode
        return name + ".eml", "message/rfc822", encode(item)
    if fmt == "original" and item["uploaded"]:
        return name, item["mime"], ctx.one("SELECT content FROM binaries WHERE entry=?", item["id"])[0]
    if fmt in ("original", "txt", "md"):
        ext = "md" if fmt == "md" or fmt == "original" and item["type"] == "Pages" else "txt"
        keep = fmt == "original" and "." in name or name.lower().endswith("." + ext)
        return name if keep else name + "." + ext, "text/plain", text.encode()
    buf = BytesIO()
    if fmt == "docx":
        from docx import Document
        doc = Document()
        doc.add_heading(name, 0)
        for line in text.splitlines():
            doc.add_paragraph(line)
        doc.save(buf)
        return name + ".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", buf.getvalue()
    if fmt == "pdf":
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.lib.utils import simpleSplit
        doc = Canvas(buf, pagesize=(595, 842))
        doc.setTitle(name)
        y = 790
        for line in [name, "", *text.splitlines()]:
            for part in simpleSplit(line, "Helvetica", 11, 495) or [""]:
                if y < 50:
                    doc.showPage()
                    y = 790
                doc.setFont("Helvetica", 11)
                doc.drawString(50, y, part)
                y -= 16
        doc.save()
        return name + ".pdf", "application/pdf", buf.getvalue()
    valid(False, "Choose a supported export format.")
